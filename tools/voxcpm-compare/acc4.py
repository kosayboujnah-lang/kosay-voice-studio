"""Set accuracy_level=4 (int8 compute, the fast CPU kernel) on every MatMulNBits node of the given graphs."""
import sys
import onnx
from onnx import helper
for path in sys.argv[1:]:
    m = onnx.load(path, load_external_data=False); n = 0
    for node in m.graph.node:
        if node.op_type == "MatMulNBits":
            for a in list(node.attribute):
                if a.name == "accuracy_level": node.attribute.remove(a)
            node.attribute.append(helper.make_attribute("accuracy_level", 4)); n += 1
    onnx.save(m, path); print(path, n, "nodes")
