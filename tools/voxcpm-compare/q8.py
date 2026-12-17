"""Convert the VoxCPM2 unified ONNX graph (FP16 weights -> Cast -> Transpose -> MatMul) to 8-bit MatMulNBits.

python q8.py <in.onnx> <out.onnx>        (streams one weight at a time; peak RAM ~ the graph + one matrix)
python q8.py --selftest
"""
import collections, os, sys
import numpy as np

BLOCK, BITS = 32, 8


def quantize(w):
    """w: [N, K] float32 (torch Linear layout). Returns (B uint8 [N, K/32, 32], scales float32 [N, K/32])."""
    n, k = w.shape
    assert k % BLOCK == 0, (n, k)
    blocks = w.reshape(n, k // BLOCK, BLOCK)
    scale = np.abs(blocks).max(axis=2) / 127.0
    scale[scale == 0] = 1.0
    q = np.clip(np.rint(blocks / scale[..., None]), -127, 127).astype(np.int16) + 128
    return q.astype(np.uint8), scale.astype(np.float32)


def nbits_node(helper, a, b, s, out, n, k, name):
    return helper.make_node("MatMulNBits", [a, b, s], [out], name=name, domain="com.microsoft",
                            K=k, N=n, bits=BITS, block_size=BLOCK, accuracy_level=4)  # 4: int8 kernels (60x faster on CPU)


def selftest():
    import onnx, onnxruntime as ort
    from onnx import helper, numpy_helper, TensorProto
    rng = np.random.default_rng(0); n, k = 96, 128
    w = rng.standard_normal((n, k)).astype(np.float32); x = rng.standard_normal((1, 5, k)).astype(np.float32)
    b, s = quantize(w)
    g = helper.make_graph([nbits_node(helper, "x", "B", "S", "y", n, k, "mm")], "t",
                          [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 5, k])],
                          [helper.make_tensor_value_info("y", TensorProto.FLOAT, None)],
                          [numpy_helper.from_array(b, "B"), numpy_helper.from_array(s, "S")])
    m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 18), helper.make_opsetid("com.microsoft", 1)])
    y = ort.InferenceSession(m.SerializeToString(), providers=["CPUExecutionProvider"]).run(None, {"x": x})[0]
    ref = x @ w.T
    err = np.abs(y - ref).max() / np.abs(ref).max()
    print("MatMulNBits 8-bit relative error", err); assert err < 0.02


def convert(src, dst):
    import onnx
    from onnx import helper, numpy_helper, TensorProto
    folder = os.path.dirname(os.path.abspath(src))
    model = onnx.load(src, load_external_data=False); g = model.graph
    consumers = collections.defaultdict(list)
    for node in g.node:
        for x in node.input: consumers[x].append(node)
    data_name = os.path.basename(dst) + ".data"
    out = open(os.path.join(os.path.dirname(os.path.abspath(dst)), data_name), "wb")
    files = {}

    def read(init):
        info = {e.key: e.value for e in init.external_data}
        f = files.setdefault(info["location"], open(os.path.join(folder, info["location"]), "rb"))
        f.seek(int(info.get("offset", 0)))
        dtype = {TensorProto.FLOAT16: np.float16, TensorProto.FLOAT: np.float32}[init.data_type]
        return np.frombuffer(f.read(int(info["length"])), dtype=dtype).reshape(tuple(init.dims))

    def external(arr, name):
        t = numpy_helper.from_array(arr, name)
        pad = (-out.tell()) % 64
        out.write(b"\0" * pad); offset = out.tell(); out.write(t.raw_data); t.ClearField("raw_data")
        t.data_location = TensorProto.EXTERNAL
        for key, value in (("location", data_name), ("offset", str(offset)), ("length", str(len(arr.tobytes())))):
            e = t.external_data.add(); e.key, e.value = key, value
        return t

    drop_nodes, new_nodes, new_inits, done = set(), [], [], 0
    for init in list(g.initializer):
        if init.data_type != TensorProto.FLOAT16 or len(init.dims) != 2:
            continue
        (cast,) = consumers[init.name]
        transposes = consumers[cast.output[0]]
        assert cast.op_type == "Cast" and all(t.op_type == "Transpose" for t in transposes)
        w = read(init).astype(np.float32); n, k = w.shape
        b, s = quantize(w); del w
        new_inits += [external(b, init.name + "_q8"), external(s, init.name + "_q8_scales")]
        drop_nodes.add(id(cast))
        for t in transposes:
            drop_nodes.add(id(t))
            for mm in consumers[t.output[0]]:
                assert mm.op_type == "MatMul" and mm.input[1] == t.output[0]
                drop_nodes.add(id(mm))
                new_nodes.append((mm, nbits_node(helper, mm.input[0], init.name + "_q8", init.name + "_q8_scales",
                                                 mm.output[0], n, k, mm.name + "_q8")))
        done += 1
        if done % 25 == 0: print(f"{done} weights quantized", flush=True)
    replace = {id(old): new for old, new in new_nodes}
    nodes = [replace.get(id(x), x) for x in g.node if id(x) not in drop_nodes or id(x) in replace]
    keep = [i for i in g.initializer if not (i.data_type == TensorProto.FLOAT16 and len(i.dims) == 2)]
    for i in keep:   # remaining external tensors (embeddings etc.) are copied to the new data file
        if i.data_location == TensorProto.EXTERNAL:
            arr = read(i).copy(); new_inits.append(external(arr, i.name))
        else:
            new_inits.append(i)
    del g.node[:]; g.node.extend(nodes)
    del g.initializer[:]; g.initializer.extend(new_inits)
    if not any(o.domain == "com.microsoft" for o in model.opset_import):
        model.opset_import.append(helper.make_opsetid("com.microsoft", 1))
    out.close()
    onnx.save(model, dst)
    print(f"done: {done} weights; {os.path.getsize(dst + '.data') / 1e9:.2f} GB")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        selftest()
    else:
        convert(sys.argv[1], sys.argv[2])
