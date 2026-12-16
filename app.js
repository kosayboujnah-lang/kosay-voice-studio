import { speak, toWav, toMp3 } from "./piper-web.js";

const $ = (id) => document.getElementById(id);
const STYLE_SPEED = { natural: 1, calm: 0.92, bright: 1.08, firm: 0.98, happy: 1.02, surprise: 1.01, excited: 1.1 };
const LANGS = { ar: "العربية", tn: "التونسية", fr: "الفرنسية", en: "الإنجليزية" };
const KIND = { male: "رجالي", female: "نسائي", character: "شخصية كرتونية" };
let VOICES = [], current = null, result = null, busy = false, filter = "all";
const history = [];

const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
function notice(msg, bad = false) { const n = $("notice"); n.textContent = msg; n.classList.toggle("bad", bad); n.hidden = false; clearTimeout(notice.t); notice.t = setTimeout(() => (n.hidden = true), 4200); }
function download(blob, name) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }
const voiceById = (id) => VOICES.find((v) => v.id === id);

// ---------- theme ----------
const theme = localStorage.getItem("kvs-theme") || "dark";
document.documentElement.dataset.theme = theme; $("theme-icon").textContent = theme === "dark" ? "☀" : "☾";
$("theme").onclick = () => { const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; document.documentElement.dataset.theme = t; localStorage.setItem("kvs-theme", t); $("theme-icon").textContent = t === "dark" ? "☀" : "☾"; drawWave(); };

// ---------- voice selection ----------
function fillVoices() {
  const lang = $("language").value;
  $("voice").innerHTML = VOICES.filter((v) => v.group === lang).map((v) => `<option value="${v.id}">${v.name}</option>`).join("");
  selectVoice($("voice").value);
}
function selectVoice(id) {
  current = voiceById(id); if (!current) return;
  $("voice-kind").textContent = current.label + (current.web_model ? " · يعمل في المتصفّح" : " · عيّنة جاهزة");
  $("voice-detail").textContent = current.note;
  $("style").innerHTML = current.styles.map((s) => `<option value="${s.id}">${s.name}</option>`).join("");
  const web = !!current.web_model;
  $("web-note").hidden = web;
  $("web-note").textContent = web ? "" : "هذا الصوت يحتاج محرّك تطبيق Windows. استمع إلى عيّنته أو نزّلها من قائمة الأصوات أسفله.";
  $("generate-label").textContent = web ? "ولّد الصوت" : "استمع للعيّنة";
  if (!$("script").value.trim() || $("script").dataset.example === "1") { $("script").value = current.example; $("script").dataset.example = "1"; }
  updateCount(); localStorage.setItem("kvs-voice", id);
}
$("language").onchange = fillVoices;
$("voice").onchange = (e) => selectVoice(e.target.value);
$("speed").oninput = (e) => ($("speed-value").textContent = (+e.target.value).toFixed(2) + "×");
$("sample").onclick = () => { $("script").value = current.example; $("script").dataset.example = "1"; updateCount(); };
$("voice-sample").onclick = () => playUrl(current.sample, current.name + " · عيّنة");
function updateCount() { const n = $("script").value.length; $("characters").textContent = `${n} / 2400`; $("generate").disabled = busy || (!n && !!current?.web_model); }
$("script").oninput = () => { $("script").dataset.example = "0"; updateCount(); };

// ---------- generation ----------
$("generate").onclick = async () => {
  if (!current) return;
  if (!current.web_model) { playUrl(current.sample, current.name + " · عيّنة"); return; }
  const text = $("script").value.trim(); if (!text) return;
  if (/[؀-ۿ]/.test(text)) { notice("هذا الصوت للنصوص " + LANGS[current.group] + ". اختر صوتًا عربيًا للنص العربي.", true); return; }
  busy = true; updateCount(); $("progress").hidden = false; setProgress(0, "تحميل النموذج…");
  try {
    const speed = +$("speed").value * (STYLE_SPEED[$("style").value] ?? 1);
    const t0 = performance.now();
    const { pcm, rate } = await speak(text, { model: current.web_model, speaker: current.speaker, speed, onProgress: (p) => setProgress(p, p < 1 ? `تحميل النموذج ${Math.round(p * 100)}%` : "جارٍ التوليد…") });
    setProgress(1, "جاهز");
    result = { pcm, rate, voice: current, text, wav: toWav(pcm, rate) };
    history.unshift({ ...result, at: new Date() }); renderHistory();
    loadResult(result);
    notice(`تمّ التوليد في ${((performance.now() - t0) / 1000).toFixed(1)} ث`);
  } catch (e) { console.error(e); notice("تعذّر التوليد: " + (e.message || e), true); }
  finally { busy = false; updateCount(); setTimeout(() => ($("progress").hidden = true), 900); }
};
function setProgress(p, txt) { $("progress-bar").style.width = Math.round(p * 100) + "%"; $("progress-text").textContent = txt; }

// ---------- player + waveform ----------
const audio = $("audio");
let peaks = null;
function loadResult(r) {
  audio.src = URL.createObjectURL(r.wav); $("preview-name").textContent = r.voice.name;
  peaks = computePeaks(r.pcm); drawWave(); $("wave-empty").hidden = true;
  ["play", "save", "seek"].forEach((id) => ($(id).disabled = false)); audio.play();
}
async function playUrl(url, name) {
  try {
    const buf = await (await fetch(url)).arrayBuffer();
    const ctx = new (window.AudioContext || window.webkitAudioContext)(); const dec = await ctx.decodeAudioData(buf.slice(0)); ctx.close();
    result = { pcm: dec.getChannelData(0), rate: dec.sampleRate, voice: current, sampleUrl: url, mp3: new Blob([buf], { type: "audio/mpeg" }) };
    result.wav = toWav(result.pcm, result.rate);
    loadResult(result); $("preview-name").textContent = name;
  } catch (e) { notice("تعذّر تشغيل العيّنة", true); }
}
function computePeaks(pcm, n = 180) { const step = Math.max(1, Math.floor(pcm.length / n)), out = []; for (let i = 0; i < n; i++) { let m = 0; for (let j = i * step; j < (i + 1) * step && j < pcm.length; j++) m = Math.max(m, Math.abs(pcm[j])); out.push(m); } return out; }
function drawWave() {
  const c = $("wave"), g = c.getContext("2d"), w = (c.width = c.clientWidth * devicePixelRatio), h = (c.height = c.clientHeight * devicePixelRatio);
  g.clearRect(0, 0, w, h); if (!peaks) return;
  const cs = getComputedStyle(document.documentElement), pos = audio.duration ? audio.currentTime / audio.duration : 0, bw = w / peaks.length;
  peaks.forEach((p, i) => { const x = w - (i + 1) * bw; g.fillStyle = i / peaks.length < pos ? cs.getPropertyValue("--accent") : cs.getPropertyValue("--wave"); const bh = Math.max(2, p * h * 0.9); g.fillRect(x + 1, (h - bh) / 2, bw - 2, bh); });
}
audio.ontimeupdate = () => { $("time").textContent = `${fmt(audio.currentTime)} / ${fmt(audio.duration || 0)}`; $("seek").value = audio.duration ? (audio.currentTime / audio.duration) * 1000 : 0; drawWave(); };
audio.onplay = () => ($("play-icon").textContent = "❚❚"); audio.onpause = audio.onended = () => ($("play-icon").textContent = "▶");
$("play").onclick = () => (audio.paused ? audio.play() : audio.pause());
$("seek").oninput = (e) => audio.duration && (audio.currentTime = (e.target.value / 1000) * audio.duration);
addEventListener("resize", drawWave);
$("save").onclick = () => {
  if (!result) return; const f = $("format").value, base = `kosay-voice-${result.voice.id}-${Date.now()}`;
  download(f === "wav" ? result.wav : result.mp3 || toMp3(result.pcm, result.rate), `${base}.${f}`);
};

// ---------- history ----------
function renderHistory() {
  $("history-empty").hidden = history.length > 0; $("history-count").textContent = history.length ? `${history.length} مقطع` : "";
  $("history-list").innerHTML = history.map((h, i) => `<li><div><strong>${h.voice.name}</strong><small dir="auto">${h.text.slice(0, 90)}</small></div><span class="h-actions"><button class="quiet small" data-play="${i}">▶</button><button class="quiet small" data-mp3="${i}">MP3</button><button class="quiet small" data-wav="${i}">WAV</button></span></li>`).join("");
}
$("history-list").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return; const h = history[+(b.dataset.play ?? b.dataset.mp3 ?? b.dataset.wav)];
  if (b.dataset.play) loadResult(h); else if (b.dataset.mp3) download(toMp3(h.pcm, h.rate), `kosay-voice-${h.voice.id}.mp3`); else download(h.wav, `kosay-voice-${h.voice.id}.wav`);
};

// ---------- gallery ----------
function renderGallery() {
  const counts = VOICES.reduce((a, v) => ((a[v.group] = (a[v.group] || 0) + 1), a), {});
  $("voice-count").textContent = `${VOICES.length} صوتًا`;
  $("filters").innerHTML = [["all", "الكلّ"], ...Object.entries(LANGS)].map(([k, n]) => `<button class="chip${filter === k ? " on" : ""}" data-f="${k}">${n}${k !== "all" ? ` <small>${counts[k] || 0}</small>` : ""}</button>`).join("");
  $("voice-grid").innerHTML = VOICES.filter((v) => filter === "all" || v.group === filter).map((v) => `<li class="vcard">
    <div class="vhead"><span class="avatar ${v.gender}">${v.name.trim()[0]}</span><div><strong>${v.name}</strong><small>${v.label}</small></div></div>
    <div class="vtags"><span>${LANGS[v.group]}</span><span>${KIND[v.gender] || ""}</span><span class="${v.web_model ? "ok" : ""}">${v.web_model ? "توليد في المتصفّح" : "عيّنة + تطبيق Windows"}</span></div>
    <div class="vactions"><button class="quiet small" data-s="${v.id}">▶ استمع</button><a class="quiet small" href="${v.sample}" download="kosay-voice-${v.id}-sample.mp3">تنزيل العيّنة</a><button class="text-button" data-use="${v.id}">استعمل هذا الصوت</button></div></li>`).join("");
}
$("filters").onclick = (e) => { const b = e.target.closest("[data-f]"); if (b) { filter = b.dataset.f; renderGallery(); } };
$("voice-grid").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return; const v = voiceById(b.dataset.s || b.dataset.use);
  $("language").value = v.group; fillVoices(); $("voice").value = v.id; selectVoice(v.id);
  if (b.dataset.s) playUrl(v.sample, v.name + " · عيّنة"); else scrollTo({ top: 0, behavior: "smooth" });
};

// ---------- boot ----------
(async () => {
  VOICES = await (await fetch("voices.json")).json();
  const saved = voiceById(localStorage.getItem("kvs-voice") || "");
  $("language").value = saved ? saved.group : "ar"; fillVoices(); if (saved) { $("voice").value = saved.id; selectVoice(saved.id); }
  renderGallery(); renderHistory();
})();
