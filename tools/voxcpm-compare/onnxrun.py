"""Same texts through the ONNX graphs with kosay's port (voxcpm.py). Sessions are loaded one at a time to fit RAM.
python onnxrun.py <folder> <prefill.onnx> <step.onnx> <tag>"""
import gc, json, os, sys, time
import numpy as np, soundfile as sf, onnxruntime as ort
import kvs_voxcpm as voxcpm
folder, pre_name, step_name, tag = sys.argv[1:5]
texts = json.load(open("texts.json", encoding="utf-8"))
if os.environ.get("ONLY"): texts = {k: v for k, v in texts.items() if k in os.environ["ONLY"].split(",")}
opt = ort.SessionOptions(); opt.intra_op_num_threads = 4
import os
if os.environ.get("NO_FOLD"):  # keep FP16 weights + runtime Cast: fits the runner RAM (slow, diagnostic only)
    opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    opt.enable_cpu_mem_arena = False; opt.enable_mem_pattern = False
tok = voxcpm.Tokenizer(f"{folder}/tokenizer.json")


class Lazy:
    def __init__(self, path): self.path, self.s = path, None
    def get(self):
        if self.s is None: self.s = ort.InferenceSession(self.path, opt, providers=["CPUExecutionProvider"])
        return self.s
    def drop(self): self.s = None; gc.collect()


pre, step = Lazy(f"{folder}/{pre_name}"), Lazy(f"{folder}/{step_name}")
m = voxcpm.VoxCPM2.__new__(voxcpm.VoxCPM2)
import threading
m.tok = tok; m.audio_start = tok.token("<|audio_start|>"); m.ref_start = tok.token("<|ref_audio_start|>"); m.ref_end = tok.token("<|ref_audio_end|>")
m.decoder = ort.InferenceSession(f"{folder}/voxcpm2-audio-decoder.onnx", opt, providers=["CPUExecutionProvider"])
m.lock = threading.Lock(); m.cancel = threading.Event(); m.max_text = 512


class PreProxy:
    def run(self, outs, feed):
        step.drop(); r = pre.get().run(outs, feed); pre.drop(); return r
    def get_outputs(self): return pre.get().get_outputs()


class StepProxy:
    def run(self, outs, feed): return step.get().run(outs, feed)


m.prefill = PreProxy(); m.step = StepProxy()
m.prefill_out = [o.name for o in pre.get().get_outputs()]; pre.drop()
m.step_out = [o.name for o in step.get().get_outputs()]; step.drop()
for key, text in texts.items():
    for seed in ((1,) if os.environ.get("NO_FOLD") else (1, 2)):
        t = time.time()
        pcm = m.synthesize_part(text, (np.zeros((0, 256), np.float32), None), seed=seed)
        sf.write(f"out/{tag}-{key}-s{seed}.wav", pcm, 48000)
        print(tag, key, seed, f"{len(pcm)/48000:.2f}s audio in {time.time()-t:.0f}s", flush=True)
