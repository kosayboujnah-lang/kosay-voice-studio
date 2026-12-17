"""Export OpenVoice V2's tone colour converter (MIT, MyShell.ai) to ONNX so the app can run it with ONNX Runtime.

Runs in GitHub Actions (tools/../.github/workflows/openvoice-onnx.yml): PyTorch is only needed here, never in the app.
usage: python tools/export_openvoice_onnx.py <checkpoint dir with config.json + checkpoint.pth> <out dir>
"""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from openvoice.models import SynthesizerTrn  # noqa: E402
from openvoice.utils import get_hparams_from_file  # noqa: E402

ckpt, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
hps = get_hparams_from_file(ckpt / "config.json")
model = SynthesizerTrn(0, hps.data.filter_length // 2 + 1, n_speakers=hps.data.n_speakers, **hps.model)
model.load_state_dict(torch.load(ckpt / "checkpoint.pth", map_location="cpu", weights_only=False)["model"], strict=False)
model.eval()
for m in model.modules():  # weight norm folded into plain weights for export
    try:
        torch.nn.utils.remove_weight_norm(m)
    except (ValueError, AttributeError):
        pass
for p in model.parameters():
    p.requires_grad_(False)
for b in model.buffers():
    b.requires_grad_(False)
torch.set_grad_enabled(False)


class RefEncoder(torch.nn.Module):
    def forward(self, spec):  # spec: [1, 513, T] magnitude
        return model.ref_enc(spec.transpose(1, 2)).unsqueeze(-1)  # [1, 256, 1]


class Converter(torch.nn.Module):
    def forward(self, spec, spec_lengths, se_src, se_tgt, tau):
        return model.voice_conversion(spec, spec_lengths, sid_src=se_src, sid_tgt=se_tgt, tau=tau)[0]  # [1, 1, samples]


spec = torch.rand(1, hps.data.filter_length // 2 + 1, 200)
se = RefEncoder()(spec)
lengths, tau = torch.LongTensor([200]), torch.tensor(0.3)
torch.onnx.export(RefEncoder(), (spec,), out / "ref_encoder.onnx", input_names=["spec"], output_names=["se"],
                  dynamic_axes={"spec": {2: "frames"}}, opset_version=17, dynamo=False)
torch.onnx.export(Converter(), (spec, lengths, se, se, tau), out / "converter.onnx",
                  input_names=["spec", "spec_lengths", "se_src", "se_tgt", "tau"], output_names=["audio"],
                  dynamic_axes={"spec": {2: "frames"}, "audio": {2: "samples"}}, opset_version=17, dynamo=False)

# check: ONNX Runtime must match PyTorch (tau=0 removes the random noise term)
import onnxruntime as ort  # noqa: E402
spec = torch.rand(1, hps.data.filter_length // 2 + 1, 321)
ref = ort.InferenceSession(str(out / "ref_encoder.onnx")).run(None, {"spec": spec.numpy()})[0]
assert np.allclose(ref, RefEncoder()(spec).detach().numpy(), atol=1e-3), "ref_encoder mismatch"
zero = torch.tensor(0.0)
want = Converter()(spec, torch.LongTensor([321]), se, se, zero).detach().numpy()
got = ort.InferenceSession(str(out / "converter.onnx")).run(None, {"spec": spec.numpy(), "spec_lengths": np.array([321], dtype=np.int64),
                                                                  "se_src": se.detach().numpy(), "se_tgt": se.detach().numpy(), "tau": np.array(0.0, dtype=np.float32)})[0]
print("max diff", float(np.abs(want - got).max()), "shape", got.shape)
assert np.abs(want - got).max() < 1e-2, "converter mismatch"
print("ok")
