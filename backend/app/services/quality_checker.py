from dataclasses import dataclass
from typing import List
import numpy as np

from app.services.audio_processor import ProcessedAudio


@dataclass
class QualityResult:
    passed: bool
    duration: float
    snr_db: float
    clipping_ratio: float
    speech_ratio: float
    issues: List[str]

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "duration": self.duration,
            "snr_db": self.snr_db,
            "clipping_ratio": self.clipping_ratio,
            "speech_ratio": self.speech_ratio,
            "issues": self.issues,
        }


class QualityChecker:
    """Member 4 integration boundary: validates duration, clipping, SNR, and VAD speech ratio."""

    MIN_DURATION_SEC = 2.0
    MAX_DURATION_SEC = 120.0
    MAX_CLIPPING_RATIO = 0.05
    MIN_SNR_DB = 8.0
    MIN_SPEECH_RATIO = 0.15

    def evaluate(self, audio: ProcessedAudio) -> QualityResult:
        samples = audio.samples
        issues: List[str] = []

        if audio.duration < self.MIN_DURATION_SEC:
            issues.append(
                f"Recording too short ({audio.duration:.1f}s). Minimum {self.MIN_DURATION_SEC:.0f}s required."
            )
        if audio.duration > self.MAX_DURATION_SEC:
            issues.append(
                f"Recording too long ({audio.duration:.1f}s). Maximum {self.MAX_DURATION_SEC:.0f}s allowed."
            )

        abs_samples = np.abs(samples)
        clipping_ratio = float(np.mean(abs_samples >= 0.99)) if len(samples) else 1.0
        if clipping_ratio > self.MAX_CLIPPING_RATIO:
            issues.append(f"Audio clipping detected ({clipping_ratio * 100:.1f}% clipped samples).")

        # Frame-based energy for SNR & VAD (Member 4 can plug Silero VAD here)
        frame_len = max(1, int(0.025 * audio.sample_rate))
        n_frames = max(1, len(samples) // frame_len)
        trimmed = samples[: n_frames * frame_len].reshape(n_frames, frame_len)
        frame_rms = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-12)

        noise_floor = float(np.percentile(frame_rms, 5))
        signal_level = float(np.percentile(frame_rms, 85))

        if signal_level < 1e-4:
            snr_db = 0.0
            issues.append("Recording appears silent or microphone gain is too low.")
        elif noise_floor < 0.35 * signal_level:
            snr_db = float(20.0 * np.log10((signal_level + 1e-9) / (noise_floor + 1e-9)))
        else:
            # Continuous sustained phonation with < 5% pause frames: estimate periodic-to-noise ratio
            snr_db = self._estimate_harmonic_snr(samples, audio.sample_rate)

        snr_db = max(0.0, min(60.0, snr_db))
        if signal_level >= 1e-4 and snr_db < self.MIN_SNR_DB:
            issues.append(f"Background noise too high (estimated SNR {snr_db:.1f} dB < {self.MIN_SNR_DB:.0f} dB).")

        # Active speech threshold handles both conversational speech (with pauses) and sustained vowels
        if noise_floor < 0.35 * signal_level:
            vad_threshold = max(noise_floor * 2.0, 0.005)
        else:
            vad_threshold = max(0.005, signal_level * 0.25)

        speech_ratio = float(np.mean(frame_rms > vad_threshold)) if signal_level >= 1e-4 else 0.0
        if speech_ratio < self.MIN_SPEECH_RATIO:
            issues.append("Insufficient voiced speech detected. Please speak clearly into the microphone.")

        return QualityResult(
            passed=len(issues) == 0,
            duration=round(audio.duration, 2),
            snr_db=round(snr_db, 2),
            clipping_ratio=round(clipping_ratio, 4),
            speech_ratio=round(speech_ratio, 3),
            issues=issues,
        )

    def _estimate_harmonic_snr(self, samples: np.ndarray, sr: int) -> float:
        mid = len(samples) // 2
        win = min(len(samples), int(0.04 * sr))
        if win < 32:
            return 0.0
        seg = samples[max(0, mid - win // 2) : max(0, mid - win // 2) + win]
        seg = seg - np.mean(seg)
        acf = np.correlate(seg, seg, mode="full")[len(seg) - 1 :]
        if acf[0] <= 1e-12:
            return 0.0
        acf_norm = acf / acf[0]
        min_lag = max(1, int(sr / 400.0))
        max_lag = min(len(acf_norm) - 1, int(sr / 75.0))
        if max_lag <= min_lag:
            return 0.0
        peak = float(np.max(acf_norm[min_lag:max_lag]))
        peak = min(0.999, max(0.001, peak))
        return float(10.0 * np.log10(peak / (1.0 - peak)))
