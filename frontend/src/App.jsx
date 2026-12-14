import { useEffect, useState } from "react";
import api, { IS_MOCK } from "./services/api";
import Nav from "./components/Nav";
import Auth from "./pages/Auth";
import Consent from "./pages/Consent";
import Dashboard from "./pages/Dashboard";
import Recording from "./pages/Recording";
import Analysis from "./pages/Analysis";
import History from "./pages/History";

// Simple state routing. TODO: react-router + Report/Baseline pages.
export default function App() {
  const [stage, setStage] = useState(api.isLoggedIn() ? "checking" : "auth"); // auth | checking | consent | app
  const [view, setView] = useState({ page: "dashboard" });
  const go = (page, id) => { setView({ page, id }); scrollTo(0, 0); };

  const afterLogin = () => { setStage("checking"); api.consentStatus().then((c) => setStage(c.has_required_consent ? "app" : "consent")).catch(() => setStage("auth")); };
  const logout = async () => { await api.logout(); setStage("auth"); setView({ page: "dashboard" }); };
  useEffect(() => { if (stage === "checking") afterLogin(); const h = () => setStage("auth"); addEventListener("vv:logout", h); return () => removeEventListener("vv:logout", h); }, []);

  if (stage === "checking") return <div className="authwrap"><div className="loading"><span className="dot" />Loading…</div></div>;
  if (stage === "auth") return <Auth onDone={afterLogin} />;
  if (stage === "consent") return <Consent onDone={() => setStage("app")} />;
  const P = { dashboard: Dashboard, recording: Recording, analysis: Analysis, history: History }[view.page];
  return (
    <div className="app">
      <Nav page={view.page} go={go} onLogout={logout} />
      <main>
        {IS_MOCK && <div className="mock">Demo mode · synthetic data</div>}
        <P go={go} id={view.id} />
        <footer>VITALVOICE AI is a screening and monitoring aid, not a medical diagnosis.</footer>
      </main>
    </div>
  );
}
