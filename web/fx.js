// Voice effects for Kosay Voice Studio: rendered offline with the Web Audio API (works in the website and the app).
export const PRESETS = {
  natural:  { name: "طبيعي",   icon: "◎", pitch: 0,  speed: 1,    bass: 0, treble: 0, reverb: 0,    echo: 0,    robot: 0,   phone: 0, warmth: 0 },
  cartoon:  { name: "كرتوني",  icon: "✿", pitch: 5,  speed: 1.06, bass: -2, treble: 4, reverb: 0.05, echo: 0,   robot: 0,   phone: 0, warmth: 0 },
  narrator: { name: "راوي",    icon: "❝", pitch: -2, speed: 0.92, bass: 4, treble: 1, reverb: 0.14, echo: 0,    robot: 0,   phone: 0, warmth: 0.5 },
  robot:    { name: "روبوت",   icon: "⚙", pitch: -1, speed: 0.98, bass: 0, treble: 2, reverb: 0.08, echo: 0.1,  robot: 0.85, phone: 0, warmth: 0 },
  studio:   { name: "استوديو", icon: "🎙", pitch: 0,  speed: 1,    bass: 2, treble: 2, reverb: 0.07, echo: 0,    robot: 0,   phone: 0, warmth: 0.35 },
  radio:    { name: "راديو",   icon: "📻", pitch: 0,  speed: 1.02, bass: -4, treble: 0, reverb: 0,   echo: 0,    robot: 0,   phone: 1, warmth: 0 },
  hall:     { name: "قاعة",    icon: "⌂", pitch: 0,  speed: 0.97, bass: 1, treble: 0, reverb: 0.5,  echo: 0.25, robot: 0,   phone: 0, warmth: 0 },
};
export const FX_KEYS = ["bass", "treble", "reverb", "echo", "robot", "phone", "warmth"];
export const isNeutral = (fx) => FX_KEYS.every((k) => !fx[k]);

function impulse(ctx, seconds, decay) {
  const n = Math.round(ctx.sampleRate * seconds), b = ctx.createBuffer(2, n, ctx.sampleRate);
  for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let s = 1234 + c * 77; for (let i = 0; i < n; i++) { s = (s * 16807) % 2147483647; d[i] = (s / 2147483647 * 2 - 1) * Math.pow(1 - i / n, decay); } }
  return b;
}

/** Apply pitch-by-rate (web engine), EQ and effects. Returns { pcm, rate }. */
export async function render(pcm, rate, fx, playbackRate = 1) {
  const tail = (fx.reverb ? 1.6 : 0) + (fx.echo ? 1.2 : 0) + 0.05;
  const len = Math.ceil(pcm.length / playbackRate + tail * rate);
  const ctx = new OfflineAudioContext(1, len, rate);
  const buf = ctx.createBuffer(1, pcm.length, rate); buf.copyToChannel(pcm, 0);
  const src = ctx.createBufferSource(); src.buffer = buf; src.playbackRate.value = playbackRate;
  let node = src;
  const chain = (n) => { node.connect(n); node = n; return n; };
  const hp = chain(ctx.createBiquadFilter()); hp.type = "highpass"; hp.frequency.value = 60;
  const bass = chain(ctx.createBiquadFilter()); bass.type = "lowshelf"; bass.frequency.value = 200; bass.gain.value = fx.bass || 0;
  const treble = chain(ctx.createBiquadFilter()); treble.type = "highshelf"; treble.frequency.value = 3500; treble.gain.value = fx.treble || 0;
  if (fx.warmth) { const w = chain(ctx.createBiquadFilter()); w.type = "peaking"; w.frequency.value = 320; w.Q.value = 0.8; w.gain.value = 3 * fx.warmth; }
  if (fx.phone) {
    const a = chain(ctx.createBiquadFilter()); a.type = "highpass"; a.frequency.value = 350 + 150 * fx.phone;
    const b = chain(ctx.createBiquadFilter()); b.type = "lowpass"; b.frequency.value = 3400;
    const sh = chain(ctx.createWaveShaper()); const k = 2 + 6 * fx.phone, curve = new Float32Array(1024);
    for (let i = 0; i < 1024; i++) { const x = i / 512 - 1; curve[i] = Math.tanh(k * x) / Math.tanh(k); } sh.curve = curve;
  }
  if (fx.robot) {
    const dry = ctx.createGain(), wet = ctx.createGain(), ring = ctx.createGain(), mixr = ctx.createGain();
    dry.gain.value = 1 - fx.robot * 0.85; wet.gain.value = fx.robot * 1.3; ring.gain.value = 0;
    const osc = ctx.createOscillator(); osc.frequency.value = 52; osc.connect(ring.gain); osc.start();
    const comb = ctx.createDelay(0.05), fb = ctx.createGain(); comb.delayTime.value = 0.009; fb.gain.value = 0.45; comb.connect(fb); fb.connect(comb);
    node.connect(dry); node.connect(ring); ring.connect(comb); comb.connect(wet); dry.connect(mixr); wet.connect(mixr); node = mixr;
  }
  const comp = chain(ctx.createDynamicsCompressor()); comp.threshold.value = -20; comp.ratio.value = 3; comp.attack.value = 0.004; comp.release.value = 0.15;
  const out = ctx.createGain(); node.connect(out);
  if (fx.echo) {
    const d = ctx.createDelay(1), fb = ctx.createGain(), w = ctx.createGain();
    d.delayTime.value = 0.27; fb.gain.value = 0.32 + 0.2 * fx.echo; w.gain.value = 0.55 * fx.echo;
    node.connect(d); d.connect(fb); fb.connect(d); d.connect(w); w.connect(out);
  }
  if (fx.reverb) {
    const cv = ctx.createConvolver(), w = ctx.createGain(); cv.buffer = impulse(ctx, 0.6 + 2.2 * fx.reverb, 3); w.gain.value = 0.9 * fx.reverb;
    node.connect(cv); cv.connect(w); w.connect(out);
  }
  out.connect(ctx.destination); src.start();
  const res = (await ctx.startRendering()).getChannelData(0);
  let peak = 0; for (const v of res) peak = Math.max(peak, Math.abs(v));
  if (peak > 0) for (let i = 0; i < res.length; i++) res[i] *= 0.92 / peak;
  let end = res.length; while (end > rate * 0.2 && Math.abs(res[end - 1]) < 2e-4) end--;
  return { pcm: res.slice(0, Math.min(res.length, end + Math.round(rate * 0.05))), rate };
}
