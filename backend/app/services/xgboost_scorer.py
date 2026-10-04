"""
XGBoost Fraud Scorer with SHAP Explainability Engine.
Phase 2 Research Component for CTS Cheque Fraud Detection.

Novel academic contribution:
Replaces heuristic/static weighted rule engines with a trained, calibrated
gradient-boosted decision tree ensemble providing local SHAP (SHapley Additive
exPlanations) feature attribution for every clearing decision.
Directly addresses RBI / Basel regulatory transparency and 'black box' AI concerns.
"""

import os
import json
import logging
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

logger = logging.getLogger(__name__)

FEATURE_NAMES = [
    "ela_score",                  # 0: ELA digital alteration (0-100)
    "ink_discrepancy_score",      # 1: Multi-pen / ink inconsistency (0-1)
    "erasure_score",              # 2: Inpainting / whiteout erasure (0-1)
    "signature_similarity",       # 3: Signature match score (0-1, 1=identical)
    "amount_word_figure_delta",   # 4: Normalized discrepancy between legal & courtesy amount (0-1)
    "micr_checksum_valid",        # 5: Luhn / Mod-10 checksum result (1=valid, 0=invalid/warning)
    "positive_pay_penalty",       # 6: RBI PPS penalty (0=matched, 10=unregistered, 40=mismatch)
    "blur_score",                 # 7: Laplacian variance image quality (0-200 clipped)
    "ocr_confidence",             # 8: Temperature-calibrated OCR confidence (0-1)
    "is_duplicate",               # 9: Duplicate perceptual hash match (0/1)
    "date_staleness_days",        # 10: Staleness or future deviation in days (0 if valid)
    "missing_fields_count",       # 11: Count of missing mandatory fields (0-4)
]


class XGBoostFraudScorer:
    """
    Explainable Cheque Fraud Scorer using XGBoost and TreeSHAP.
    """

    DEFAULT_MODEL_FILENAME = "xgb_fraud_scorer.json"

    def __init__(self, model_path: Optional[str] = None):
        base_dir = Path(__file__).resolve().parent.parent
        self.model_dir = base_dir / "models"
        self.model_path = Path(model_path) if model_path else (self.model_dir / self.DEFAULT_MODEL_FILENAME)
        self.model = None
        self.explainer = None
        self._is_ready = False

        self._load_or_bootstrap()

    def _load_or_bootstrap(self):
        """Load model from disk or train on synthetic bootstrap dataset."""
        try:
            import xgboost as xgb
            import shap

            if self.model_path.exists():
                try:
                    self.model = xgb.XGBClassifier()
                    self.model.load_model(str(self.model_path))
                    self.explainer = shap.TreeExplainer(self.model)
                    self._is_ready = True
                    logger.info(f"Loaded XGBoost fraud scorer from {self.model_path}")
                    return
                except Exception as e:
                    logger.warning(f"Failed to load existing XGBoost model: {e}. Re-training bootstrap model...")

            # Model not on disk or failed to load: bootstrap train
            self._train_bootstrap_model()

        except ImportError as e:
            logger.warning(f"XGBoost or SHAP not available ({e}). Fallback heuristic engine active.")
            self._is_ready = False

    def _train_bootstrap_model(self):
        """
        Train XGBoost model on a calibrated synthetic distribution reflecting
        diverse CTS-2010 cheque fraud patterns and legitimate clearing presentations.
        """
        try:
            import xgboost as xgb
            import shap

            X, y = self._generate_synthetic_dataset(n_samples=2500, random_seed=42)

            clf = xgb.XGBClassifier(
                n_estimators=120,
                max_depth=4,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                eval_metric="logloss",
                random_state=42
            )
            clf.fit(X, y)

            self.model_dir.mkdir(parents=True, exist_ok=True)
            clf.save_model(str(self.model_path))
            self.model = clf
            self.explainer = shap.TreeExplainer(clf)
            self._is_ready = True
            logger.info(f"Trained and saved bootstrap XGBoost fraud scorer at {self.model_path}")

        except Exception as e:
            logger.error(f"Failed to train bootstrap XGBoost model: {e}")
            self._is_ready = False

    @staticmethod
    def _generate_synthetic_dataset(n_samples: int = 2500, random_seed: int = 42) -> Tuple[np.ndarray, np.ndarray]:
        """
        Synthesize realistic feature vectors across:
        1. Genuine cheques (low ELA, high sig similarity, matching amounts, PPS matched)
        2. Signature forgeries (low sig similarity, moderate ELA)
        3. Amount alteration / tampering (high ELA, ink discrepancy, amount mismatch, PPS mismatch)
        4. Positive Pay mismatches (amount/payee/date altered)
        5. Duplicate cheque fraud
        6. Incomplete / blank cheques
        """
        rng = np.random.RandomState(random_seed)
        X = np.zeros((n_samples, len(FEATURE_NAMES)), dtype=np.float32)
        y = np.zeros(n_samples, dtype=np.int32)

        n_genuine = int(n_samples * 0.65)
        n_fraud = n_samples - n_genuine

        # --- Genuine Cheques (Class 0) ---
        for i in range(n_genuine):
            ela = rng.uniform(0.0, 28.0)
            ink = rng.uniform(0.0, 0.22)
            erasure = rng.uniform(0.0, 0.18)
            sig_sim = rng.uniform(0.72, 0.98)
            amt_delta = 0.0 if rng.rand() > 0.05 else rng.uniform(0.0, 0.10)
            micr_valid = 1.0 if rng.rand() > 0.02 else 0.0
            pps_pen = 0.0 if rng.rand() > 0.15 else 10.0  # 15% under 50k unregistered
            blur = rng.uniform(65.0, 190.0)
            ocr_conf = rng.uniform(0.78, 0.99)
            duplicate = 0.0
            stale = 0.0
            missing = 0.0

            X[i] = [
                ela, ink, erasure, sig_sim, amt_delta, micr_valid,
                pps_pen, blur, ocr_conf, duplicate, stale, missing
            ]
            y[i] = 0

        # --- Fraudulent Cheques (Class 1) ---
        for i in range(n_genuine, n_samples):
            fraud_type = rng.choice([
                "forged_sig", "tampered_amount", "pps_mismatch",
                "duplicate", "stale_unauthorized", "blank_leaf"
            ])

            ela = rng.uniform(5.0, 35.0)
            ink = rng.uniform(0.05, 0.3)
            erasure = rng.uniform(0.0, 0.25)
            sig_sim = rng.uniform(0.65, 0.92)
            amt_delta = 0.0
            micr_valid = 1.0
            pps_pen = 0.0
            blur = rng.uniform(40.0, 150.0)
            ocr_conf = rng.uniform(0.55, 0.92)
            duplicate = 0.0
            stale = 0.0
            missing = 0.0

            if fraud_type == "forged_sig":
                sig_sim = rng.uniform(0.10, 0.48)
                ink = rng.uniform(0.25, 0.70)
            elif fraud_type == "tampered_amount":
                ela = rng.uniform(62.0, 95.0)
                ink = rng.uniform(0.40, 0.90)
                erasure = rng.uniform(0.35, 0.85)
                amt_delta = rng.uniform(0.60, 1.0)
                pps_pen = rng.choice([40.0, 40.0, 10.0])
            elif fraud_type == "pps_mismatch":
                pps_pen = 40.0
                amt_delta = rng.uniform(0.40, 1.0) if rng.rand() > 0.4 else 0.0
            elif fraud_type == "duplicate":
                duplicate = 1.0
            elif fraud_type == "stale_unauthorized":
                stale = rng.uniform(91.0, 360.0)
            elif fraud_type == "blank_leaf":
                missing = rng.choice([2.0, 3.0, 4.0])
                sig_sim = 0.0

            X[i] = [
                ela, ink, erasure, sig_sim, amt_delta, micr_valid,
                pps_pen, blur, ocr_conf, duplicate, stale, missing
            ]
            y[i] = 1

        return X, y

    def extract_feature_vector(self, raw_features: Dict[str, Any]) -> Dict[str, float]:
        """
        Normalize and sanitize incoming forensic signals into the canonical 12-feature schema.
        """
        # 1. ELA score (0-100)
        ela = float(raw_features.get("ela_score", 0.0))
        ela = max(0.0, min(100.0, ela))

        # 2. Ink discrepancy score (0-1)
        ink = float(raw_features.get("ink_discrepancy_score", 0.0))
        ink = max(0.0, min(1.0, ink))

        # 3. Erasure score (0-1)
        erasure = float(raw_features.get("erasure_score", 0.0))
        erasure = max(0.0, min(1.0, erasure))

        # 4. Signature similarity (0-1)
        sig_sim = float(raw_features.get("signature_similarity", 0.85))
        sig_sim = max(0.0, min(1.0, sig_sim))

        # 5. Amount word-figure delta (0-1)
        amt_match = raw_features.get("amount_match", True)
        if isinstance(amt_match, dict):
            amt_matched = amt_match.get("is_matched", True)
        else:
            amt_matched = bool(amt_match)
        amt_delta = 0.0 if amt_matched else 1.0
        if "amount_delta" in raw_features:
            amt_delta = max(0.0, min(1.0, float(raw_features["amount_delta"])))

        # 6. MICR checksum valid (0/1)
        micr_valid = 1.0 if raw_features.get("micr_checksum_valid", True) else 0.0

        # 7. Positive pay penalty (0 / 10 / 40)
        pps_pen = float(raw_features.get("positive_pay_penalty", 0.0))

        # 8. Blur score (0-200)
        blur = float(raw_features.get("blur_score", 100.0))
        blur = max(0.0, min(200.0, blur))

        # 9. OCR confidence (0-1)
        ocr_conf = float(raw_features.get("ocr_confidence", 0.90))
        ocr_conf = max(0.0, min(1.0, ocr_conf))

        # 10. Duplicate cheque flag (0/1)
        is_dup = 1.0 if raw_features.get("is_duplicate", False) else 0.0

        # 11. Date staleness (days)
        date_policy = raw_features.get("date_policy", {})
        stale_days = 0.0
        if isinstance(date_policy, dict):
            if date_policy.get("is_stale"):
                stale_days = float(date_policy.get("days_past_valid", 95.0))
            elif date_policy.get("is_future_dated"):
                stale_days = float(date_policy.get("days_future", 10.0))

        # 12. Missing fields count (0-4)
        missing_count = float(raw_features.get("missing_fields_count", 0.0))

        return {
            "ela_score": round(ela, 2),
            "ink_discrepancy_score": round(ink, 4),
            "erasure_score": round(erasure, 4),
            "signature_similarity": round(sig_sim, 4),
            "amount_word_figure_delta": round(amt_delta, 4),
            "micr_checksum_valid": micr_valid,
            "positive_pay_penalty": round(pps_pen, 2),
            "blur_score": round(blur, 2),
            "ocr_confidence": round(ocr_conf, 4),
            "is_duplicate": is_dup,
            "date_staleness_days": round(stale_days, 1),
            "missing_fields_count": missing_count,
        }

    def predict(self, raw_features: Dict[str, Any]) -> Tuple[float, Dict[str, Any], Dict[str, float]]:
        """
        Generate calibrated fraud score (0-100) and SHAP feature explanations.

        Returns:
            score: float 0-100 (probability of fraud)
            shap_explanation: Dict containing feature importances, base value, and top risk factors
            feature_vector: Dict of sanitized feature values
        """
        vec_dict = self.extract_feature_vector(raw_features)
        x_row = np.array([[vec_dict[fn] for fn in FEATURE_NAMES]], dtype=np.float32)

        if not self._is_ready or self.model is None or self.explainer is None:
            # Deterministic fallback engine matching rule weights
            fallback_score = self._compute_fallback_score(vec_dict)
            explanation = self._build_heuristic_explanation(vec_dict, fallback_score)
            return fallback_score, explanation, vec_dict

        try:
            proba = self.model.predict_proba(x_row)[0][1]
            fraud_score = round(float(proba) * 100.0, 2)

            # Compute SHAP values
            shap_values = self.explainer.shap_values(x_row)
            # TreeExplainer returns array or list depending on shap version
            if isinstance(shap_values, list):
                raw_shap = shap_values[1][0] if len(shap_values) > 1 else shap_values[0][0]
            elif len(shap_values.shape) == 3:
                raw_shap = shap_values[0, :, 1]
            else:
                raw_shap = shap_values[0]

            shap_dict = {
                FEATURE_NAMES[idx]: round(float(raw_shap[idx]), 4)
                for idx in range(len(FEATURE_NAMES))
            }

            # Extract top positive contributors to fraud risk
            positive_impacts = sorted(
                [(k, v) for k, v in shap_dict.items() if v > 0.0],
                key=lambda item: item[1],
                reverse=True
            )

            top_factors = []
            friendly_names = {
                "ela_score": "Digital pixel alteration (ELA anomaly)",
                "ink_discrepancy_score": "Multiple pen ink inconsistencies",
                "erasure_score": "Inpainting or chemical/whiteout erasure",
                "signature_similarity": "Signature deviation from account specimen",
                "amount_word_figure_delta": "Discrepancy between amount in words and figures",
                "micr_checksum_valid": "MICR band Mod-10 checksum failure",
                "positive_pay_penalty": "RBI Positive Pay pre-registration mismatch",
                "blur_score": "Low image quality / optical blur",
                "ocr_confidence": "Low OCR recognition clarity",
                "is_duplicate": "Duplicate cheque presentation detected",
                "date_staleness_days": "Stale or post-dated cheque violation",
                "missing_fields_count": "Incomplete or blank mandatory cheque fields",
            }

            for feat, val in positive_impacts[:3]:
                top_factors.append(friendly_names.get(feat, feat))

            base_val = float(getattr(self.explainer, "expected_value", [0.5])[1]
                             if isinstance(getattr(self.explainer, "expected_value", None), (list, np.ndarray))
                             else getattr(self.explainer, "expected_value", 0.5))

            explanation = {
                "feature_importances": shap_dict,
                "base_value": round(base_val, 4),
                "predicted_score": fraud_score,
                "top_risk_factors": top_factors,
                "engine": "xgboost_tree_shap",
            }

            return fraud_score, explanation, vec_dict

        except Exception as e:
            logger.warning(f"Error during XGBoost inference ({e}), invoking fallback engine.")
            fallback_score = self._compute_fallback_score(vec_dict)
            explanation = self._build_heuristic_explanation(vec_dict, fallback_score)
            return fallback_score, explanation, vec_dict

    @staticmethod
    def _compute_fallback_score(v: Dict[str, float]) -> float:
        """Rule engine fallback ensuring 100% availability."""
        score = 0.0
        if v["is_duplicate"] > 0:
            score += 50.0
        if v["amount_word_figure_delta"] > 0.5:
            score += 30.0
        if v["micr_checksum_valid"] < 0.5:
            score += 10.0
        if v["positive_pay_penalty"] >= 40.0:
            score += 45.0
        elif v["positive_pay_penalty"] >= 10.0:
            score += 15.0
        if v["ela_score"] > 60.0:
            score += 25.0
        if v["ink_discrepancy_score"] > 0.35:
            score += 20.0
        if v["erasure_score"] > 0.30:
            score += 15.0
        if v["signature_similarity"] < 0.42:
            score += 45.0
        elif v["signature_similarity"] < 0.68:
            score += 20.0
        if v["ocr_confidence"] < 0.50:
            score += 15.0
        if v["date_staleness_days"] > 0.0:
            score += 25.0
        if v["missing_fields_count"] >= 2:
            score += 40.0
        return min(100.0, max(0.0, round(score, 2)))

    @staticmethod
    def _build_heuristic_explanation(v: Dict[str, float], score: float) -> Dict[str, Any]:
        """Build structured pseudo-SHAP explanation when running in fallback mode."""
        simulated_shap = {}
        for feat in FEATURE_NAMES:
            simulated_shap[feat] = 0.0

        if v["is_duplicate"] > 0:
            simulated_shap["is_duplicate"] = 0.40
        if v["signature_similarity"] < 0.50:
            simulated_shap["signature_similarity"] = 0.35
        if v["positive_pay_penalty"] >= 40:
            simulated_shap["positive_pay_penalty"] = 0.30
        if v["amount_word_figure_delta"] > 0.5:
            simulated_shap["amount_word_figure_delta"] = 0.25
        if v["ela_score"] > 50:
            simulated_shap["ela_score"] = 0.20

        top = [k for k, val in sorted(simulated_shap.items(), key=lambda x: x[1], reverse=True) if val > 0]
        return {
            "feature_importances": simulated_shap,
            "base_value": 0.25,
            "predicted_score": score,
            "top_risk_factors": top[:3],
            "engine": "calibrated_heuristic_fallback",
        }
