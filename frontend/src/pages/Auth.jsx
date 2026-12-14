import { useState } from "react";
import api from "../services/api";

export default function Auth({ onDone }) {
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ name: "", email: "", password: "", age: "" });
  const [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const go = async (e) => {
    e?.preventDefault(); setBusy(true); setErr("");
    try {
      if (mode === "login") await api.login(f.email, f.password);
      else await api.register({ name: f.name, email: f.email, password: f.password, age: f.age ? Number(f.age) : null, gender: "prefer_not_to_say" });
      onDone();
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };
  const demo = async () => { setBusy(true); setErr(""); try { await api.login("demo@vitalvoice.ai", "DemoUser123!"); onDone(); } catch (x) { setErr(x.message + " (run `python -m app.seed` first)"); } finally { setBusy(false); } };
  return (
    <div className="authwrap">
      <form className="card auth" onSubmit={go}>
        <div className="logo">VITAL<em>VOICE</em><small>AI</small></div>
        <h1 className="h1s">{mode === "login" ? "Welcome back" : "Create account"}</h1>
        {mode === "register" && <input placeholder="Full name" required value={f.name} onChange={set("name")} />}
        <input type="email" placeholder="Email" required value={f.email} onChange={set("email")} />
        <input type="password" placeholder="Password (min 8 characters)" required minLength={8} value={f.password} onChange={set("password")} />
        {mode === "register" && <input type="number" placeholder="Age (optional)" min="1" max="120" value={f.age} onChange={set("age")} />}
        {err && <p className="err">{err}</p>}
        <button className="btn" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Sign up"}</button>
        <button type="button" className="btn ghost" disabled={busy} onClick={demo}>Use demo account</button>
        <small className="swap" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "New here? Create an account" : "Already registered? Log in"}
        </small>
      </form>
    </div>
  );
}
