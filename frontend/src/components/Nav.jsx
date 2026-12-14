const ITEMS = [["dashboard", "Home", "◉"], ["recording", "Record", "●"], ["history", "History", "≋"]];
export default function Nav({ page, go, onLogout }) {
  return (
    <nav className="nav">
      <div className="logo">VITAL<em>VOICE</em><small>AI</small></div>
      {ITEMS.map(([id, label, icon]) => (
        <button key={id} className={page === id ? "on" : ""} onClick={() => go(id)}><span>{icon}</span>{label}</button>
      ))}
      <button className="out" onClick={onLogout}><span>⎋</span>Log out</button>
    </nav>
  );
}
