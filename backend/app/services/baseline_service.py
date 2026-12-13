from typing import Dict, List
import numpy as np


DEFAULT_SCALE_FLOORS: Dict[str, float] = {
    "pitch_mean": 2.0,
    "pitch_min": 2.0,
    "pitch_max": 3.0,
    "jitter": 0.05,
    "shimmer": 0.25,
    "hnr": 0.5,
    "rms_energy": 0.005,
    "zero_crossing_rate": 0.005,
    "pause_ratio": 0.03,
    "speech_rate": 0.2,
    "mfcc_mean_1": 0.1,
    "mfcc_mean_2": 0.1,
    "mfcc_mean_3": 0.1,
}

BASELINE_TRACKED_FEATURES = [
    "pitch_mean",
    "jitter",
    "shimmer",
    "hnr",
    "rms_energy",
    "pause_ratio",
]


class BaselineService:
    """
    Personal baseline computation & robust Z-score deviation engine.
    Implements: robust_z = 0.6745 * (current_value - baseline_median) / max(baseline_MAD, scale_floor).
    """

    DEVIATION_THRESHOLD = 2.0

    def compute_baseline_stats(self, feature_maps: List[Dict[str, float]]) -> Dict[str, dict]:
        stats: Dict[str, dict] = {}
        if not feature_maps:
            return stats

        all_keys = set().union(*(m.keys() for m in feature_maps))
        for key in sorted(all_keys):
            vals = [float(m[key]) for m in feature_maps if key in m and m[key] is not None]
            if not vals:
                continue
            arr = np.asarray(vals, dtype=np.float64)
            med = float(np.median(arr))
            mad = float(np.median(np.abs(arr - med)))
            floor = DEFAULT_SCALE_FLOORS.get(key, 0.01)
            stats[key] = {
                "median": round(med, 5),
                "mad": round(mad, 5),
                "scale_floor": floor,
                "recordings_used": len(vals),
            }
        return stats

    def compare(self, current_features: Dict[str, float], baseline_rows: list) -> dict:
        if not baseline_rows:
            return {
                "available": False,
                "deviating_features": [],
                "feature_z_scores": {},
                "max_abs_z": 0.0,
                "details": [],
            }

        z_scores: Dict[str, float] = {}
        deviating: List[str] = []
        details: List[dict] = []

        for row in baseline_rows:
            fname = row.feature_name
            if fname not in current_features:
                continue
            current_val = float(current_features[fname])
            denom = max(float(row.mad), float(row.scale_floor or DEFAULT_SCALE_FLOORS.get(fname, 0.01)))
            robust_z = 0.6745 * (current_val - float(row.median)) / denom
            z_rounded = round(float(robust_z), 3)
            z_scores[fname] = z_rounded

            if fname in BASELINE_TRACKED_FEATURES and abs(robust_z) >= self.DEVIATION_THRESHOLD:
                deviating.append(fname)
                details.append(
                    {
                        "feature": fname,
                        "current": round(current_val, 4),
                        "baseline_median": round(float(row.median), 4),
                        "baseline_mad": round(float(row.mad), 4),
                        "robust_z": z_rounded,
                        "direction": "higher" if robust_z > 0 else "lower",
                    }
                )

        max_abs_z = max((abs(v) for k, v in z_scores.items() if k in BASELINE_TRACKED_FEATURES), default=0.0)
        return {
            "available": True,
            "deviating_features": deviating,
            "feature_z_scores": z_scores,
            "max_abs_z": round(float(max_abs_z), 3),
            "details": details,
        }
