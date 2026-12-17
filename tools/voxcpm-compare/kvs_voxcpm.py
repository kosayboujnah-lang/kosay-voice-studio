"""VoxCPM2 voice cloning on the CPU with ONNX Runtime (no PyTorch, no llama.cpp: only signed runtimes).

The voice comes only from the user's own recording: no preset voice is involved. Port of the reference loop in
soniqo/speech-core (onnx_voxcpm2_tts.cpp, Apache-2.0) for the soniqo/VoxCPM2-ONNX bundle (VoxCPM2 by OpenBMB,
Apache-2.0), with the unified decoder graph converted to 8-bit weights by kvs-build/voxcpm/q8.py.

The unified graph is split into prefill and token-step graphs (kvs-build/voxcpm/split.py) that share one weights
file: ONNX Runtime runs every node of a graph on each call, so the unified graph re-ran the prefill at every step.
Model folder (downloaded on demand): voxcpm2-prefill.q8.onnx, voxcpm2-step.q8.onnx, voxcpm2-decoder.q8.onnx.data,
voxcpm2-audio-encoder.onnx,
voxcpm2-audio-decoder.onnx, tokenizer.json.
"""
import json
import os
import re
import threading
from pathlib import Path

import numpy as np

COND_RATE = 16000
OUT_RATE = 48000
REF_SAMPLES = 102400          # 6.4 s @ 16 kHz: the encoder window
REF_STRIDE = 2560             # samples per latent frame
MAX_REF_FRAMES = REF_SAMPLES // REF_STRIDE
PATCH, FEAT = 4, 64
PRED = PATCH * FEAT
HIDDEN = 2048
BASE_LAYERS, RES_LAYERS, KV_HEADS, HEAD_DIM = 28, 8, 2, 128
CHUNK_FRAMES = 64             # decoder window: 64 steps = 10.24 s
SAMPLES_PER_STEP = 7680       # 160 ms @ 48 kHz
MIN_STOP_STEPS = 8
FILES = ["voxcpm2-prefill.q8.onnx", "voxcpm2-step.q8.onnx", "voxcpm2-decoder.q8.onnx.data", "voxcpm2-audio-encoder.onnx",
         "voxcpm2-audio-decoder.onnx", "tokenizer.json"]


class Tokenizer:
    """Llama-style BPE with byte fallback (tokenizer.json of VoxCPM2), in pure Python."""

    def __init__(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        model = data["model"]
        self.vocab = model["vocab"]
        self.ranks = {}
        for i, merge in enumerate(model["merges"]):
            a, b = merge.split(" ") if isinstance(merge, str) else merge
            self.ranks[(a, b)] = i
        self.bos = self.vocab.get("<s>", 1)

    def encode(self, text):
        pieces = list("▁" + text.replace(" ", "▁"))
        while len(pieces) > 1:
            best, at = None, -1
            for i in range(len(pieces) - 1):
                rank = self.ranks.get((pieces[i], pieces[i + 1]))
                if rank is not None and (best is None or rank < best):
                    best, at = rank, i
            if best is None:
                break
            pieces[at:at + 2] = [pieces[at] + pieces[at + 1]]
        ids = []
        for piece in pieces:
            if piece in self.vocab:
                ids.append(self.vocab[piece])
            else:
                ids.extend(self.vocab.get(f"<0x{b:02X}>", 0) for b in piece.encode("utf-8"))
        return ids

    def token(self, name):
        return self.vocab[name]


def _resample(audio, src, dst):
    if src == dst:
        return audio.astype(np.float32)
    n = int(round(len(audio) * dst / src))
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)


def prepare_reference(pcm16k):
    """Trim leading silence and lift quiet clips (same recipe as speech-core)."""
    mono = np.asarray(pcm16k, dtype=np.float32)
    if not len(mono):
        return mono
    gate = max(0.01, 0.1 * float(np.abs(mono).max()))
    win = 320
    usable = len(mono) // win * win
    if usable:
        rms = np.sqrt((mono[:usable].reshape(-1, win) ** 2).mean(axis=1))
        loud = np.nonzero(rms > gate)[0]
        if len(loud) and loud[0] > 0:
            start = loud[0] * win
            mono = mono[start - min(start, COND_RATE // 10):]
    peak = float(np.abs(mono).max())
    rms = float(np.sqrt((mono ** 2).mean()))
    if peak > 1e-6 and rms < 0.04:
        mono = mono * min(0.08 / rms, 0.95 / peak)
    return mono


def split_text(text, limit=180):
    """Sentences of at most ~limit characters (the prefill window is 512 tokens)."""
    parts, current = [], ""
    for sentence in re.split(r"(?<=[.!?؟!…\n،,;؛])\s+", text.strip()):
        if not sentence:
            continue
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > limit // 3 else limit
            parts.append(sentence[:cut].strip()); sentence = sentence[cut:].strip()
        if current and len(current) + len(sentence) + 1 > limit:
            parts.append(current); current = sentence
        else:
            current = (current + " " + sentence).strip()
    if current:
        parts.append(current)
    return parts


class VoxCPM2:
    def __init__(self, folder, threads=None):
        import onnxruntime as ort
        folder = Path(folder)
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads or max(1, min(8, os.cpu_count() or 4))  # all logical cores: 25% faster than physical only
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        options.add_session_config_entry("session.use_env_allocators", "0")
        providers = ["CPUExecutionProvider"]
        self.prefill = ort.InferenceSession(str(folder / "voxcpm2-prefill.q8.onnx"), options, providers=providers)
        self.step = ort.InferenceSession(str(folder / "voxcpm2-step.q8.onnx"), options, providers=providers)
        self.encoder = ort.InferenceSession(str(folder / "voxcpm2-audio-encoder.onnx"), options, providers=providers)
        self.decoder = ort.InferenceSession(str(folder / "voxcpm2-audio-decoder.onnx"), options, providers=providers)
        self.tok = Tokenizer(folder / "tokenizer.json")
        self.audio_start = self.tok.token("<|audio_start|>")
        self.ref_start = self.tok.token("<|ref_audio_start|>")
        self.ref_end = self.tok.token("<|ref_audio_end|>")
        self.prefill_out = [o.name for o in self.prefill.get_outputs()]
        self.step_out = [o.name for o in self.step.get_outputs()]
        self.max_text = {i.name: i for i in self.prefill.get_inputs()}["audio_feats"].shape[1]
        self.lock = threading.Lock()
        self.cancel = threading.Event()

    # -- reference ---------------------------------------------------------------------------------------------
    def encode_reference(self, pcm16k):
        """Returns (ref_feats, prompt_feats): latent frames of the first and of the last 6.4 s."""
        mono = prepare_reference(pcm16k)
        frames = int(np.clip((min(len(mono), REF_SAMPLES) + REF_STRIDE - 1) // REF_STRIDE, 1, MAX_REF_FRAMES))
        name = self.encoder.get_inputs()[0].name

        def run(left_pad):
            window = np.zeros(REF_SAMPLES, np.float32)
            if left_pad:
                tail = mono[-REF_SAMPLES:]
                window[REF_SAMPLES - len(tail):] = tail
            else:
                head = mono[:REF_SAMPLES]
                window[:len(head)] = head
            out = self.encoder.run(None, {name: window[None]})[0].reshape(MAX_REF_FRAMES, PRED)
            return out[MAX_REF_FRAMES - frames:] if left_pad else out[:frames]

        return run(False), run(True)

    # -- synthesis ---------------------------------------------------------------------------------------------
    def synthesize_part(self, text, ref, prompt=None, prompt_text="", seed=0, progress=None):
        """One sentence. ref = (ref_feats, prompt_feats). prompt_text: exact words of a reference shorter than 6.4 s."""
        ref_feats, prompt_feats = ref
        use_prompt = bool(prompt_text) and prompt_feats is not None and len(prompt_feats) > 0
        n = self.max_text
        tokens = np.zeros((1, n), np.int64); tmask = np.zeros((1, n), np.float32)
        feats = np.zeros((1, n, PATCH, FEAT), np.float32); amask = np.zeros((1, n), np.float32)
        pos = 0
        if len(ref_feats):
            tokens[0, pos] = self.ref_start; tmask[0, pos] = 1; pos += 1
            feats[0, pos:pos + len(ref_feats)] = ref_feats.reshape(-1, PATCH, FEAT); amask[0, pos:pos + len(ref_feats)] = 1
            pos += len(ref_feats)
            tokens[0, pos] = self.ref_end; tmask[0, pos] = 1; pos += 1
        budget = n - pos - (len(prompt_feats) if use_prompt else 0)
        target = self.tok.encode(text)
        if use_prompt:
            spacer = "" if prompt_text.endswith(" ") or text.startswith(" ") else " "
            ids = self.tok.encode(prompt_text + spacer) + target
        else:
            ids = target
        ids = (ids + [self.audio_start])[-budget:] if len(ids) + 1 > budget and use_prompt else ids + [self.audio_start]
        if len(ids) > budget:
            ids = ids[:budget - 1] + [self.audio_start]
        tokens[0, pos:pos + len(ids)] = ids; tmask[0, pos:pos + len(ids)] = 1; pos += len(ids)
        if use_prompt:
            k = min(len(prompt_feats), n - pos)
            feats[0, pos:pos + k] = prompt_feats[:k].reshape(-1, PATCH, FEAT); amask[0, pos:pos + k] = 1; pos += k
        context = pos

        feed = {"text_tokens": tokens, "text_mask": tmask, "audio_feats": feats, "audio_mask": amask,
                "ctx_len": np.array(context, np.int64)}
        lm, resid, pfc, base, rcache = self.prefill.run(self.prefill_out, feed)

        max_steps = int(min(2048 - context, 60 + len(target) * 1.4))
        full = context + max_steps

        def pad(cache):
            out = np.zeros(cache.shape[:4] + (full, cache.shape[5]), np.float32)
            out[:, :, :, :, :context] = cache[:, :, :, :, :context]
            return out

        base, rcache = pad(base), pad(rcache)
        rng = np.random.default_rng(seed or None)
        frames, pcm = [], []
        for step in range(max_steps):
            if self.cancel.is_set():
                raise InterruptedError("cancelled")
            feed = {"ts_lm_hidden": lm, "ts_residual_hidden": resid, "ts_prefix_feat_cond": pfc,
                    "ts_base_cache": base, "ts_residual_cache": rcache,
                    "ts_position_id": np.array(context + step, np.int64),
                    "ts_noise": rng.standard_normal((1, FEAT, PATCH)).astype(np.float32)}
            pred, stop, lm, resid, base, rcache = self.step.run(self.step_out, feed)
            pfc = pred.reshape(1, PATCH, FEAT)
            frames.append(pfc.reshape(PRED))
            if progress:
                progress(step + 1, max_steps)
            stop = stop.reshape(-1)
            done = stop[1] > stop[0] and step + 1 > MIN_STOP_STEPS
            if len(frames) == CHUNK_FRAMES or done or step == max_steps - 1:
                pcm.append(self._decode(frames)); frames = []
            if done:
                break
        return np.concatenate(pcm) if pcm else np.zeros(0, np.float32)

    def _decode(self, frames):
        x = np.zeros((FEAT, CHUNK_FRAMES * PATCH), np.float32)
        for i, f in enumerate(frames):
            x[:, i * PATCH:(i + 1) * PATCH] = f.reshape(PATCH, FEAT).T
        name = self.decoder.get_inputs()[0].name
        out = self.decoder.run(None, {name: x.reshape(1, CHUNK_FRAMES, PRED)})[0].reshape(-1)
        return out[:len(frames) * SAMPLES_PER_STEP].astype(np.float32)

    def synthesize(self, text, ref, prompt_text="", seed=0, progress=None, pause=0.25):
        parts = split_text(text)
        out = []
        with self.lock:
            self.cancel.clear()
            for i, part in enumerate(parts):
                report = (lambda s, t, i=i: progress((i + s / t) / len(parts))) if progress else None
                out.append(self.synthesize_part(part, ref, prompt_text=prompt_text, seed=seed, progress=report))
                if i < len(parts) - 1:
                    out.append(np.zeros(int(OUT_RATE * pause), np.float32))
        return np.concatenate(out) if out else np.zeros(0, np.float32)
