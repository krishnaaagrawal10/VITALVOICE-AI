import { useState } from "react";
import api from "../services/api";
const ITEMS = [
  ["voice_monitoring", "I agree to record my voice for health monitoring (required)", true],
  ["data_storage", "I agree to secure storage of my recordings and measurements", false],
  ["research_screening", "I understand results are research-grade screening, not a diagnosis", false],
];
export default function Consent({ onDone }) {
  const [on, setOn] = useState({ voice_monitoring: false, data_storage: true, research_screening: true });
  const [err, setErr] = useState("");
  const submit = async () => {
    try { await api.grantConsent(Object.keys(on).filter((k) => on[k])); onDone(); } catch (x) { setErr(x.message); }
  };
  return (
    <div className="authwrap"><div className="card auth">
      <h1 className="h1s">Before we listen</h1>
      <p className="sub">Your voice data is private to you and can be deleted any time.</p>
      {ITEMS.map(([k, label]) => (
        <label key={k} className="check"><input type="checkbox" checked={on[k]} onChange={(e) => setOn({ ...on, [k]: e.target.checked })} />{label}</label>
      ))}
      {err && <p className="err">{err}</p>}
      <button className="btn" disabled={!on.voice_monitoring} onClick={submit}>Continue</button>
    </div></div>
  );
}
