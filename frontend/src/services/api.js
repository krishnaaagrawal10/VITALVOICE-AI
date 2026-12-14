// The ONLY file that talks to the backend. Contract = docs/api_documentation.md + backend/app/schemas/*.
// `real` and `mock` expose identical methods and response shapes.
import { toWav } from "../utils/wav";
const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";
const MOCK = import.meta.env.VITE_USE_MOCK === "true";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const store = {
  get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch {} },
  del: (k) => { try { localStorage.removeItem(k); } catch {} },
};
const saveTokens = (r) => { store.set("vv_access", r.access_token); store.set("vv_refresh", r.refresh_token); };
const clearTokens = () => { store.del("vv_access"); store.del("vv_refresh"); };
const errText = (j, fb) => (typeof j?.detail === "string" ? j.detail : Array.isArray(j?.detail) ? j.detail.map((x) => x.msg).join(", ") : fb);

async function refresh() {
  const rt = store.get("vv_refresh"); if (!rt) return false;
  try {
    const res = await fetch(BASE + "/auth/refresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: rt }) });
    if (!res.ok) return false; saveTokens(await res.json()); return true;
  } catch { return false; }
}
async function raw(path, opts = {}, retry = true) {
  const isForm = opts.body instanceof FormData, token = store.get("vv_access");
  let res;
  try {
    res = await fetch(BASE + path, { ...opts, headers: { ...(isForm ? {} : { "Content-Type": "application/json" }), ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  } catch { throw new Error("Cannot reach the server. Is the backend running on " + BASE + " ?"); }
  if (res.status === 401 && retry && store.get("vv_refresh")) {
    if (await refresh()) return raw(path, opts, false);
    clearTokens(); window.dispatchEvent(new Event("vv:logout"));
  }
  if (!res.ok) throw new Error(errText(await res.json().catch(() => ({})), res.statusText));
  return res;
}
const http = (p, o) => raw(p, o).then((r) => r.json());
const post = (p, body) => http(p, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

const real = {
  // auth
  async login(email, password) { const r = await post("/auth/login", { email, password }); saveTokens(r); return r; },
  async register(body) { const r = await post("/auth/register", body); saveTokens(r); return r; },
  async logout() { try { await post("/auth/logout", { refresh_token: store.get("vv_refresh") }); } catch {} clearTokens(); },
  isLoggedIn: () => !!store.get("vv_access"),
  // consent + symptoms
  consentStatus: () => http("/users/consent"),
  async grantConsent(types) { for (const t of types) await post("/users/consent", { consent_type: t, granted: true }); },
  symptoms: (answers) => post("/users/symptoms", answers),
  // dashboard
  dashboard: () => http("/dashboard/overview"),
  trends: () => http("/dashboard/trends"),
  activity: () => http("/dashboard/recent-activity"),
  alerts: () => http("/dashboard/alerts"),
  // recording + analysis
  async uploadRecording(blob, taskType, duration) {
    const fd = new FormData();
    fd.append("audio", await toWav(blob), "recording.wav"); fd.append("task_type", taskType);
    if (duration) fd.append("duration", String(duration));
    return http("/recordings/upload", { method: "POST", body: fd });
  },
  runAnalysis: (id) => post(`/analysis/${id}/run`), // synchronous; add ?async_mode=true + poll status for background
  analysisStatus: (id) => http(`/analysis/${id}/status`),
  analysis: (id) => http(`/analysis/${id}`),
  baseline: () => http("/baseline"),
  // reports
  reports: () => http("/reports"),
  async openReportPdf(id) {
    const blob = await (await raw(`/reports/${id}/pdf`)).blob();
    window.open(URL.createObjectURL(blob), "_blank");
  },
};

// ---------------- DEMO DATA (synthetic; same shapes as the real API) ----------------
const ts = ["2026-12-03 09:10", "2026-12-05 09:02", "2026-12-07 08:55", "2026-12-09 09:20", "2026-12-11 09:05", "2026-12-12 09:00", "2026-12-13 09:12", "2026-12-14 09:08"];
const feats = { pitch_mean: [150, 149, 152, 148, 151, 150, 147, 150], jitter: [0.52, 0.54, 0.51, 0.53, 0.52, 0.55, 0.7, 0.9],
  shimmer: [3.3, 3.4, 3.2, 3.4, 3.3, 3.5, 3.6, 3.4], hnr: [22, 21.8, 22.2, 21.9, 22, 21.5, 19.4, 17.9] };
const mockResult = {
  analysis_id: "demo_analysis", recording_id: "demo_rec", status: "completed", model_version: "demo",
  quality: { passed: true, duration: 30, snr_db: 24.5, clipping_ratio: 0, speech_ratio: 0.7, issues: [] },
  features: { pitch_mean: 150.2, jitter: 0.9, shimmer: 3.4, hnr: 17.9, pause_ratio: 0.2, rms_energy: 0.08 },
  ml_results: { parkinsons_pattern_score: 0.24, severity_estimate: null, is_placeholder: true, note: "Placeholder research output (demo)." },
  baseline_comparison: { available: true, deviating_features: ["jitter", "hnr"], max_abs_z: 3.1, feature_z_scores: { pitch_mean: 0.4, jitter: 3.1, shimmer: 0.9, hnr: -2.8 },
    details: [] },
  triage: { level: "amber", message: "Some measurements differ from your usual baseline pattern.", recommendation: "Repeat the recording under similar quiet conditions over the next few days to monitor whether this change persists." },
  explanation: { summary: "Compared against your personal baseline, notable changes were observed in: jitter, hnr. Triage status is AMBER.",
    feature_changes: [{ feature: "jitter", plain_text: "Jitter is higher than your personal baseline (current: 0.9, baseline median: 0.52, z=3.1)." }, { feature: "hnr", plain_text: "Hnr is lower than your personal baseline (current: 17.9, baseline median: 22, z=-2.8)." }],
    next_steps: ["Repeat the recording under similar quiet conditions over the next few days."], limitations: ["Screening prototype only — not a diagnosis.", "Measurements vary with microphone and background noise."], disclaimer: "VITALVOICE AI is a screening aid, not a diagnostic system." },
  disclaimer: "VITALVOICE AI is a screening aid, not a diagnostic system.",
};
const mock = {
  async login() { await sleep(300); saveTokens({ access_token: "demo", refresh_token: "demo" }); return {}; },
  async register() { return mock.login(); },
  async logout() { clearTokens(); },
  isLoggedIn: () => !!store.get("vv_access"),
  consentStatus: async () => ({ has_required_consent: store.get("vv_consent") === "1" }),
  grantConsent: async () => store.set("vv_consent", "1"),
  symptoms: async (a) => { const e = !!(a.sudden_speech_difficulty || a.facial_drooping || a.severe_breathlessness_at_rest);
    return { emergency_flag: e, guidance: e ? "EMERGENCY NOTICE: Seek immediate emergency medical care regardless of any voice screening score." : "Symptom check-in recorded. Continue routine monitoring." }; },
  dashboard: async () => { await sleep(250); return { user: { name: "Demo User" }, total_recordings: 8, baseline_status: "established", baseline_recordings_used: 5, baseline_required_recordings: 5,
    latest_analysis: { analysis_id: "demo_analysis", level: "amber", date: "2026-12-14" }, voice_trend: feats,
    alerts: [{ id: "a1", level: "amber", title: "Voice Monitoring Amber Notice", message: "Jitter and HNR differ from your baseline.", created_at: "2026-12-14T09:08:00" }], disclaimer: "" }; },
  trends: async () => ({ timestamps: ts, features: feats }),
  alerts: async () => (await mock.dashboard()).alerts,
  activity: async () => ({ recordings: [], analyses: ts.map((t, i) => ({ id: "demo_analysis", triage_level: i < 6 ? "green" : "amber", status: "completed", created_at: t.replace(" ", "T") })).reverse() }),
  uploadRecording: async () => { await sleep(700); return { success: true, recording_id: "demo_rec" }; },
  runAnalysis: async () => { await sleep(1500); return { analysis_id: "demo_analysis", status: "completed" }; },
  analysisStatus: async () => ({ status: "completed" }),
  analysis: async () => { await sleep(200); return mockResult; },
  baseline: async () => ({ baseline_status: "established" }),
  reports: async () => [], openReportPdf: async () => alert("PDF reports need the real backend."),
};

export const IS_MOCK = MOCK;
export default MOCK ? mock : real;
