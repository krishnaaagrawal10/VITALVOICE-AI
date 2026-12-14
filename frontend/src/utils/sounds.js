// Ported from your sound-track animation: activation chime + "listening" cue.
export function playChime(ctx) {
  const t = ctx.currentTime, m = ctx.createGain(); m.gain.value = 0.25; m.connect(ctx.destination);
  [[660, 0], [990, 0.12]].forEach(([f, dt]) => {
    const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = f;
    g.gain.setValueAtTime(0.0001, t + dt); g.gain.linearRampToValueAtTime(0.8, t + dt + 0.02);
    g.gain.exponentialRampToValueAtTime(0.001, t + dt + 0.4);
    o.connect(g).connect(m); o.start(t + dt); o.stop(t + dt + 0.45);
  });
}
export const CUE_LEN = 2.2;
export function playWaitingCue(ctx) {
  const t = ctx.currentTime, m = ctx.createGain(); m.gain.value = 0.25; m.connect(ctx.destination);
  const hum = ctx.createOscillator(), hg = ctx.createGain(), lfo = ctx.createOscillator(), lg = ctx.createGain();
  hum.type = "triangle"; hum.frequency.value = 220; lfo.frequency.value = 5; lg.gain.value = 0.25;
  lfo.connect(lg).connect(hg.gain);
  hg.gain.setValueAtTime(0.0001, t); hg.gain.linearRampToValueAtTime(0.28, t + 0.35); hg.gain.linearRampToValueAtTime(0.0001, t + CUE_LEN);
  hum.connect(hg).connect(m);
  [hum, lfo].forEach((n) => { n.start(t); n.stop(t + CUE_LEN + 0.02); });
  for (let i = 0; i < 6; i++) {
    const s = t + 0.15 + i * 0.32, o = ctx.createOscillator(), g = ctx.createGain();
    o.frequency.value = 800 + Math.random() * 1400;
    g.gain.setValueAtTime(0.0001, s); g.gain.linearRampToValueAtTime(0.11, s + 0.01); g.gain.exponentialRampToValueAtTime(0.001, s + 0.09);
    o.connect(g).connect(m); o.start(s); o.stop(s + 0.1);
  }
}
