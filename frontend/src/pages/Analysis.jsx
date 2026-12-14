import { useEffect, useState } from "react";
import api from "../services/api";
import { Badge, MetricCard, Loading } from "../components/Ui";

const INFO = { pitch_mean: ["Pitch", "Hz", "How high or low your voice sounds"], jitter: ["Jitter", "%", "Steadiness of vocal vibration"],
  shimmer: ["Shimmer", "%", "Steadiness of loudness"], hnr: ["HNR", "dB", "Voice clarity vs. noise"],
  pause_ratio: ["Pauses", "", "Share of the recording that is silence"], rms_energy: ["Loudness", "", "Overall signal energy"] };

export default function Analysis({ id, go }) {
  const [a, setA] = useState(null), [err, setErr] = useState("");
  useEffect(() => { if (!id) return go("history"); api.analysis(id).then(setA).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <p className="err">{err}</p>;
  if (!a) return <Loading text="Loading analysis…" />;
  const bc = a.baseline_comparison || {}, dev = bc.deviating_features || [], z = bc.feature_z_scores || {}, t = a.triage || {}, ex = a.explanation, q = a.quality || {};
  const download = async () => { const r = (await api.reports()).find((x) => x.analysis_id === a.analysis_id); r ? api.openReportPdf(r.id) : setErr("Report not available yet."); };
  return (
    <>
      <h1 className="h1s">Your results</h1>
      <div className={`card triage ${t.level}`}>
        <Badge level={t.level} /><h2>{t.message}</h2><p>{t.recommendation}</p>
      </div>
      {q.passed === false && <div className="alert amber"><b>Please retake.</b><p>{(q.issues || []).join(" · ") || "Audio quality was too low."}</p></div>}
      <h2>What we measured</h2>
      <section className="grid2">
        {Object.keys(INFO).filter((k) => k in a.features).map((k) => (
          <MetricCard key={k} label={INFO[k][0]} value={Number(a.features[k]).toFixed(2)} unit={INFO[k][1]} flag={dev.includes(k)}
            hint={`${INFO[k][2]}${k in z ? ` · vs your usual: ${z[k] > 0 ? "+" : ""}${z[k]} (robust z)` : ""}${dev.includes(k) ? " · differs from usual" : ""}`} />
        ))}
      </section>
      {ex && <div className="card"><span className="lbl">In plain language</span><p>{ex.summary}</p>
        {ex.feature_changes?.map((c) => <p key={c.feature}>• {c.plain_text}</p>)}
        {ex.next_steps?.length > 0 && <p><b>Next steps:</b> {ex.next_steps.join(" ")}</p>}</div>}
      <div className="card muted"><span className="lbl">Quality</span>
        <p>{q.passed ? "Passed" : "Not passed"} · SNR {q.snr_db} dB · {q.duration}s</p></div>
      <div className="card muted"><span className="lbl">Research model output</span>
        <p>Pattern score {a.ml_results?.parkinsons_pattern_score ?? "n/a"}{a.ml_results?.is_placeholder ? " (placeholder until trained model is added)" : ""}. {a.ml_results?.note}</p></div>
      {ex?.limitations?.length > 0 && <details className="card muted"><summary>Limitations</summary>{ex.limitations.map((l) => <p key={l}>• {l}</p>)}</details>}
      <p className="demo">{a.disclaimer}</p>
      <div className="actions"><button className="btn ghost" onClick={download}>⬇ PDF report</button><button className="btn ghost" onClick={() => go("history")}>History</button><button className="btn" onClick={() => go("recording")}>Record again</button></div>
    </>
  );
}
