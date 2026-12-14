import { useEffect, useState } from "react";
import api from "../services/api";
import { Badge, MetricCard, TrendChart, AlertCard, Loading } from "../components/Ui";

export default function Dashboard({ go }) {
  const [d, setD] = useState(null), [t, setT] = useState(null), [err, setErr] = useState("");
  useEffect(() => { Promise.all([api.dashboard(), api.trends()]).then(([a, b]) => { setD(a); setT(b); }).catch((e) => setErr(e.message)); }, []);
  if (err) return <p className="err">Could not load dashboard: {err}</p>;
  if (!d) return <Loading />;
  const la = d.latest_analysis, ready = d.baseline_status === "established", F = t.features || {}, labels = (t.timestamps || []).map((x) => x.slice(5, 10));
  return (
    <>
      <header className="hero">
        <div>
          <p className="eyebrow">Hello, {d.user.name}</p>
          <h1>Your voice, <em>understood.</em></h1>
          <p className="sub">A 30-second check-in compared against your own baseline. A monitoring aid, not a diagnosis.</p>
          <button className="btn" onClick={() => go("recording")}>● Start voice check-in</button>
        </div>
        <div className="card status" onClick={() => la && go("analysis", la.analysis_id)}>
          <span className="lbl">Latest result{la ? ` · ${la.date}` : ""}</span>
          {la ? <><Badge level={la.level} /><small>Tap to view details →</small></> : <small>No analysis yet. Record your first check-in.</small>}
        </div>
      </header>
      <section className="grid3">
        <MetricCard label="Recordings" value={d.total_recordings} />
        <MetricCard label="Baseline" value={ready ? "Ready" : `${d.baseline_recordings_used}/${d.baseline_required_recordings}`} hint={ready ? "Compared against your usual voice" : "Quality recordings needed to set your baseline"} />
        <MetricCard label="Alerts" value={d.alerts.length} hint="Recent notices" />
      </section>
      {F.pitch_mean?.length > 0 && <><h2>Voice trends</h2>
        <section className="grid2">
          <TrendChart title="Pitch (Hz)" values={F.pitch_mean} labels={labels} />
          {F.jitter && <TrendChart title="Jitter (%)" values={F.jitter} labels={labels} />}
        </section></>}
      {d.alerts.length > 0 && <><h2>Recent alerts</h2>{d.alerts.slice(0, 4).map((a) => <AlertCard key={a.id} a={a} />)}</>}
      <p className="demo">{d.disclaimer}</p>
    </>
  );
}
