// Kosay Voice Studio UI: one interface for the website (Piper in the browser) and the Windows app (local engine).
import { PRESETS, render, isNeutral } from "./fx.js";

const $ = (id) => document.getElementById(id);
const APP = new URLSearchParams(location.search).has("app");
document.body.classList.toggle("app", APP);
const LANGS = { ar: "العربية", tn: "التونسية", fr: "الفرنسية", en: "الإنجليزية" };
const KIND = { male: "رجالي", female: "نسائي", character: "شخصية كرتونية" };
const STYLE_SPEED = { natural: 1, calm: 0.92, bright: 1.08, firm: 0.98, happy: 1.02, surprise: 1.01, excited: 1.1 };
const SLIDERS = [
  ["pitch", "طبقة الصوت", -8, 8, 1, (v) => (v > 0 ? "+" : "") + v],
  ["speed", "السرعة", 0.65, 1.6, 0.05, (v) => (+v).toFixed(2) + "×"],
  ["bass", "الجهير (Bass)", -8, 8, 1, (v) => v + " dB"],
  ["treble", "الحدّة (Treble)", -8, 8, 1, (v) => v + " dB"],
  ["warmth", "الدفء", 0, 1, 0.05, (v) => Math.round(v * 100) + "%"],
  ["reverb", "صدى القاعة", 0, 1, 0.05, (v) => Math.round(v * 100) + "%"],
  ["echo", "ترديد (Echo)", 0, 1, 0.05, (v) => Math.round(v * 100) + "%"],
  ["robot", "روبوت", 0, 1, 0.05, (v) => Math.round(v * 100) + "%"],
  ["phone", "راديو / هاتف", 0, 1, 0.05, (v) => Math.round(v * 100) + "%"],
];
const FEATURES = [
  ["free", "#2ED47A", "♡", "مجاني وبدون إعلانات", "لا اشتراك ولا تسجيل ولا علامة مائية على صوتك.", "نور"],
  ["voices", "#FFDA35", "◉", "20 صوتًا بأربع لغات", "أصوات رجالية ونسائية وكرتونية للعربية والتونسية والفرنسية والإنجليزية.", "آدم"],
  ["fx", "#FF9A3E", "✦", "مؤثرات وإعدادات جاهزة", "كرتوني، راوي، روبوت، استوديو، راديو، قاعة: بلمسة واحدة.", "فلفول"],
  ["en", "#4DA3FF", "⚡", "يعمل في المتصفّح", "الإنجليزية والفرنسية تتولّد على جهازك، ونصّك لا يغادره.", "Kathleen"],
  ["fr", "#B78CFF", "♪", "أصوات طبيعية متنوّعة", "خمسة أصوات فرنسية وخمسة إنجليزية بنبرات مختلفة.", "Pierre"],
  ["export", "#FF4747", "⬇", "MP3 وWAV", "استمع على الموجة التفاعلية ثمّ احفظ بالصيغة التي تريد.", "سليم"],
  ["offline", "#5EE6D0", "⌂", "تطبيق Windows دون إنترنت", "كلّ الأصوات تعمل محليًا، حتى على الأجهزة دون بطاقة رسومية.", "ياسمين"],
  ["clone", "#FF7EB6", "☺", "صوتك الشخصي (Windows)", "سجّل صوتك أو ارفع ملفًا تملكه، وولّد كلامًا جديدًا بنبرتك. المعالجة على جهازك فقط.", "مريم"],
];

let VOICES = [], current = null, lang = "ar", filter = "all", fx = { ...PRESETS.natural }, preset = "natural";
let result = null, busy = false, history = [], speakWeb = null, peaks = null, actx, analyser;
const audio = $("audio");
// website only: browser engine (onnxruntime-web) + MP3 encoder, loaded from the CDN
if (!APP) for (const src of ["https://cdn.jsdelivr.net/npm/onnxruntime-web@1.18.0/dist/ort.min.js", "https://cdn.jsdelivr.net/npm/lamejs@1.2.1/lame.min.js"]) { const s = document.createElement("script"); s.src = src; s.defer = true; document.head.append(s); }

const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
function notice(msg, bad = false) { const n = $("notice"); n.textContent = msg; n.classList.toggle("bad", bad); n.hidden = false; clearTimeout(notice.t); notice.t = setTimeout(() => (n.hidden = true), 4200); }
const voiceById = (id) => VOICES.find((v) => v.id === id);
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = r.headers.get("content-type")?.includes("json") ? await r.json() : null;
  if (!r.ok) throw new Error(data?.error || data?.message || r.statusText);
  return data;
}

// ---------- theme + motion ----------
const setTheme = (t) => { document.documentElement.dataset.theme = t; $("theme-icon").textContent = t === "dark" ? "☀" : "☾"; localStorage.setItem("kvs-theme", t); drawWave(); };
setTheme(localStorage.getItem("kvs-theme") || "dark");
$("theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
$("hero-eq").innerHTML = Array.from({ length: 26 }, (_, i) => `<i style="animation-delay:${(-(i * 0.37) % 1.2).toFixed(2)}s;animation-duration:${(0.8 + ((i * 7) % 5) / 10).toFixed(2)}s"></i>`).join("");
const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && (e.target.classList.add("in"), io.unobserve(e.target))), { threshold: 0.12 });
const reveal = (root = document) => root.querySelectorAll(".feature,.vcard,.section-head,.download>*,.video-card").forEach((el) => { if (!el.classList.contains("reveal")) { el.classList.add("reveal"); io.observe(el); } });

// ---------- feature clips (each explained by a different voice) ----------
const clip = new Audio(); let playingFeature = null;
$("features-grid").innerHTML = FEATURES.map(([id, c, ico, title, text, who]) => `<article class="feature" style="--c:${c}" data-clip="${id}">
  <span class="ico" aria-hidden="true">${ico}</span><h3>${title}</h3><p>${text}</p>
  <div class="say"><button type="button" aria-label="استمع إلى الشرح بصوت ${who}">▶</button><span>بصوت ${who}</span></div></article>`).join("");
$("features-grid").onclick = (e) => {
  const card = e.target.closest(".feature"); if (!card || !e.target.closest("button")) return;
  document.querySelectorAll(".feature.playing").forEach((x) => x.classList.remove("playing"));
  if (playingFeature === card.dataset.clip && !clip.paused) { clip.pause(); playingFeature = null; return; }
  audio.pause(); clip.src = `media/feat-${card.dataset.clip}.mp3`; clip.play(); playingFeature = card.dataset.clip; card.classList.add("playing");
};
clip.onended = () => { document.querySelectorAll(".feature.playing").forEach((x) => x.classList.remove("playing")); playingFeature = null; };

// ---------- voice selection ----------
function renderLangs() {
  $("language").innerHTML = Object.entries(LANGS).map(([k, n]) => `<button type="button" role="tab" data-l="${k}" aria-selected="${k === lang}">${n}</button>`).join("");
}
$("language").onclick = (e) => { const b = e.target.closest("[data-l]"); if (b) { lang = b.dataset.l; renderLangs(); fillVoices(); } };
function fillVoices() {
  $("voice").innerHTML = VOICES.filter((v) => v.group === lang).map((v) => `<option value="${v.id}">${v.name}</option>`).join("");
  selectVoice($("voice").value);
}
const canGenerate = (v) => APP || !!v?.web_model;
function selectVoice(id) {
  current = voiceById(id); if (!current) return;
  $("voice-kind").textContent = current.label + (canGenerate(current) ? "" : " · عيّنة جاهزة");
  $("voice-detail").textContent = current.note;
  $("style").innerHTML = current.styles.map((s) => `<option value="${s.id}">${s.name}</option>`).join("");
  $("web-note").hidden = canGenerate(current);
  $("web-note").innerHTML = "هذا الصوت يحتاج المحرّك الكامل: استمع إلى عيّنته هنا، أو <a class=\"link-btn\" href=\"#download\">نزّل تطبيق Windows</a> لتوليد أيّ نص به دون إنترنت.";
  $("generate-label").textContent = canGenerate(current) ? "ولّد الصوت" : "استمع للعيّنة";
  if (!$("script").value.trim() || $("script").dataset.example === "1") { $("script").value = current.example; $("script").dataset.example = "1"; }
  updateCount(); localStorage.setItem("kvs-voice", id);
}
$("voice").onchange = (e) => selectVoice(e.target.value);
$("sample").onclick = () => { $("script").value = current.example; $("script").dataset.example = "1"; updateCount(); };
$("voice-sample").onclick = () => playSample(current);
function updateCount() { const n = $("script").value.length; $("characters").textContent = `${n} / 2400`; $("generate").disabled = busy || (!n && canGenerate(current)); }
$("script").oninput = () => { $("script").dataset.example = "0"; updateCount(); };

// ---------- presets + sliders ----------
$("presets").innerHTML = Object.entries(PRESETS).map(([k, p]) => `<button type="button" class="preset" data-p="${k}" aria-pressed="${k === preset}"><span class="pi" aria-hidden="true">${p.icon}</span>${p.name}</button>`).join("");
$("sliders").innerHTML = SLIDERS.map(([k, n, a, b, s]) => `<label class="slider"><span>${n}</span><output id="o-${k}" dir="ltr"></output><input id="s-${k}" type="range" min="${a}" max="${b}" step="${s}"></label>`).join("");
function syncSliders() {
  for (const [k, , a, b, , f] of SLIDERS) { const el = $("s-" + k); el.value = fx[k]; $("o-" + k).textContent = f(fx[k]); el.style.setProperty("--p", ((fx[k] - a) / (b - a)) * 100 + "%"); }
  document.querySelectorAll(".preset").forEach((b) => b.setAttribute("aria-pressed", b.dataset.p === preset));
  $("fx-apply").disabled = !result?.raw;
}
$("presets").onclick = (e) => { const b = e.target.closest("[data-p]"); if (!b) return; preset = b.dataset.p; fx = { ...PRESETS[preset] }; syncSliders(); if (result?.raw) applyFx(); };
$("sliders").oninput = (e) => { const k = e.target.id?.slice(2); if (!k) return; fx[k] = +e.target.value; preset = "custom"; syncSliders(); };
$("fx-reset").onclick = () => { preset = "natural"; fx = { ...PRESETS.natural }; syncSliders(); if (result?.raw) applyFx(); };
$("fx-apply").onclick = () => applyFx();

// ---------- generation ----------
function setProgress(p, txt) { $("progress").hidden = false; $("progress-bar").style.width = Math.round(p * 100) + "%"; $("progress-text").textContent = txt; }
$("generate").onclick = async () => {
  if (!current || busy) return;
  if (!canGenerate(current)) return playSample(current);
  const text = $("script").value.trim(); if (!text) return;
  if (!APP && /[؀-ۿ]/.test(text)) return notice("هذا الصوت للنصوص " + LANGS[current.group] + ". اختر صوتًا عربيًا للنص العربي.", true);
  busy = true; $("generate").classList.add("busy"); updateCount();
  const t0 = performance.now();
  try {
    const style = $("style").value, speed = fx.speed * (APP ? 1 : STYLE_SPEED[style] ?? 1);
    let raw, rate, pitchRate = 1;
    if (APP) {
      setProgress(0.35, "جارٍ التوليد على جهازك…");
      const track = await api("/api/generate", { text, voice: current.id, style, clone: $("clone").value || undefined, speed: Math.min(1.6, Math.max(0.65, fx.speed)), pitch: Math.max(-6, Math.min(6, fx.pitch)) });
      ({ pcm: raw, rate } = await decodeUrl(`/api/audio/${track.id}`));
      history = (await api("/api/state")).history; renderHistory();
    } else {
      speakWeb ||= (await import("./piper-web.js")).speak;
      pitchRate = 2 ** (fx.pitch / 12);
      ({ pcm: raw, rate } = await speakWeb(text, { model: current.web_model, speaker: current.speaker, speed: speed / pitchRate,
        onProgress: (p) => setProgress(p, p < 1 ? `تحميل النموذج ${Math.round(p * 100)}% (مرّة واحدة فقط)` : "جارٍ التوليد…") }));
    }
    result = { raw, rate, pitchRate, voice: current, text, name: `kosay-voice-${current.id}` };
    await applyFx(true);
    if (!APP) { history.unshift({ ...result, created: Date.now() }); renderHistory(); }
    setProgress(1, "جاهز"); notice(`تمّ التوليد في ${((performance.now() - t0) / 1000).toFixed(1)} ث`);
  } catch (e) { console.error(e); notice("تعذّر التوليد: " + (e.message || e), true); }
  finally { busy = false; $("generate").classList.remove("busy"); updateCount(); setTimeout(() => ($("progress").hidden = true), 900); }
};
async function applyFx(autoplay = true) {
  if (!result?.raw) return;
  const neutral = isNeutral(fx) && result.pitchRate === 1;
  const out = neutral ? { pcm: result.raw, rate: result.rate } : await render(result.raw, result.rate, fx, result.pitchRate);
  result.pcm = out.pcm; result.mp3 = null; result.wav = toWav(out.pcm, out.rate); result.outRate = out.rate;
  $("fx-badge").hidden = isNeutral(fx);
  loadAudio(result.wav, out.pcm, result.voice.name, autoplay); syncSliders();
}
async function decodeUrl(url) {
  const buf = await (await fetch(url)).arrayBuffer();
  const ctx = new OfflineAudioContext(1, 1, 44100), dec = await ctx.decodeAudioData(buf.slice(0));
  return { pcm: dec.getChannelData(0).slice(), rate: dec.sampleRate, bytes: buf };
}
async function playSample(v) {
  try {
    const { pcm, rate, bytes } = await decodeUrl(v.sample);
    result = { raw: pcm, rate, pitchRate: 1, voice: v, text: v.example, name: `kosay-voice-${v.id}-sample`, sampleMp3: new Blob([bytes], { type: "audio/mpeg" }) };
    await applyFx(true); $("preview-name").textContent = v.name + " · عيّنة";
    document.querySelectorAll(".vcard").forEach((c) => c.classList.toggle("playing", c.dataset.id === v.id));
  } catch { notice("تعذّر تشغيل العيّنة", true); }
}

// ---------- player + interactive waveform ----------
function loadAudio(blob, pcm, name, autoplay) {
  clip.pause(); if (audio.src) URL.revokeObjectURL(audio.src);
  audio.src = URL.createObjectURL(blob); $("preview-name").textContent = name;
  peaks = computePeaks(pcm); $("wave-empty").hidden = true; drawWave();
  ["play", "save"].forEach((id) => ($(id).disabled = false));
  if (autoplay) play();
}
function play() {
  if (!actx) { try { actx = new AudioContext(); analyser = actx.createAnalyser(); analyser.fftSize = 128; actx.createMediaElementSource(audio).connect(analyser); analyser.connect(actx.destination); } catch { /* spectrum optional */ } }
  actx?.resume(); audio.play();
}
function computePeaks(pcm, n = 240) { const step = Math.max(1, Math.floor(pcm.length / n)), out = []; for (let i = 0; i < n; i++) { let m = 0; for (let j = i * step; j < (i + 1) * step && j < pcm.length; j++) m = Math.max(m, Math.abs(pcm[j])); out.push(m); } return out; }
function drawWave() {
  const c = $("wave"); if (!c) return; const g = c.getContext("2d"), dpr = devicePixelRatio || 1;
  const w = (c.width = c.clientWidth * dpr), h = (c.height = c.clientHeight * dpr); g.clearRect(0, 0, w, h); if (!peaks) return;
  const cs = getComputedStyle(document.documentElement), pos = audio.duration ? audio.currentTime / audio.duration : 0, bw = w / peaks.length;
  const grad = g.createLinearGradient(0, 0, w, 0); grad.addColorStop(0, "#FF4747"); grad.addColorStop(0.5, "#FF9A3E"); grad.addColorStop(1, "#FFDA35");
  peaks.forEach((p, i) => { const x = i * bw, played = x / w < pos; g.fillStyle = played ? grad : cs.getPropertyValue("--wave"); const bh = Math.max(2 * dpr, p * h * 0.86); g.beginPath(); g.roundRect(x + bw * 0.18, (h - bh) / 2, bw * 0.64, bh, bw * 0.3); g.fill(); });
  g.fillStyle = cs.getPropertyValue("--text"); g.fillRect(pos * w - dpr, 0, 2 * dpr, h);
}
function drawSpectrum() {
  const c = $("spectrum"), g = c.getContext("2d"), dpr = devicePixelRatio || 1, w = (c.width = c.clientWidth * dpr), h = (c.height = c.clientHeight * dpr);
  g.clearRect(0, 0, w, h);
  if (analyser && !audio.paused) { const d = new Uint8Array(analyser.frequencyBinCount); analyser.getByteFrequencyData(d); const bw = w / d.length; g.fillStyle = "#FFDA35"; d.forEach((v, i) => { const bh = (v / 255) * h; g.fillRect(i * bw, h - bh, bw * 0.7, bh); }); }
  drawWave(); if (!audio.paused) requestAnimationFrame(drawSpectrum);
}
const wavebox = $("wavebox"); let dragging = false;
const seekAt = (e) => { if (!audio.duration) return; const r = wavebox.getBoundingClientRect(); audio.currentTime = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * audio.duration; drawWave(); };
wavebox.onpointerdown = (e) => { dragging = true; wavebox.setPointerCapture(e.pointerId); seekAt(e); };
wavebox.onpointermove = (e) => { const r = wavebox.getBoundingClientRect(), u = (e.clientX - r.left) / r.width; if (audio.duration) { $("wave-hover").hidden = false; $("wave-hover").style.left = u * 100 + "%"; $("wave-hover-time").textContent = fmt(u * audio.duration); } if (dragging) seekAt(e); };
wavebox.onpointerup = () => (dragging = false); wavebox.onpointerleave = () => ($("wave-hover").hidden = true);
audio.ontimeupdate = () => { $("time").textContent = `${fmt(audio.currentTime)} / ${fmt(audio.duration || 0)}`; if (audio.paused) drawWave(); };
audio.onplay = () => { $("play-icon").textContent = "❚❚"; requestAnimationFrame(drawSpectrum); };
audio.onpause = audio.onended = () => { $("play-icon").textContent = "▶"; drawWave(); document.querySelectorAll(".vcard.playing").forEach((c) => c.classList.remove("playing")); };
$("play").onclick = () => (audio.paused ? play() : audio.pause());
addEventListener("resize", drawWave);
document.addEventListener("keydown", (e) => { if (e.code === "Space" && !/TEXTAREA|INPUT|SELECT|BUTTON/.test(document.activeElement.tagName) && !$("play").disabled) { e.preventDefault(); $("play").click(); } });

// ---------- save ----------
function toWav(pcm, rate) {
  const b = new ArrayBuffer(44 + pcm.length * 2), v = new DataView(b), w = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, pcm[i])) * 32767, true);
  return new Blob([b], { type: "audio/wav" });
}
function toMp3(pcm, rate) {
  const enc = new lamejs.Mp3Encoder(1, rate, 128), s = new Int16Array(pcm.length), out = [];
  for (let i = 0; i < pcm.length; i++) s[i] = Math.max(-1, Math.min(1, pcm[i])) * 32767;
  for (let i = 0; i < s.length; i += 1152) { const d = enc.encodeBuffer(s.subarray(i, i + 1152)); if (d.length) out.push(new Uint8Array(d)); }
  const end = enc.flush(); if (end.length) out.push(new Uint8Array(end)); return new Blob(out, { type: "audio/mpeg" });
}
function download(blob, name) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }
$("save").onclick = async () => {
  if (!result?.wav) return; const f = $("format").value;
  if (APP) {
    const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result.split(",")[1]); r.readAsDataURL(result.wav); });
    try { const { path } = await api("/api/save", { audio: b64, format: f, name: result.name }); notice("تمّ الحفظ: " + path); } catch (e) { notice(e.message, true); }
    return;
  }
  const blob = f === "wav" ? result.wav : (isNeutral(fx) && result.sampleMp3) || (result.mp3 ||= toMp3(result.pcm, result.outRate));
  download(blob, `${result.name}.${f}`);
};
if (APP) {
  $("save-label").textContent = "حفظ";
  $("choose-folder").onclick = async () => { try { $("folder").textContent = (await api("/api/folder", {})).folder; } catch (e) { notice(e.message, true); } };
  $("open-folder").onclick = () => api("/api/open-folder", {}).catch((e) => notice(e.message, true));
}

// ---------- history ----------
function renderHistory() {
  $("history-empty").hidden = history.length > 0; $("history-count").textContent = history.length ? `${history.length} مقطع` : "";
  $("history-list").innerHTML = history.slice(0, 30).map((h, i) => `<li><div><strong>${h.voice?.name || h.voice_name}</strong><small dir="auto">${(h.text || h.excerpt || "").slice(0, 110)}</small></div><span class="h-actions"><button class="btn btn-ghost btn-sm" data-i="${i}" aria-label="تشغيل">▶</button></span></li>`).join("");
}
$("history-list").onclick = async (e) => {
  const b = e.target.closest("[data-i]"); if (!b) return; const h = history[+b.dataset.i];
  if (APP) { const { pcm, rate } = await decodeUrl(`/api/audio/${h.id}`); result = { raw: pcm, rate, pitchRate: 1, voice: { name: h.voice_name, id: h.voice }, text: h.excerpt, name: `kosay-voice-${h.voice}` }; }
  else result = { ...h };
  applyFx(true);
};

// ---------- gallery ----------
function miniWave(id) { let s = [...id].reduce((a, c) => a + c.charCodeAt(0), 7); return Array.from({ length: 34 }, () => { s = (s * 9301 + 49297) % 233280; return `<i style="height:${20 + (s / 233280) * 80}%"></i>`; }).join(""); }
function renderGallery() {
  const counts = VOICES.reduce((a, v) => ((a[v.group] = (a[v.group] || 0) + 1), a), {});
  $("stat-voices").textContent = VOICES.length;
  $("filters").innerHTML = [["all", "الكلّ"], ...Object.entries(LANGS)].map(([k, n]) => `<button class="chip${filter === k ? " on" : ""}" data-f="${k}">${n} <small>${k === "all" ? VOICES.length : counts[k] || 0}</small></button>`).join("");
  $("voice-grid").innerHTML = VOICES.filter((v) => filter === "all" || v.group === filter).map((v) => `<li class="vcard" data-id="${v.id}">
    <div class="vhead"><span class="avatar ${v.gender}">${v.name.trim()[0]}</span><div><strong>${v.name}</strong><small>${v.label}</small></div></div>
    <div class="mini-wave" aria-hidden="true">${miniWave(v.id)}</div>
    <div class="vtags"><span>${LANGS[v.group]}</span><span>${KIND[v.gender] || ""}</span><span class="${canGenerate(v) ? "ok" : ""}">${APP ? "يعمل دون إنترنت" : v.web_model ? "توليد في المتصفّح" : "عيّنة + تطبيق Windows"}</span></div>
    <div class="vactions"><button class="btn btn-ghost btn-sm" data-s="${v.id}">▶ استمع</button><a class="btn btn-ghost btn-sm web-only" href="${v.sample}" download="kosay-voice-${v.id}-sample.mp3">⬇ العيّنة</a><button class="link-btn" data-use="${v.id}">استعمل الصوت</button></div></li>`).join("");
  reveal($("voice-grid"));
}
$("filters").onclick = (e) => { const b = e.target.closest("[data-f]"); if (b) { filter = b.dataset.f; renderGallery(); } };
$("voice-grid").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return; const v = voiceById(b.dataset.s || b.dataset.use);
  lang = v.group; renderLangs(); fillVoices(); $("voice").value = v.id; selectVoice(v.id);
  if (b.dataset.s) playSample(v); else $("studio").scrollIntoView({ behavior: "smooth" });
};

// ---------- guide video + download info ----------
$("guide-play").onclick = () => { const v = $("guide-video"); v.hidden = false; $("guide-play").hidden = true; v.play(); };
fetch("release.json").then((r) => (r.ok ? r.json() : null)).then((rel) => {
  if (!rel) return;
  document.querySelectorAll("[data-dl]").forEach((a) => (a.href = rel.url));
  document.querySelectorAll("[data-version]").forEach((e) => (e.textContent = rel.version));
  document.querySelectorAll("[data-size]").forEach((e) => (e.textContent = rel.size));
  document.querySelectorAll("[data-file]").forEach((e) => (e.textContent = rel.file));
  document.querySelectorAll("[data-disk]").forEach((e) => (e.textContent = rel.disk));
  if (rel.update) {
    document.querySelectorAll("[data-upd]").forEach((a) => (a.href = rel.update.url));
    document.querySelectorAll("[data-usize]").forEach((e) => (e.textContent = rel.update.size));
    document.querySelectorAll("[data-ufrom]").forEach((e) => (e.textContent = rel.update.from));
    $("dl-update").hidden = false;
  }
}).catch(() => {});
$("about-text").textContent = APP
  ? "كلّ الأصوات تعمل على جهازك دون إنترنت. تُحفظ ملفاتك في المجلد الذي تختاره."
  : "الأصوات الإنجليزية والفرنسية تتولّد كاملةً في متصفّحك بنماذج Piper مفتوحة المصدر، فلا يغادر نصّك جهازك. الأصوات العربية وصوت فلفول التونسي تحتاج المحرّك الكامل في تطبيق Windows.";

// ---------- boot ----------
(async () => {
  try {
    if (APP) {
      const [list, state] = await Promise.all([api("/v1/voices"), api("/api/state")]);
      VOICES = (list.voices || list).map((v) => ({ ...v, sample: `samples/${v.id}.mp3` }));
      history = state.history; $("folder").textContent = state.folder; renderHistory();
    } else VOICES = await (await fetch("voices.json")).json();
  } catch (e) { $("engine-pill").classList.add("bad"); $("engine-pill").lastChild.textContent = " تعذّر تشغيل المحرك"; notice("تعذّر تحميل الأصوات: " + e.message, true); return; }
  const saved = voiceById(localStorage.getItem("kvs-voice") || "");
  lang = saved ? saved.group : "ar"; renderLangs(); fillVoices(); if (saved) { $("voice").value = saved.id; selectVoice(saved.id); }
  syncSliders(); renderGallery(); renderHistory(); reveal();
})();

// ---------- personal voices (app only, 100% local) ----------
if (APP) {
  let clip64 = null, rec = null, chunks = [], recTimer = 0;
  const box = $("clone-box"), status = $("clone-status");
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const ready = () => ($("clone-save").disabled = !(clip64 && $("clone-consent").checked));
  const toB64 = (blob) => new Promise((res) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.readAsDataURL(blob); });
  const setClip = async (blob, label) => { clip64 = await toB64(blob); status.textContent = label; ready(); };
  async function loadClones(keep) {
    const d = await api("/api/clones").catch(() => null);
    if (!d?.available) return;
    box.hidden = false;
    const sel = $("clone"), was = keep ?? sel.value;
    sel.innerHTML = '<option value="">بدون (الصوت الأصلي)</option>' + d.voices.map((v) => `<option value="${v.id}">${esc(v.name)}</option>`).join("");
    sel.value = d.voices.some((v) => v.id === was) ? was : "";
    $("clone-list").innerHTML = d.voices.map((v) => `<li data-id="${v.id}"><span><b>${esc(v.name)}</b><small class="muted">${v.seconds} ث${v.has_recording ? "" : " · التسجيل محذوف"}</small></span>
      ${v.has_recording ? '<button type="button" class="btn btn-ghost btn-sm" data-act="play" aria-label="استمع إلى التسجيل">▶</button><button type="button" class="btn btn-ghost btn-sm" data-act="rec" title="احذف التسجيل واحتفظ بالصوت">🗑 التسجيل</button>' : ""}
      <button type="button" class="btn btn-ghost btn-sm danger" data-act="all" title="احذف الصوت الشخصي نهائيًا">🗑 الصوت</button></li>`).join("");
  }
  $("clone-consent").onchange = ready;
  $("clone-file").onchange = (e) => { const f = e.target.files[0]; if (f) setClip(f, `الملف: ${f.name}`); };
  $("clone-rec").onclick = async () => {
    if (rec) { rec.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      chunks = []; rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => { stream.getTracks().forEach((t) => t.stop()); clearTimeout(recTimer); rec = null; $("clone-rec").textContent = "● أعد التسجيل"; setClip(new Blob(chunks, { type: chunks[0]?.type || "audio/webm" }), "تمّ التسجيل ✓"); };
      rec.start(); $("clone-rec").textContent = "■ أوقف التسجيل"; status.textContent = "جارٍ التسجيل… اقرأ أيّ نصّ بصوت طبيعي.";
      recTimer = setTimeout(() => rec?.stop(), 30000);
    } catch { notice("تعذّر الوصول إلى الميكروفون. اختر ملفًا بدلًا من ذلك.", true); }
  };
  $("clone-save").onclick = async () => {
    $("clone-save").disabled = true; status.textContent = "جارٍ تحليل الصوت…";
    try {
      const v = await api("/api/clones/new", { name: $("clone-name").value, audio: clip64, consent: $("clone-consent").checked });
      clip64 = null; $("clone-consent").checked = false; $("clone-name").value = ""; status.textContent = "تمّ حفظ الصوت ✓";
      $("clone-box").querySelector("details").open = false; await loadClones(v.id); notice(`أُضيف الصوت «${v.name}». اختر صوتًا من فوق ثمّ ولّد.`);
    } catch (e) { status.textContent = e.message; notice(e.message, true); } finally { ready(); }
  };
  const player = new Audio();
  $("clone-list").onclick = async (e) => {
    const b = e.target.closest("button[data-act]"); if (!b) return;
    const id = b.closest("li").dataset.id, act = b.dataset.act;
    if (act === "play") { player.src = `/api/clones/${id}/recording`; player.play(); return; }
    if (act === "all" && !confirm("حذف هذا الصوت الشخصي وتسجيله نهائيًا من جهازك؟")) return;
    if (act === "rec" && !confirm("حذف التسجيل الأصلي؟ يبقى الصوت الشخصي قابلًا للاستعمال.")) return;
    await api("/api/clones/delete", { id, part: act === "rec" ? "recording" : "all" }).catch((err) => notice(err.message, true));
    loadClones();
  };
  loadClones();
}

// ---------- updates (app only; network only when the user asks) ----------
if (APP) {
  const dlg = $("upd"), body = $("upd-body"), bar = $("upd-bar");
  const mb = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const show = (id, on) => ($(id).hidden = !on);
  async function refresh() {
    const v = await api("/api/version").catch(() => null);
    if (!v) return;
    $("upd-current").textContent = v.version;
    show("upd-rollback", !!v.rollback);
    if (v.rollback) $("upd-rollback").textContent = `ارجع إلى الإصدار ${v.rollback.to}`;
    return v;
  }
  $("upd-open").onclick = () => { refresh(); dlg.showModal(); };
  $("upd-close").onclick = () => dlg.close();
  $("upd-check").onclick = async () => {
    $("upd-check").disabled = true; body.innerHTML = '<p class="muted small">جارٍ التحقّق…</p>'; show("upd-apply", false);
    try {
      const u = await api("/api/update/check");
      if (!u.available) { body.innerHTML = `<p>✓ لديك أحدث إصدار (${esc(u.current)}).</p>`; return; }
      const notes = (u.changelog.ar || u.changelog.en || []).map((x) => `<li>${esc(x)}</li>`).join("");
      body.innerHTML = `<p><b>الإصدار ${esc(u.latest)} متاح.</b></p><ul class="upd-notes">${notes}</ul>` +
        (u.full_installer_required
          ? `<p class="muted small">إصدارك قديم على التحديث السريع. <a href="https://kosay-studio.vercel.app/voice#download" target="_blank" rel="noopener">نزّل المثبّت الكامل</a>.</p>`
          : `<p class="muted small">حجم التحديث: <b>${mb(u.download_size)}</b> فقط (الأصوات غير المتغيّرة لا تُنزَّل من جديد).</p>`);
      show("upd-apply", !u.full_installer_required);
    } catch (e) { body.innerHTML = `<p class="bad">${esc(e.message)}</p>`; } finally { $("upd-check").disabled = false; }
  };
  $("upd-apply").onclick = async () => {
    show("upd-apply", false); $("upd-check").disabled = true; bar.hidden = false;
    await api("/api/update/apply", {}).catch((e) => notice(e.message, true));
    const tick = async () => {
      const v = await api("/api/version").catch(() => null); const s = v?.update || {};
      bar.firstElementChild.style.width = `${Math.round((s.progress || 0) * 100)}%`;
      if (s.message) body.innerHTML = `<p>${esc(s.message)}</p>`;
      if (s.phase === "done") { bar.hidden = true; show("upd-restart", true); refresh(); return; }
      if (s.phase === "error") { bar.hidden = true; body.innerHTML = `<p class="bad">${esc(s.message)}</p><p class="muted small">لم يتغيّر شيء في التطبيق.</p>`; $("upd-check").disabled = false; return; }
      setTimeout(tick, 700);
    };
    tick();
  };
  $("upd-restart").onclick = () => api("/api/update/restart", {}).catch((e) => notice(e.message, true));
  $("upd-rollback").onclick = async () => {
    if (!confirm("الرجوع إلى الإصدار السابق؟ أصواتك وإعداداتك تبقى كما هي.")) return;
    try { const r = await api("/api/update/rollback", {}); body.innerHTML = `<p>رجعنا إلى الإصدار ${esc(r.version)}. أعد تشغيل التطبيق.</p>`; show("upd-restart", true); refresh(); }
    catch (e) { notice(e.message, true); }
  };
}
