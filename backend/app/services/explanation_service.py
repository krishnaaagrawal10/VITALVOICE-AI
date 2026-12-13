from typing import Any, Dict, List


DISCLAIMER = (
    "VITALVOICE AI is a screening and longitudinal voice-monitoring aid, not a diagnostic system. "
    "Acoustic features vary with microphone, room noise, hydration, fatigue, and recording task."
)


class ExplanationService:
    """
    Produces structured, plain-language explanations strictly from backend-computed findings.
    Never invents clinical thresholds or diagnoses.
    """

    def generate(
        self,
        *,
        quality: Dict[str, Any],
        features: Dict[str, float],
        ml_results: Dict[str, Any],
        baseline_comparison: Dict[str, Any],
        triage: Dict[str, Any],
    ) -> Dict[str, Any]:
        level = triage.get("level", "green")
        deviating = baseline_comparison.get("details", [])
        baseline_available = bool(baseline_comparison.get("available", False))

        feature_changes: List[Dict[str, Any]] = []
        for item in deviating:
            fname = item["feature"]
            direction = item["direction"]
            feature_changes.append(
                {
                    "feature": fname,
                    "current": item["current"],
                    "baseline_median": item["baseline_median"],
                    "robust_z": item["robust_z"],
                    "plain_text": (
                        f"{fname.replace('_', ' ').title()} is {direction} than your personal baseline "
                        f"(current: {item['current']}, baseline median: {item['baseline_median']}, z={item['robust_z']})."
                    ),
                }
            )

        if level == "emergency":
            summary = (
                "Emergency warning symptoms were reported in your symptom check-in. "
                "Please seek immediate medical attention regardless of acoustic measurements."
            )
        elif not baseline_available:
            summary = (
                f"Recording passed audio quality checks (SNR {quality.get('snr_db', 'N/A')} dB). "
                f"Mean pitch was {features.get('pitch_mean', 'N/A')} Hz, jitter {features.get('jitter', 'N/A')}%, "
                f"and HNR {features.get('hnr', 'N/A')} dB. Complete 5 quality-passing recordings to unlock personal baseline comparison."
            )
        elif feature_changes:
            changed_names = ", ".join(c["feature"] for c in feature_changes)
            summary = (
                f"Compared against your personal baseline, notable changes were observed in: {changed_names}. "
                f"Triage status is {level.upper()}."
            )
        else:
            summary = (
                "Your acoustic measurements align closely with your personal voice baseline. "
                "No substantial deviations were flagged."
            )

        next_steps = [triage.get("recommendation", "Continue routine monitoring.")]
        if not baseline_available:
            next_steps.append("Record additional quality-passing samples under similar quiet conditions to establish your 5-recording baseline.")

        limitations = [
            "Screening and monitoring prototype only — not a substitute for clinical diagnosis.",
            "Population pattern scores (if shown) reflect patterns in UCI Parkinson's research datasets, not validated clinical probabilities.",
            "Measurements can be affected by microphone placement, background noise, or vocal fatigue.",
        ]

        return {
            "triage_level": level,
            "summary": summary,
            "feature_changes": feature_changes,
            "next_steps": next_steps,
            "limitations": limitations,
            "disclaimer": DISCLAIMER,
            "ml_note": ml_results.get("note"),
        }
