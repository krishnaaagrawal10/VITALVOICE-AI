import { useEffect, useState } from "react";
import api from "../services/api";
import { Badge, TrendChart, Loading } from "../components/Ui";

export default function History({ go }) {
  const [act, setAct] = useState(null), [t, setT] = useState(null), [err, setErr] = useState("");
  useEffect(() => { Promise.all([api.activity(), api.trends()]).then(([a, b]) => { setAct(a); setT(b); }).catch((e) => setErr(e.message)); }, []);
  if (err) return <p className="err">{err}</p>;
  if (!act) return <Loading />;
  const labels = (t.timestamps || []).map((x) => x.slice(5, 10)), F = t.features || {};
  return (
    <>
      <h1 className="h1s">Voice history</h1>
      <section className="grid2">
        {["pitch_mean", "jitter", "shimmer", "hnr"].filter((k) => F[k]?.length).map((k) => <TrendChart key={k} title={k.replace("_", " ").toUpperCase()} values={F[k]} labels={labels} />)}
      </section>
      <h2>Analyses</h2>
      {act.analyses.length === 0 && <p className="sub">No analyses yet.</p>}
      {act.analyses.map((r) => (
        <button key={r.id + r.created_at} className="card rowcard" onClick={() => go("analysis", r.id)}>
          <span>{r.created_at.slice(0, 16).replace("T", " ")}</span><Badge level={r.status === "completed" ? r.triage_level : null} />
        </button>
      ))}
    </>
  );
}
