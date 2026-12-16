// In-browser Piper text-to-speech for Kosay Voice Studio (no server: runs on the visitor's device).
// - phonemes: piper_phonemize (espeak-ng) compiled to WASM (vendor/piper_phonemize.js, MIT glue from
//   @mintplex-labs/piper-tts-web; .wasm/.data loaded from the @diffusionstudio/piper-wasm CDN build)
// - inference: onnxruntime-web (global `ort`, loaded in index.html)
// - models: official rhasspy/piper-voices on Hugging Face, cached in the browser after the first download
import { createPiperPhonemize } from "./vendor/piper_phonemize.js";

const PIPER_WASM = "https://cdn.jsdelivr.net/npm/@diffusionstudio/piper-wasm@1.0.0/build/piper_phonemize";
const ORT_WASM = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.18.0/dist/";
const CACHE = "kosay-voice-models-v1";
const sessions = new Map();

async function fetchCached(url, onProgress) {
  const cache = "caches" in self ? await caches.open(CACHE) : null;
  const hit = cache && (await cache.match(url));
  if (hit) { onProgress?.(1); return hit.arrayBuffer(); }
  const res = await fetch(url);
  if (!res.ok) throw new Error("تعذّر تحميل النموذج (" + res.status + ")");
  const total = +res.headers.get("content-length") || 0;
  const reader = res.body.getReader(); const parts = []; let got = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; parts.push(value); got += value.length; if (total) onProgress?.(got / total); }
  const blob = new Blob(parts);
  if (cache) { try { await cache.put(url, new Response(blob)); } catch { /* storage full: keep going */ } }
  return blob.arrayBuffer();
}

async function session(modelUrl, onProgress) {
  if (sessions.has(modelUrl)) return sessions.get(modelUrl);
  const p = (async () => {
    ort.env.wasm.wasmPaths = ORT_WASM; ort.env.wasm.numThreads = 1;
    const config = JSON.parse(new TextDecoder().decode(await fetchCached(modelUrl + ".json")));
    const model = await fetchCached(modelUrl, onProgress);
    const s = await ort.InferenceSession.create(model, { executionProviders: ["wasm"] });
    return { s, config };
  })();
  sessions.set(modelUrl, p);
  try { return await p; } catch (e) { sessions.delete(modelUrl); throw e; }
}

function phonemize(text, espeakVoice) {
  return new Promise((resolve, reject) => {
    createPiperPhonemize({
      print: (d) => resolve(JSON.parse(d).phoneme_ids),
      printErr: (m) => reject(new Error(m)),
      locateFile: (u) => (u.endsWith(".wasm") ? PIPER_WASM + ".wasm" : u.endsWith(".data") ? PIPER_WASM + ".data" : u),
    }).then((m) => m.callMain(["-l", espeakVoice, "--input", JSON.stringify([{ text }]), "--espeak_data", "/espeak-ng-data"])).catch(reject);
  });
}

function chunks(text, max = 300) {
  const out = []; let cur = "";
  for (const s of text.replace(/\s+/g, " ").trim().split(/(?<=[.!?…;:])\s+/)) {
    if ((cur + " " + s).trim().length > max && cur) { out.push(cur.trim()); cur = s; } else cur += " " + s;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

/** text -> { pcm: Float32Array, rate } */
export async function speak(text, { model, speaker = null, speed = 1, onProgress } = {}) {
  const { s, config } = await session(model, onProgress);
  const inf = config.inference || {};
  const pcms = [];
  for (const part of chunks(text)) {
    const ids = await phonemize(part, config.espeak.voice);
    const feeds = {
      input: new ort.Tensor("int64", ids, [1, ids.length]),
      input_lengths: new ort.Tensor("int64", [ids.length]),
      scales: new ort.Tensor("float32", [inf.noise_scale ?? 0.667, (inf.length_scale ?? 1) / speed, inf.noise_w ?? 0.8]),
    };
    if (config.num_speakers > 1) feeds.sid = new ort.Tensor("int64", [speaker ?? 0]);
    const { output } = await s.run(feeds);
    pcms.push(output.data, new Float32Array(Math.round(config.audio.sample_rate * 0.18)));
  }
  const n = pcms.reduce((a, p) => a + p.length, 0), pcm = new Float32Array(n); let o = 0;
  for (const p of pcms) { pcm.set(p, o); o += p.length; }
  let peak = 0; for (const v of pcm) peak = Math.max(peak, Math.abs(v));
  if (peak > 0) for (let i = 0; i < n; i++) pcm[i] *= 0.92 / peak;
  return { pcm, rate: config.audio.sample_rate };
}

export function toWav(pcm, rate) {
  const b = new ArrayBuffer(44 + pcm.length * 2), v = new DataView(b);
  const w = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, pcm[i])) * 32767, true);
  return new Blob([b], { type: "audio/wav" });
}

export function toMp3(pcm, rate) {
  const enc = new lamejs.Mp3Encoder(1, rate, 128), s = new Int16Array(pcm.length), out = [];
  for (let i = 0; i < pcm.length; i++) s[i] = Math.max(-1, Math.min(1, pcm[i])) * 32767;
  for (let i = 0; i < s.length; i += 1152) { const d = enc.encodeBuffer(s.subarray(i, i + 1152)); if (d.length) out.push(new Uint8Array(d)); }
  const end = enc.flush(); if (end.length) out.push(new Uint8Array(end));
  return new Blob(out, { type: "audio/mpeg" });
}
