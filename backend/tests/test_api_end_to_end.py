import io
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import wave
import numpy as np

# Configure isolated test environment BEFORE importing app modules
TEST_DIR = Path(tempfile.mkdtemp(prefix="vitalvoice_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DIR / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(TEST_DIR / "audio")
os.environ["REPORTS_DIR"] = str(TEST_DIR / "reports")
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"

from fastapi.testclient import TestClient  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.database.connection import init_db  # noqa: E402
from app.main import app  # noqa: E402


def _make_wav_bytes(
    f0: float = 150.0,
    duration: float = 3.5,
    sr: int = 16000,
    amplitude: float = 0.45,
    noise: float = 0.004,
    clip: bool = False,
) -> bytes:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    rng = np.random.default_rng(42)
    sig = (
        amplitude * np.sin(2 * np.pi * f0 * t)
        + (amplitude * 0.4) * np.sin(2 * np.pi * 2 * f0 * t)
        + noise * rng.normal(size=len(t))
    )
    if not clip:
        sig[: int(0.25 * sr)] *= 0.01
        sig[-int(0.25 * sr) :] *= 0.01
    else:
        sig = np.where(sig >= 0, 1.0, -1.0)
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


class VitalVoiceAPITestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        get_settings.cache_clear()
        init_db()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    def _register_and_auth(self, email: str) -> dict:
        resp = self.client.post(
            "/api/v1/auth/register",
            json={
                "name": "Test User",
                "email": email,
                "password": "StrongPassword123!",
                "age": 25,
                "gender": "prefer_not_to_say",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        data = resp.json()
        self.assertTrue(data["success"])
        return {
            "headers": {"Authorization": f"Bearer {data['access_token']}"},
            "refresh_token": data["refresh_token"],
            "user_id": data["user"]["id"],
        }

    def test_health_and_auth_lifecycle(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        auth = self._register_and_auth("auth_lifecycle@example.com")
        headers = auth["headers"]

        me = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "auth_lifecycle@example.com")

        # Refresh rotates token and revokes old refresh token
        ref = self.client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
        self.assertEqual(ref.status_code, 200)
        new_tokens = ref.json()
        self.assertIn("access_token", new_tokens)

        replay = self.client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
        self.assertEqual(replay.status_code, 401)

        # Logout revokes new refresh token
        logout = self.client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
            json={"refresh_token": new_tokens["refresh_token"]},
        )
        self.assertEqual(logout.status_code, 200)

        after_logout = self.client.post("/api/v1/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]})
        self.assertEqual(after_logout.status_code, 401)

    def test_profile_consent_and_emergency_symptom_override(self):
        auth = self._register_and_auth("user_ops@example.com")
        headers = auth["headers"]

        prof = self.client.get("/api/v1/users/profile", headers=headers)
        self.assertEqual(prof.status_code, 200)
        self.assertFalse(prof.json()["has_required_consent"])

        up = self.client.put("/api/v1/users/profile", headers=headers, json={"name": "Ronak Jain", "age": 22})
        self.assertEqual(up.status_code, 200)
        self.assertEqual(up.json()["name"], "Ronak Jain")

        con = self.client.post(
            "/api/v1/users/consent",
            headers=headers,
            json={"consent_type": "voice_monitoring", "granted": True},
        )
        self.assertEqual(con.status_code, 201)

        cstatus = self.client.get("/api/v1/users/consent", headers=headers)
        self.assertTrue(cstatus.json()["has_required_consent"])

        # Submit emergency symptoms -> must trigger emergency override independent of ML
        sym = self.client.post(
            "/api/v1/users/symptoms",
            headers=headers,
            json={
                "noticed_voice_changes": True,
                "sudden_speech_difficulty": True,
                "facial_drooping": False,
                "severe_breathlessness_at_rest": False,
            },
        )
        self.assertEqual(sym.status_code, 201)
        self.assertTrue(sym.json()["emergency_flag"])

        # Upload a normal voice recording and analyze -> emergency override must still hold
        wav = _make_wav_bytes(f0=150.0, duration=3.5)
        up_rec = self.client.post(
            "/api/v1/recordings/upload",
            headers=headers,
            files={"audio": ("normal.wav", wav, "audio/wav")},
            data={"task_type": "sustained_vowel"},
        )
        self.assertEqual(up_rec.status_code, 201)
        rec_id = up_rec.json()["recording_id"]

        run = self.client.post(f"/api/v1/analysis/{rec_id}/run", headers=headers)
        self.assertEqual(run.status_code, 200)
        analysis_id = run.json()["analysis_id"]

        res = self.client.get(f"/api/v1/analysis/{analysis_id}", headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["triage"]["level"], "emergency")
        self.assertTrue(res.json()["triage"]["emergency_override"])

    def test_full_baseline_pipeline_quality_rejection_dashboard_and_pdf(self):
        auth = self._register_and_auth("baseline_flow@example.com")
        headers = auth["headers"]

        # 1. Quality rejection on clipped/short audio
        bad_wav = _make_wav_bytes(duration=0.5, clip=True)
        bad_up = self.client.post(
            "/api/v1/recordings/upload",
            headers=headers,
            files={"audio": ("bad.wav", bad_wav, "audio/wav")},
            data={"task_type": "sustained_vowel"},
        )
        self.assertEqual(bad_up.status_code, 201)
        bad_id = bad_up.json()["recording_id"]
        qcheck = self.client.post(f"/api/v1/recordings/{bad_id}/quality-check", headers=headers)
        self.assertEqual(qcheck.status_code, 200)
        self.assertFalse(qcheck.json()["passed"])

        # Delete bad recording
        del_resp = self.client.delete(f"/api/v1/recordings/{bad_id}", headers=headers)
        self.assertEqual(del_resp.status_code, 200)

        # 2. Upload & analyze 5 quality-passing recordings to establish personal baseline
        last_analysis_id = None
        for idx, pitch in enumerate([149.0, 150.5, 151.0, 149.8, 150.2], start=1):
            wav = _make_wav_bytes(f0=pitch, duration=3.5)
            up = self.client.post(
                "/api/v1/recordings/upload",
                headers=headers,
                files={"audio": (f"sample_{idx}.wav", wav, "audio/wav")},
                data={"task_type": "sustained_vowel"},
            )
            self.assertEqual(up.status_code, 201)
            rec_id = up.json()["recording_id"]
            run = self.client.post(f"/api/v1/analysis/{rec_id}/run", headers=headers)
            self.assertEqual(run.status_code, 200)
            last_analysis_id = run.json()["analysis_id"]

        # 3. Baseline should now be established automatically
        base = self.client.get("/api/v1/baseline", headers=headers)
        self.assertEqual(base.status_code, 200)
        self.assertEqual(base.json()["baseline_status"], "established")
        self.assertEqual(base.json()["recordings_used"], 5)
        self.assertIn("pitch_mean", base.json()["features"])

        # 4. Submit a shifted sample (e.g. pitch shifted to 210 Hz) -> should flag deviation!
        shifted_wav = _make_wav_bytes(f0=210.0, duration=3.5)
        shifted_up = self.client.post(
            "/api/v1/recordings/upload",
            headers=headers,
            files={"audio": ("shifted.wav", shifted_wav, "audio/wav")},
            data={"task_type": "sustained_vowel"},
        )
        shifted_rec_id = shifted_up.json()["recording_id"]
        shifted_run = self.client.post(f"/api/v1/analysis/{shifted_rec_id}/run", headers=headers)
        shifted_analysis_id = shifted_run.json()["analysis_id"]

        shifted_res = self.client.get(f"/api/v1/analysis/{shifted_analysis_id}", headers=headers)
        self.assertEqual(shifted_res.status_code, 200)
        body = shifted_res.json()
        self.assertTrue(body["baseline_comparison"]["available"])
        self.assertIn("pitch_mean", body["baseline_comparison"]["deviating_features"])
        self.assertIn(body["triage"]["level"], ("amber", "red"))

        # Check explanation, features, status, dashboard, and PDF report
        exp = self.client.get(f"/api/v1/analysis/{shifted_analysis_id}/explanation", headers=headers)
        self.assertEqual(exp.status_code, 200)
        self.assertTrue(len(exp.json()["feature_changes"]) >= 1)

        feats = self.client.get(f"/api/v1/analysis/{last_analysis_id}/features", headers=headers)
        self.assertEqual(feats.status_code, 200)
        self.assertIn("pitch_mean", feats.json()["features"])

        dash = self.client.get("/api/v1/dashboard/overview", headers=headers)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.json()["total_recordings"], 6)
        self.assertEqual(dash.json()["baseline_status"], "established")

        trends = self.client.get("/api/v1/dashboard/trends", headers=headers)
        self.assertEqual(trends.status_code, 200)
        self.assertEqual(len(trends.json()["features"]["pitch_mean"]), 6)

        reports = self.client.get("/api/v1/reports", headers=headers)
        self.assertEqual(reports.status_code, 200)
        self.assertTrue(len(reports.json()) >= 1)
        rep_id = reports.json()[0]["id"]

        pdf = self.client.get(f"/api/v1/reports/{rep_id}/pdf", headers=headers)
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers["content-type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-1.4"))

    def test_async_analysis_and_secondary_endpoints(self):
        auth = self._register_and_auth("async_flow@example.com")
        headers = auth["headers"]

        wav = _make_wav_bytes(f0=145.0, duration=3.0)
        up = self.client.post(
            "/api/v1/recordings/upload",
            headers=headers,
            files={"audio": ("async_sample.wav", wav, "audio/wav")},
            data={"task_type": "reading"},
        )
        self.assertEqual(up.status_code, 201)
        rec_id = up.json()["recording_id"]

        # List recordings & get recording detail
        recs = self.client.get("/api/v1/recordings", headers=headers)
        self.assertEqual(recs.status_code, 200)
        self.assertEqual(len(recs.json()), 1)

        rec_detail = self.client.get(f"/api/v1/recordings/{rec_id}", headers=headers)
        self.assertEqual(rec_detail.status_code, 200)

        # Async run & status check (TestClient executes BackgroundTasks before returning)
        run = self.client.post(f"/api/v1/analysis/{rec_id}/run?async_mode=true", headers=headers)
        self.assertEqual(run.status_code, 200)
        analysis_id = run.json()["analysis_id"]

        status_resp = self.client.get(f"/api/v1/analysis/{analysis_id}/status", headers=headers)
        self.assertEqual(status_resp.status_code, 200)
        self.assertEqual(status_resp.json()["status"], "completed")

        # Partial baseline creation & recalculate / progress / features
        create_b = self.client.post("/api/v1/baseline/create", headers=headers, json={"allow_partial": True})
        self.assertEqual(create_b.status_code, 201)
        self.assertEqual(create_b.json()["baseline_status"], "provisional")

        recalc = self.client.post("/api/v1/baseline/recalculate", headers=headers, json={"allow_partial": True})
        self.assertEqual(recalc.status_code, 200)

        prog = self.client.get("/api/v1/baseline/progress", headers=headers)
        self.assertEqual(prog.status_code, 200)
        self.assertGreater(prog.json()["progress_percent"], 0)

        b_feats = self.client.get("/api/v1/baseline/features", headers=headers)
        self.assertEqual(b_feats.status_code, 200)
        self.assertIn("pitch_mean", b_feats.json()["features"])

        # Dashboard secondary endpoints & report detail
        alerts = self.client.get("/api/v1/dashboard/alerts", headers=headers)
        self.assertEqual(alerts.status_code, 200)

        recent = self.client.get("/api/v1/dashboard/recent-activity", headers=headers)
        self.assertEqual(recent.status_code, 200)
        self.assertEqual(len(recent.json()["recordings"]), 1)
        self.assertEqual(len(recent.json()["analyses"]), 1)

        reports = self.client.get("/api/v1/reports", headers=headers)
        rep_id = reports.json()[0]["id"]
        rep_detail = self.client.get(f"/api/v1/reports/{rep_id}", headers=headers)
        self.assertEqual(rep_detail.status_code, 200)


if __name__ == "__main__":
    unittest.main()
