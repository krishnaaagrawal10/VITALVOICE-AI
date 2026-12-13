import json
from pathlib import Path
from typing import Any, Dict, Optional

from app.config import get_settings


class ModelService:
    """
    Member 2 integration boundary: loads trained ML artifacts from `backend/app/ml_models/`
    (`feature_schema.json`, `parkinsons_classifier.joblib`, `updrs_regressor.joblib`).
    Falls back cleanly to non-diagnostic research placeholder outputs when artifacts
    are absent or the recording task_type is incompatible.
    """

    def __init__(self, models_dir: Optional[str] = None) -> None:
        settings = get_settings()
        self.models_dir = Path(models_dir or settings.ML_MODELS_DIR)
        self.schema = self._load_schema()
        self.classifier = self._load_artifact("parkinsons_classifier.joblib")
        self.regressor = self._load_artifact("updrs_regressor.joblib")

    def _load_schema(self) -> Dict[str, Any]:
        schema_path = self.models_dir / "feature_schema.json"
        if schema_path.exists():
            try:
                return json.loads(schema_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _load_artifact(self, filename: str):
        artifact_path = self.models_dir / filename
        if not artifact_path.exists():
            return None
        try:
            import joblib  # type: ignore

            return joblib.load(artifact_path)
        except Exception:
            return None

    def predict(self, features: Dict[str, float], task_type: str = "sustained_vowel") -> Dict[str, Any]:
        compatible_tasks = self.schema.get("compatible_tasks", ["sustained_vowel"])
        task_compatible = task_type in compatible_tasks

        if self.classifier is not None and task_compatible:
            ordered_names = self.schema.get("classifier_features", list(features.keys()))
            vector = [[float(features.get(name, 0.0)) for name in ordered_names]]
            if hasattr(self.classifier, "predict_proba"):
                score = float(self.classifier.predict_proba(vector)[0][1])
            else:
                score = float(self.classifier.predict(vector)[0])

            severity_estimate = None
            if self.regressor is not None:
                reg_names = self.schema.get("regressor_features", ordered_names)
                reg_vec = [[float(features.get(name, 0.0)) for name in reg_names]]
                severity_estimate = round(float(self.regressor.predict(reg_vec)[0]), 2)

            return {
                "model_version": self.schema.get("version", "uci-174-v1.0"),
                "parkinsons_pattern_score": round(score, 4),
                "severity_estimate": severity_estimate,
                "task_compatible": True,
                "is_placeholder": False,
                "note": "Research model output derived from UCI acoustic feature definitions; not a clinical probability or diagnosis.",
            }

        # Deterministic heuristic placeholder until Member 2 drops in trained artifacts
        jitter = features.get("jitter", 0.5)
        shimmer = features.get("shimmer", 3.0)
        hnr = features.get("hnr", 20.0)
        heuristic = min(
            0.95,
            max(0.05, 0.15 + 0.08 * max(0.0, jitter - 0.6) + 0.03 * max(0.0, shimmer - 3.5) + 0.02 * max(0.0, 20.0 - hnr)),
        )
        return {
            "model_version": "research-stub-v1.0",
            "parkinsons_pattern_score": round(heuristic, 4) if task_compatible else None,
            "severity_estimate": None,
            "task_compatible": task_compatible,
            "is_placeholder": True,
            "note": (
                "Placeholder research output (awaiting trained UCI 174/189 artifacts in ml_models/)"
                if task_compatible
                else f"Population model is scoped for {compatible_tasks}, not '{task_type}'. Personal baseline monitoring still applies."
            ),
        }
