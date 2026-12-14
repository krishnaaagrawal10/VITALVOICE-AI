export const LEVELS = { green: "On track", amber: "Notice changes", red: "See a doctor soon", emergency: "Emergency: seek care now" };
// Colour is never the only signal: every badge carries a text label (blueprint requirement).
export const Badge = ({ level }) => <span className={`badge ${level}`}><i />{LEVELS[level] || "No data"}</span>;

export const MetricCard = ({ label, value, unit, hint, flag }) => (
  <div className={`card metric ${flag ? "flag" : ""}`}>
    <span className="lbl">{label}</span>
    <b>{value}<small>{unit}</small></b>
    {hint && <p>{hint}</p>}
  </div>
);

export const AlertCard = ({ a }) => (
  <div className={`alert ${a.level}`}><Badge level={a.level} /><p><b>{a.title}</b> {a.message}</p><time>{(a.created_at || "").slice(0, 10)}</time></div>
);

// Dependency-free SVG line chart. Props: values[], labels[]
export function TrendChart({ values = [], labels = [], title, unit = "" }) {
  const W = 300, H = 90, p = 6, min = Math.min(...values), max = Math.max(...values), rng = max - min || 1;
  const pts = values.map((v, i) => [p + (i * (W - 2 * p)) / Math.max(1, values.length - 1), H - p - ((v - min) / rng) * (H - 2 * p)]);
  const d = pts.map((q, i) => (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1)).join(" ");
  const last = pts[pts.length - 1];
  return (
    <div className="card trend">
      <div className="row"><span className="lbl">{title}</span><b>{values.at(-1)}{unit}</b></div>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`${title} trend`}>
        <path d={`${d} L${W - p} ${H} L${p} ${H}Z`} className="area" /><path d={d} className="line" />
        {last && <circle cx={last[0]} cy={last[1]} r="4" />}
      </svg>
      <div className="row xs"><span>{labels[0]}</span><span>{labels.at(-1)}</span></div>
    </div>
  );
}
export const Loading = ({ text = "Loading…" }) => <div className="loading"><span className="dot" />{text}</div>;
