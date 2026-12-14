import { useRef, useState, useCallback, useEffect } from "react";
import { playChime, playWaitingCue, CUE_LEN } from "../utils/sounds";

// idle -> waiting (cue plays until you speak) -> recording (30s timer) -> done
export default function useRecorder(maxSec = 30) {
  const [state, setState] = useState("idle");
  const [secs, setSecs] = useState(0);
  const [blob, setBlob] = useState(null);
  const [error, setError] = useState("");
  const [analyser, setAnalyser] = useState(null);
  const r = useRef({});

  const cleanup = () => {
    clearInterval(r.current.cue); clearInterval(r.current.tick);
    r.current.stream?.getTracks().forEach((t) => t.stop());
    r.current.ctx?.close().catch(() => {});
    setAnalyser(null);
  };

  const stop = useCallback(() => {
    if (r.current.rec?.state === "recording") r.current.rec.stop();
    cleanup(); setState("done");
  }, []);

  const start = useCallback(async () => {
    setError(""); setBlob(null); setSecs(0);
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)(); await ctx.resume();
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const an = ctx.createAnalyser(); an.fftSize = 512; an.smoothingTimeConstant = 0.74;
      ctx.createMediaStreamSource(stream).connect(an);
      const rec = new MediaRecorder(stream), chunks = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => setBlob(new Blob(chunks, { type: rec.mimeType }));
      rec.start();
      r.current = { ctx, stream, rec };
      setAnalyser(an); setState("waiting"); playChime(ctx); playWaitingCue(ctx);
      r.current.cue = setInterval(() => playWaitingCue(ctx), CUE_LEN * 1000);
    } catch { setError("Microphone unavailable or permission blocked."); setState("idle"); }
  }, []);

  // Waveform calls this the moment it hears speech: stop the cue, start the 30s timer.
  const markSpeech = useCallback(() => {
    if (r.current.speaking) return;
    r.current.speaking = true; clearInterval(r.current.cue); setState("recording");
    const t0 = performance.now();
    r.current.tick = setInterval(() => {
      const s = (performance.now() - t0) / 1000; setSecs(s);
      if (s >= maxSec) stop();
    }, 200);
  }, [maxSec, stop]);

  const reset = useCallback(() => { r.current = {}; setBlob(null); setSecs(0); setState("idle"); }, []);
  useEffect(() => cleanup, []);
  return { state, secs, blob, error, analyser, start, stop, reset, markSpeech, maxSec };
}
