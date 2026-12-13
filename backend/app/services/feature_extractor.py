from typing import Dict, Tuple
import numpy as np
from scipy.fft import rfft, rfftfreq

from app.services.audio_processor import ProcessedAudio


FEATURE_UNITS: Dict[str, str] = {
    "pitch_mean": "Hz",
    "pitch_min": "Hz",
    "pitch_max": "Hz",
    "jitter": "%",
    "shimmer": "%",
    "hnr": "dB",
    "rms_energy": "amplitude",
    "zero_crossing_rate": "rate",
    "pause_ratio": "ratio",
    "speech_rate": "onsets/s",
    "mfcc_mean_1": "coeff",
    "mfcc_mean_2": "coeff",
    "mfcc_mean_3": "coeff",
}


class FeatureExtractor:
    """
    Member 4 integration boundary: acoustic feature extraction.
    Uses NumPy/SciPy DSP out of the box and delegates to praat-parselmouth if installed.
    """

    def extract(self, audio: ProcessedAudio, task_type: str = "sustained_vowel") -> Tuple[Dict[str, float], Dict[str, str]]:
        samples = audio.samples.astype(np.float64)
        sr = audio.sample_rate

        # Basic energy & ZCR
        rms_energy = float(np.sqrt(np.mean(samples ** 2) + 1e-12))
        zcr = float(np.mean(np.abs(np.diff(np.signbit(samples))).astype(np.float64)))

        # Frame-level pause ratio & speech onset rate
        frame_len = max(1, int(0.025 * sr))
        n_frames = max(1, len(samples) // frame_len)
        frames = samples[: n_frames * frame_len].reshape(n_frames, frame_len)
        frame_rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
        silence_thresh = max(float(np.percentile(frame_rms, 20)) * 1.8, 0.004)
        speech_mask = frame_rms > silence_thresh
        pause_ratio = float(1.0 - np.mean(speech_mask))

        # Approximate speech rate via voiced energy transitions for non-sustained tasks
        transitions = int(np.sum(np.diff(speech_mask.astype(int)) == 1))
        speech_rate = float(transitions / max(audio.duration, 1.0)) if task_type != "sustained_vowel" else 0.0

        # Pitch, Jitter, Shimmer, HNR (Praat Parselmouth if available, else autocorrelation DSP)
        praat_vals = self._try_parselmouth(samples, sr)
        if praat_vals is not None:
            pitch_mean, pitch_min, pitch_max, jitter, shimmer, hnr = praat_vals
        else:
            pitch_mean, pitch_min, pitch_max, jitter, shimmer, hnr = self._dsp_pitch_and_perturbation(samples, sr)

        # Compact spectral envelope summary (3 log-band coefficients analogous to low-order MFCCs)
        mfcc_1, mfcc_2, mfcc_3 = self._spectral_coeffs(samples, sr)

        features = {
            "pitch_mean": round(pitch_mean, 3),
            "pitch_min": round(pitch_min, 3),
            "pitch_max": round(pitch_max, 3),
            "jitter": round(jitter, 4),
            "shimmer": round(shimmer, 4),
            "hnr": round(hnr, 3),
            "rms_energy": round(rms_energy, 5),
            "zero_crossing_rate": round(zcr, 5),
            "pause_ratio": round(pause_ratio, 4),
            "speech_rate": round(speech_rate, 3),
            "mfcc_mean_1": round(mfcc_1, 4),
            "mfcc_mean_2": round(mfcc_2, 4),
            "mfcc_mean_3": round(mfcc_3, 4),
        }
        return features, FEATURE_UNITS

    def _try_parselmouth(self, samples: np.ndarray, sr: int):
        try:
            import parselmouth  # type: ignore

            snd = parselmouth.Sound(samples, sampling_frequency=sr)
            pitch = snd.to_pitch(pitch_floor=75.0, pitch_ceiling=500.0)
            f0_vals = pitch.selected_array["frequency"]
            f0_vals = f0_vals[f0_vals > 0]
            if len(f0_vals) < 3:
                return None
            point_proc = parselmouth.praat.call(snd, "To PointProcess (periodic, cc)", 75.0, 500.0)
            jitter = parselmouth.praat.call(point_proc, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3) * 100.0
            shimmer = parselmouth.praat.call(
                [snd, point_proc], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6
            ) * 100.0
            harmonicity = parselmouth.praat.call(snd, "To Harmonicity (cc)", 0.01, 75.0, 0.1, 1.0)
            hnr = parselmouth.praat.call(harmonicity, "Get mean", 0, 0)
            return (
                float(np.mean(f0_vals)),
                float(np.min(f0_vals)),
                float(np.max(f0_vals)),
                float(0.0 if np.isnan(jitter) else jitter),
                float(0.0 if np.isnan(shimmer) else shimmer),
                float(15.0 if np.isnan(hnr) else hnr),
            )
        except Exception:
            return None

    def _dsp_pitch_and_perturbation(self, samples: np.ndarray, sr: int):
        frame_len = int(0.04 * sr)
        hop = int(0.01 * sr)
        min_lag = max(1, int(sr / 400.0))
        max_lag = min(frame_len - 1, int(sr / 75.0))

        f0_list = []
        amp_list = []
        hnr_list = []

        for start in range(0, max(1, len(samples) - frame_len), hop):
            frame = samples[start : start + frame_len]
            energy = float(np.mean(frame ** 2))
            if energy < 1e-5:
                continue
            windowed = frame - np.mean(frame)
            acf = np.correlate(windowed, windowed, mode="full")[len(windowed) - 1 :]
            if acf[0] <= 1e-12:
                continue
            acf_norm = acf / acf[0]
            segment = acf_norm[min_lag:max_lag]
            if len(segment) == 0:
                continue
            peak_idx = int(np.argmax(segment))
            peak_val = float(segment[peak_idx])
            if peak_val > 0.3:
                lag = min_lag + peak_idx
                f0_list.append(sr / lag)
                amp_list.append(float(np.sqrt(energy)))
                ratio = min(0.999, max(0.001, peak_val))
                hnr_list.append(10.0 * np.log10(ratio / (1.0 - ratio)))

        if len(f0_list) < 2:
            return 140.0, 120.0, 165.0, 0.5, 3.0, 18.0

        f0_arr = np.asarray(f0_list, dtype=np.float64)
        periods = 1.0 / f0_arr
        jitter = float(np.mean(np.abs(np.diff(periods))) / np.mean(periods) * 100.0)

        amp_arr = np.asarray(amp_list, dtype=np.float64)
        shimmer = float(np.mean(np.abs(np.diff(amp_arr))) / (np.mean(amp_arr) + 1e-9) * 100.0)
        hnr = float(np.mean(hnr_list)) if hnr_list else 18.0

        return (
            float(np.mean(f0_arr)),
            float(np.percentile(f0_arr, 5)),
            float(np.percentile(f0_arr, 95)),
            min(10.0, max(0.05, jitter)),
            min(20.0, max(0.1, shimmer)),
            min(35.0, max(0.0, hnr)),
        )

    def _spectral_coeffs(self, samples: np.ndarray, sr: int) -> Tuple[float, float, float]:
        n = min(len(samples), sr * 5)
        seg = samples[:n] * np.hanning(n)
        spec = np.abs(rfft(seg)) + 1e-9
        freqs = rfftfreq(n, 1.0 / sr)
        low = float(np.mean(np.log10(spec[(freqs >= 80) & (freqs < 500)]))) if np.any((freqs >= 80) & (freqs < 500)) else 0.0
        mid = float(np.mean(np.log10(spec[(freqs >= 500) & (freqs < 2000)]))) if np.any((freqs >= 500) & (freqs < 2000)) else 0.0
        high = float(np.mean(np.log10(spec[(freqs >= 2000) & (freqs < 6000)]))) if np.any((freqs >= 2000) & (freqs < 6000)) else 0.0
        return low, mid, high
