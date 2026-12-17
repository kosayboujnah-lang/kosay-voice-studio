"""Reference audio from the official VoxCPM2 (PyTorch, CPU), no voice cloning."""
import inspect, sys, time, json
import numpy as np, soundfile as sf, torch
from voxcpm import VoxCPM
texts = json.load(open("texts.json", encoding="utf-8"))
model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
print("generate signature:", inspect.signature(model.generate))
sr = getattr(model.tts_model, "sample_rate", 48000); print("sample rate", sr)
for key, text in texts.items():
    for seed in (1, 2):
        torch.manual_seed(seed); np.random.seed(seed); t = time.time()
        wav = model.generate(text=text, cfg_value=2.0, inference_timesteps=10)
        sf.write(f"out/official-{key}-s{seed}.wav", np.asarray(wav, np.float32), sr)
        print(key, seed, f"{len(wav)/sr:.2f}s audio in {time.time()-t:.0f}s", flush=True)
