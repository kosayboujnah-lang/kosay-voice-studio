"""Split the unified VoxCPM2 graph into prefill and token-step graphs that share one weights file.
ONNX Runtime runs every node of a graph on each Run, so the unified graph re-ran the 512-token prefill at every step.
python split.py <voxcpm2-decoder.q8.onnx>   ->  voxcpm2-prefill.q8.onnx, voxcpm2-step.q8.onnx (same .data)"""
import os, sys
import onnx
from onnx import helper


def prune(model, keep_outputs, name):
    g = model.graph
    producer = {o: n for n in g.node for o in n.output}
    need, stack, nodes = set(), list(keep_outputs), set()
    while stack:
        x = stack.pop()
        if x in need: continue
        need.add(x)
        n = producer.get(x)
        if n is not None and id(n) not in nodes:
            nodes.add(id(n)); stack.extend(i for i in n.input if i)
            for a in n.attribute:   # subgraphs (If/Loop) use outer names
                if a.type == onnx.AttributeProto.GRAPH:
                    for sn in a.g.node: stack.extend(i for i in sn.input if i)
    graph = helper.make_graph([n for n in g.node if id(n) in nodes], name,
                              [i for i in g.input if i.name in need], [o for o in g.output if o.name in keep_outputs],
                              [t for t in g.initializer if t.name in need])
    out = helper.make_model(graph, opset_imports=model.opset_import, ir_version=model.ir_version)
    return out


src = sys.argv[1]; folder = os.path.dirname(os.path.abspath(src))
m = onnx.load(src, load_external_data=False)
outs = [o.name for o in m.graph.output]
for name, keep in (("voxcpm2-prefill.q8.onnx", [o for o in outs if not o.startswith("ts_")]),
                   ("voxcpm2-step.q8.onnx", [o for o in outs if o.startswith("ts_")])):
    p = prune(m, keep, name)
    onnx.save(p, os.path.join(folder, name))
    print(name, len(p.graph.node), "nodes,", len(p.graph.input), "inputs:", [i.name for i in p.graph.input])
