from typing import Any, Dict, Optional


class TriageService:
    """
    Deterministic screening triage rules with independent emergency symptom overrides.
    Never diagnoses a disease; emergency symptoms always supersede voice/ML outputs.
    """

    EMERGENCY_KEYS = (
        "sudden_speech_difficulty",
        "facial_drooping",
        "severe_breathlessness_at_rest",
    )

    def evaluate(
        self,
        *,
        baseline_comparison: Dict[str, Any],
        ml_results: Dict[str, Any],
        latest_symptoms: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        # 1. Independent emergency symptom override
        if latest_symptoms:
            triggered = [k for k in self.EMERGENCY_KEYS if latest_symptoms.get(k) is True]
            if triggered:
                return {
                    "level": "emergency",
                    "emergency_override": True,
                    "triggered_symptoms": triggered,
                    "message": "Acute warning symptoms reported. Seek immediate medical attention.",
                    "recommendation": (
                        "Contact emergency services or visit urgent medical care immediately. "
                        "A normal or low voice score must never delay emergency evaluation."
                    ),
                }

        deviating = baseline_comparison.get("deviating_features", [])
        max_abs_z = float(baseline_comparison.get("max_abs_z", 0.0))
        baseline_available = bool(baseline_comparison.get("available", False))
        pattern_score = ml_results.get("parkinsons_pattern_score")

        # 2. Deterministic personal-baseline deviation triage
        if baseline_available:
            if len(deviating) >= 3 or max_abs_z >= 3.5:
                return {
                    "level": "red",
                    "emergency_override": False,
                    "triggered_symptoms": [],
                    "message": "Sustained or substantial voice deviations detected relative to your personal baseline.",
                    "recommendation": (
                        "Repeat a 30-second recording in a quiet room to confirm consistency and "
                        "consider scheduling a timely evaluation with a qualified clinician."
                    ),
                }
            if len(deviating) >= 1 or max_abs_z >= 2.0:
                return {
                    "level": "amber",
                    "emergency_override": False,
                    "triggered_symptoms": [],
                    "message": "Some measurements differ from your usual baseline pattern.",
                    "recommendation": (
                        "Repeat the recording under similar quiet conditions over the next few days "
                        "to monitor whether this change persists."
                    ),
                }
            return {
                "level": "green",
                "emergency_override": False,
                "triggered_symptoms": [],
                "message": "No substantial deviation detected relative to your personal voice baseline.",
                "recommendation": "Continue routine voice monitoring.",
            }

        # 3. Fallback when personal baseline (< 5 recordings) is still building
        if pattern_score is not None and pattern_score >= 0.7:
            return {
                "level": "amber",
                "emergency_override": False,
                "triggered_symptoms": [],
                "message": "Elevated acoustic variation noted while your personal baseline is still being established.",
                "recommendation": (
                    "Complete 5 quality-passing recordings in consistent conditions so deviations can "
                    "be measured accurately against your own voice baseline."
                ),
            }

        return {
            "level": "green",
            "emergency_override": False,
            "triggered_symptoms": [],
            "message": "Quality-passing recording captured. Continue building your 5-recording personal baseline.",
            "recommendation": "Record under consistent quiet conditions until your personal baseline is established.",
        }
