"use strict";

const $ = id => document.getElementById(id);
const script = $("script");
const audio = $("audio");
const generate = $("generate");
const voiceSelect = $("voice");
const language = $("language");
const styleSelect = $("style");
const theme = $("theme");
const canvas = $("wave");
const seek = $("seek");
let catalog = [];
let current = null;
let ready = false;
let busy = false;
let noticeTimer;

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
  };
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? "تعذّر إكمال العملية.");
  return data;
}

function announce(message, error = false) {
  clearTimeout(noticeTimer);
  const notice = $("notice");
  notice.textContent = message;
  notice.classList.toggle("error", error);
  notice.hidden = false;
  noticeTimer = setTimeout(() => { notice.hidden = true; }, error ? 8200 : 5500);
}

function showTheme(next) {
  document.documentElement.dataset.theme = next;
  localStorage.setItem("kosay-theme", next);
  $("theme-icon").textContent = next === "dark" ? "☀" : "☾";
  theme.title = next === "dark" ? "الوضع الفاتح" : "الوضع الداكن";
  theme.setAttribute("aria-label", theme.title);
  drawWave();
}

function setFolder(path) {
  $("folder").textContent = path;
  $("folder").title = path;
}

function updateForm() {
  $("characters").textContent = `${script.value.length} / ${script.maxLength}`;
  generate.disabled = !ready || busy || !script.value.trim() || !voiceSelect.value;
  $("speed-value").textContent = `${Number($("speed").value).toFixed(2)}×`;
  const pitch = Number($("pitch").value);
  $("pitch-value").textContent = pitch > 0 ? `+${pitch}` : String(pitch);
}

function selectedVoice() {
  return catalog.find(item => item.id === voiceSelect.value);
}

function describeVoice() {
  const chosen = selectedVoice();
  if (!chosen) return;
  const previous = styleSelect.value;
  styleSelect.replaceChildren(...chosen.styles.map(item => new Option(item.name, item.id)));
  if (chosen.styles.some(item => item.id === previous)) styleSelect.value = previous;
  $("voice-kind").textContent = chosen.label;
  $("voice-detail").textContent = chosen.note;
  $("style-help").textContent = chosen.style_note;
  script.lang = chosen.group === "tn" ? "ar-TN" : chosen.group;
  updateForm();
}

function refreshVoices(preferred) {
  const matches = catalog.filter(item =>
    item.group === language.value || (language.value === "ar" && item.group === "tn")
  );
  voiceSelect.replaceChildren(...matches.map(item => new Option(item.name, item.id)));
  if (matches.some(item => item.id === preferred)) voiceSelect.value = preferred;
  describeVoice();
}

function formatTime(seconds) {
  const value = Math.max(0, Math.floor(Number(seconds) || 0));
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, "0")}`;
}

function drawWave() {
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const scale = Math.min(window.devicePixelRatio, 2);
  const width = Math.round(rect.width * scale);
  const height = Math.round(rect.height * scale);
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  const context = canvas.getContext("2d");
  const colors = getComputedStyle(document.documentElement);
  const accent = colors.getPropertyValue("--accent");
  const inactive = colors.getPropertyValue("--wave");
  context.clearRect(0, 0, width, height);
  if (!current) {
    context.fillStyle = colors.getPropertyValue("--outline");
    context.fillRect(10 * scale, height / 2, width - 20 * scale, scale);
    return;
  }
  const margin = 10 * scale;
  const span = width - 2 * margin;
  const count = Math.min(current.peaks.length, Math.max(14, Math.floor(rect.width / 4.3)));
  const step = span / count;
  const progress = audio.duration > 0 ? audio.currentTime / audio.duration : 0;
  for (let index = 0; index < count; index++) {
    const left = Math.floor(index * current.peaks.length / count);
    const right = Math.max(left + 1, Math.floor((index + 1) * current.peaks.length / count));
    const peak = Math.max(...current.peaks.slice(left, right));
    const bar = Math.max(2.5 * scale, Math.sqrt(peak) * height * 0.83);
    context.fillStyle = index / count <= progress ? accent : inactive;
    context.fillRect(margin + index * step, (height - bar) / 2, Math.max(scale, step * 0.56), bar);
  }
}

function updatePlayer() {
  const duration = Number.isFinite(audio.duration) ? audio.duration : current?.duration ?? 0;
  const paused = audio.paused || audio.ended;
  $("time").textContent = `${formatTime(audio.currentTime)} / ${formatTime(duration)}`;
  $("play-icon").textContent = paused ? "▶" : "Ⅱ";
  $("play").setAttribute("aria-label", paused ? "تشغيل المعاينة" : "إيقاف المعاينة مؤقتًا");
  seek.value = duration ? String(Math.round(audio.currentTime / duration * 1000)) : "0";
  drawWave();
}

function openTrack(track) {
  audio.pause();
  current = track;
  audio.src = track.url;
  $("wave-empty").hidden = true;
  $("play").disabled = false;
  $("save").disabled = false;
  seek.disabled = false;
  $("preview-name").textContent = track.voice_name;
  updatePlayer();
}

function renderHistory(entries) {
  const date = new Intl.DateTimeFormat("ar-TN", {dateStyle: "short", timeStyle: "short"});
  $("history-count").textContent = entries.length ? String(entries.length) : "";
  $("history-empty").hidden = entries.length > 0;
  $("history-list").replaceChildren(...entries.map(entry => {
    const row = document.createElement("li");
    const button = document.createElement("button");
    const title = document.createElement("span");
    const stamp = document.createElement("time");
    button.type = "button";
    button.className = "quiet";
    title.textContent = `${entry.voice_name} · ${entry.excerpt}`;
    stamp.dateTime = entry.created_at;
    stamp.textContent = `${formatTime(entry.duration)} · ${date.format(new Date(entry.created_at))}`;
    button.append(title, stamp);
    button.addEventListener("click", async () => {
      try {
        const track = await api(`/api/tracks/${entry.id}`);
        openTrack(track);
        script.value = track.text;
        const chosen = catalog.find(item => item.id === track.voice);
        if (chosen) {
          language.value = chosen.group === "tn" ? "tn" : chosen.group;
          refreshVoices(track.voice);
          styleSelect.value = track.style;
          $("speed").value = track.speed;
          $("pitch").value = track.pitch;
        }
        updateForm();
        $("wavebox").scrollIntoView({block: "nearest"});
      } catch (error) { announce(error.message, true); }
    });
    row.append(button);
    return row;
  }));
}

async function synthesize() {
  if (generate.disabled) return;
  busy = true;
  generate.classList.add("busy");
  generate.lastElementChild.textContent = "جارٍ التوليد…";
  updateForm();
  try {
    const track = await api("/api/generate", {
      text: script.value,
      voice: voiceSelect.value,
      speed: Number($("speed").value),
      pitch: Number($("pitch").value),
      style: styleSelect.value,
    });
    openTrack(track);
    renderHistory((await api("/api/state")).history);
    announce("المعاينة جاهزة.");
  } catch (error) { announce(error.message, true); }
  finally {
    busy = false;
    generate.classList.remove("busy");
    generate.lastElementChild.textContent = "ولّد الصوت";
    updateForm();
  }
}

generate.addEventListener("click", synthesize);
document.addEventListener("keydown", event => {
  if (event.key === "Enter" && event.ctrlKey) { event.preventDefault(); synthesize(); }
});
script.addEventListener("input", updateForm);
$("speed").addEventListener("input", updateForm);
$("pitch").addEventListener("input", updateForm);
language.addEventListener("change", () => refreshVoices());
voiceSelect.addEventListener("change", describeVoice);
theme.addEventListener("click", () => showTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
$("sample").addEventListener("click", () => {
  const chosen = selectedVoice();
  if (chosen) {
    if (script.value.trim() && !confirm("استبدال النص الحالي بنص المثال؟")) return;
    script.value = chosen.example;
    updateForm();
    script.focus();
  }
});
$("play").addEventListener("click", async () => {
  try {
    if (audio.paused) await audio.play();
    else audio.pause();
  } catch { announce("تعذّر تشغيل المعاينة.", true); }
});
for (const event of ["loadedmetadata", "timeupdate", "play", "pause", "ended", "seeked"]) {
  audio.addEventListener(event, updatePlayer);
}
audio.addEventListener("error", () => announce("تعذّر قراءة ملف المعاينة.", true));
seek.addEventListener("input", () => { if (audio.duration) audio.currentTime = audio.duration * Number(seek.value) / 1000; });
new ResizeObserver(drawWave).observe($("wavebox"));

$("save").addEventListener("click", async () => {
  if (!current) return;
  $("save").disabled = true;
  try {
    const result = await api("/api/export", {id: current.id, format: $("format").value});
    announce(`تم حفظ الملف\n${result.path}`);
  } catch (error) { announce(error.message, true); }
  finally { $("save").disabled = !current; }
});
$("choose-folder").addEventListener("click", async () => {
  $("choose-folder").disabled = true;
  try { setFolder((await api("/api/folder", {})).folder); }
  catch (error) { announce(error.message, true); }
  finally { $("choose-folder").disabled = false; }
});

async function start() {
  showTheme(localStorage.getItem("kosay-theme") === "light" ? "light" : "dark");
  try {
    const [health, voices, state] = await Promise.all([api("/v1/health"), api("/v1/voices"), api("/api/state")]);
    catalog = voices.voices;
    ready = health.status === "ready";
    $("engine-status").classList.add(ready ? "ready" : "failed");
    $("engine-status").lastChild.textContent = ready ? "محلي · دون إنترنت" : "المحرك بحاجة إلى تهيئة";
    if (!health.formats.includes("mp3")) $("format").querySelector('[value="mp3"]').disabled = true;
    refreshVoices(catalog[0]?.id);
    setFolder(state.folder);
    renderHistory(state.history);
  } catch (error) {
    $("engine-status").classList.add("failed");
    $("engine-status").lastChild.textContent = "تعذّر الاتصال بالمحرك";
    announce(error.message, true);
  }
  updateForm();
}

start();
