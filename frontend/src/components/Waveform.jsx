import { useEffect, useRef } from "react";
const TH = 0.11; // raise (0.05-0.25) if room noise triggers "speech" while silent

// Your sound-track animation as a reusable component.
// props: analyser (AnalyserNode|null), waiting (bool), onSpeech (fn)
export default function Waveform({ analyser, waiting, onSpeech }) {
  const ref = useRef(null), props = useRef({});
  props.current = { analyser, waiting, onSpeech };

  useEffect(() => {
    const cv = ref.current, c = cv.getContext("2d"), dpr = devicePixelRatio || 1;
    let W = 0, H = 0, raf, voice = 0, last = 0, data = null; const sw = [];
    const fit = () => { const b = cv.getBoundingClientRect(); W = b.width; H = b.height; cv.width = W * dpr; cv.height = H * dpr; };
    fit(); addEventListener("resize", fit);

    const frame = (ms) => {
      const t = ms / 1000, { analyser: an, waiting: wt, onSpeech: os } = props.current;
      let raw = 0;
      if (an) {
        if (!data || data.length !== an.frequencyBinCount) data = new Uint8Array(an.frequencyBinCount);
        an.getByteFrequencyData(data);
        let s = 0; for (let i = 2; i < 80; i++) s += data[i];
        const avg = s / (78 * 255); raw = avg <= TH ? 0 : Math.min(1, ((avg - TH) / (1 - TH)) * 2.5);
      } else data = null;
      if (wt && raw > 0.03) os && os();
      voice += (raw - voice) * (raw > voice ? 0.38 : 0.13); if (!raw && voice < 0.003) voice = 0;
      if (voice > 0.18 && t - last > 0.24) { sw.push({ born: t, s: voice }); last = t; }

      const k = Math.min(W, H) / 440, pulse = wt ? 0.5 + 0.5 * Math.sin(t * 3.5) : 0;
      c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
      c.setTransform(dpr * k, 0, 0, dpr * k, (W / 2) * dpr, (H / 2) * dpr); // origin = center
      const glow = c.createRadialGradient(0, 0, 10, 0, 0, 260);
      glow.addColorStop(0, `rgba(255,106,26,${0.14 + voice * 0.25 + pulse * 0.08})`); glow.addColorStop(1, "rgba(255,106,26,0)");
      c.fillStyle = glow; c.fillRect(-W / k, -H / k, (W * 2) / k, (H * 2) / k);

      for (let i = sw.length - 1; i >= 0; i--) { // shockwaves only while speaking
        const a = (t - sw[i].born) * 1.15; if (a >= 1) { sw.splice(i, 1); continue; }
        c.strokeStyle = `rgba(255,150,80,${(1 - a) * 0.55 * sw[i].s})`; c.lineWidth = 2.2 * (1 - a * 0.5);
        c.beginPath(); c.arc(0, 0, 78 + a * 115, 0, 6.2832); c.stroke();
      }
      const core = 54 + voice * 12 + pulse * 4;
      ring(c, core + 20, 16, 0.14, t * 0.35, "rgba(255,106,26,.6)", 2.5);
      ring(c, core + 38, 8, 0.24, -t * 0.22, "rgba(245,239,226,.25)", 1.6);

      if (voice > 0.004 && data) {
        const base = core + 28, bin = (i) => Math.max(0, (data[2 + (i % 78)] / 255 - TH) / (1 - TH));
        c.save(); c.beginPath();
        for (let i = 0; i <= 128; i++) {
          const a = (i / 128) * 6.2832, r = base + voice * (8 + bin(i) * 42);
          i ? c.lineTo(Math.cos(a) * r, Math.sin(a) * r) : c.moveTo(Math.cos(a) * r, Math.sin(a) * r);
        }
        c.closePath(); c.strokeStyle = `rgba(255,190,140,${Math.min(0.95, 0.35 + voice * 0.6)})`; c.lineWidth = 2.4;
        c.shadowColor = "rgba(255,106,26,.9)"; c.shadowBlur = 14 * voice; c.stroke(); c.restore();
        c.lineCap = "round"; c.lineWidth = 2.6;
        for (let i = 0; i < 64; i++) {
          const a = (i / 64) * 6.2832, len = voice * (4 + bin(i) * 46);
          if (len < 1) continue;
          const r0 = base + 6, g = c.createLinearGradient(Math.cos(a) * r0, Math.sin(a) * r0, Math.cos(a) * (r0 + len), Math.sin(a) * (r0 + len));
          g.addColorStop(0, "rgba(255,106,26,.5)"); g.addColorStop(1, "rgba(245,239,226,.95)"); c.strokeStyle = g;
          c.beginPath(); c.moveTo(Math.cos(a) * r0, Math.sin(a) * r0); c.lineTo(Math.cos(a) * (r0 + len), Math.sin(a) * (r0 + len)); c.stroke();
        }
      }
      const orb = c.createRadialGradient(0, 0, 4, 0, 0, core * 1.45);
      orb.addColorStop(0, "rgba(255,247,235,.98)"); orb.addColorStop(0.45, `rgba(255,106,26,${0.55 + voice * 0.35})`); orb.addColorStop(1, "rgba(255,106,26,0)");
      c.fillStyle = orb; c.beginPath(); c.arc(0, 0, core * 1.45, 0, 6.2832); c.fill();
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => { cancelAnimationFrame(raf); removeEventListener("resize", fit); };
  }, []);
  return <canvas ref={ref} className="wave" aria-label="Live voice visualizer" />;
}
function ring(c, r, n, gap, rot, stroke, w) {
  const step = 6.2832 / n; c.strokeStyle = stroke; c.lineWidth = w; c.lineCap = "round";
  for (let i = 0; i < n; i++) { c.beginPath(); c.arc(0, 0, r, rot + i * step + gap / 2, rot + (i + 1) * step - gap / 2); c.stroke(); }
}
