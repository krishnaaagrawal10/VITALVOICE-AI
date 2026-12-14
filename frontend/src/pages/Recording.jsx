import { useEffect, useState } from "react";
import api from "../services/api";
import useRecorder from "../hooks/useRecorder";
import Waveform from "../components/Waveform";

// task_type values must be in backend ALLOWED_TASKS (sustained_vowel | reading | counting | conversational)
const TASKS = {
  reading: { label: "Read a passage", hint: "Click Start, then read the text below out loud at a comfortable pace. If you finish early, start again from the top until the timer ends.",
    text: "Every morning, the small town wakes slowly. The baker opens his shop, and the smell of warm bread drifts down the quiet street. Children walk to school with bright bags on their backs, while the old men gather near the fountain to talk about the weather. By noon the sun is high, and the market is full of color and laughter. People carry baskets of fresh fruit, and a gentle breeze moves the leaves overhead. It is an ordinary day, and that is exactly what makes it pleasant." },
  sustained_vowel: { label: "Hold “aaah”", hint: "Take a deep breath, then say “aaaah” steadily for as long as you comfortably can. Repeat after a short pause until the timer ends.", text: null },
};
const Q = [["sudden_speech_difficulty", "Sudden slurred speech or trouble speaking"], ["facial_drooping", "Facial drooping"], ["severe_breathlessness_at_rest", "Severe breathlessness at rest"],
  ["noticed_voice_changes", "I noticed changes in my voice"], ["unusual_breathing_difficulty", "Unusual breathing difficulty"]];

export default function Recording({ go }) {
  const rec = useRecorder(30);
  const [task, setTask] = useState("reading");
  const [step, setStep] = useState(""), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const [sym, setSym] = useState({}), [guide, setGuide] = useState(null), [url, setUrl] = useState(null);
  useEffect(() => { if (rec.blob) { const u = URL.createObjectURL(rec.blob); setUrl(u); return () => URL.revokeObjectURL(u); } setUrl(null); }, [rec.blob]);

  const saveSymptoms = async () => { try { setGuide(await api.symptoms(sym)); } catch (e) { setErr(e.message); } };
  const submit = async () => {
    setBusy(true); setErr("");
    try {
      setStep("Uploading…"); const up = await api.uploadRecording(rec.blob, task, Math.round(rec.secs));
      setStep("Analyzing your voice…"); let run = await api.runAnalysis(up.recording_id);
      while (run.status === "processing") { await new Promise((r) => setTimeout(r, 1500)); run = { ...run, ...(await api.analysisStatus(run.analysis_id)) }; }
      if (run.status === "failed") throw new Error("Analysis failed");
      go("analysis", run.analysis_id);
    } catch (e) { setErr(e.message); setBusy(false); }
  };

  const live = rec.state === "waiting" || rec.state === "recording";
  return (
    <>
      <h1 className="h1s">Voice check-in</h1>
      {guide?.emergency_flag ? (
        <div className="alert emergency"><b>Seek emergency care now.</b><p>{guide.guidance}</p></div>
      ) : (
        <details className="card safety"><summary>Quick symptom check {guide ? "✓ saved" : ""}</summary>
          {Q.map(([k, label]) => <label key={k} className="check"><input type="checkbox" checked={!!sym[k]} onChange={(e) => setSym({ ...sym, [k]: e.target.checked })} />{label}</label>)}
          <button className="btn ghost" onClick={saveSymptoms}>Save check-in</button>
          {guide && <small>{guide.guidance}</small>}
        </details>
      )}
      <div className="stage">
        <Waveform analyser={rec.analyser} waiting={rec.state === "waiting"} onSpeech={rec.markSpeech} />
        <div className="readout">
          <b>{{ idle: "Ready", waiting: "Waiting for your voice…", recording: "Capturing voice…", done: "Recording complete" }[rec.state]}</b>
          <span>{rec.state === "waiting" ? "Cue plays until you start speaking" : `${Math.floor(rec.secs)}s / ${rec.maxSec}s`}</span>
          <div className="bar"><i style={{ width: `${(rec.secs / rec.maxSec) * 100}%` }} /></div>
        </div>
      </div>
      <div className="tabs">
        {Object.entries(TASKS).map(([k, v]) => <button key={k} className={task === k ? "on" : ""} disabled={live || busy} onClick={() => setTask(k)}>{v.label}</button>)}
      </div>
      <p className="prompt">{TASKS[task].hint}</p>
      {TASKS[task].text && <blockquote className="passage">{TASKS[task].text}</blockquote>}
      {(rec.error || err) && <p className="err">{rec.error || err}</p>}
      <div className="actions">
        {rec.state === "idle" && <button className="btn" onClick={rec.start}>🎙 Start recording</button>}
        {live && <button className="btn ghost" onClick={rec.stop}>⏹ Stop</button>}
        {rec.state === "done" && <>
          {url && <audio controls src={url} />}
          <button className="btn ghost" disabled={busy} onClick={rec.reset}>↺ Retake</button>
          <button className="btn" disabled={busy || !rec.blob} onClick={submit}>{busy ? step : "Analyze →"}</button>
        </>}
      </div>
    </>
  );
}
