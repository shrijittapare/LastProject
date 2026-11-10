import json
import re
import cv2
from typing import Dict, Optional, List, Any
from .amount_validator import AmountValidator
from .signature_service import SignatureService
from .micr_service import MICRService
from .forensics_service import ForensicsService
from .xgboost_scorer import XGBoostFraudScorer

class FraudService:
    """
    Unified Multi-Modal Cheque Fraud Detection Engine with XGBoost + SHAP Explainability.
    Combines:
    1. NLP Amount Words vs Figures Cross-Verification
    2. Image Forensics (ELA Tampering, Ink Consistency, Erasure)
    3. MICR / CTS-2010 Band Validation with Mod-10 Checksum
    4. Multi-Specimen Ensemble Signature Verification
    5. Duplicate Cheque Detection (Perceptual Hashing)
    6. RBI Positive Pay Cross-Verification
    7. Calibrated XGBoost Decision Tree Scorer with TreeSHAP Explanations
    """

    def __init__(self):
        self.signature_service = SignatureService()
        self.micr_service = MICRService()
        self.xgb_scorer = XGBoostFraudScorer()
        self.fraud_keywords = [
            "specimen", "void", "test",
            # Note: 'cancel' and 'sample' removed from simple list — matched with context below
            # to avoid false positives from 'AC/PAYEE ONLY' crossing instructions
        ]
        # Context-aware high-risk terms requiring full-word boundary matching
        self.context_keywords = [
            r'\bcancel(?:led)?\b',
            r'\bsample\b',
            r'\balter(?:ed|ation)?\b',
            r'\boverwrite\b',
            r'\bduplicate\b',
        ]

    def analyze_fraud(
        self,
        ocr_result: Dict,
        image_path: str,
        reference_specimen_path: Optional[Any] = None,
        existing_hashes: Optional[List[str]] = None,
        positive_pay_status: Optional[str] = None,
        positive_pay_penalty: Optional[float] = None,
        blur_score: Optional[float] = None,
    ) -> Dict:
        """
        Perform comprehensive multi-modal fraud analysis on a cheque image.
        """
        text = ocr_result.get("text", "").lower()
        confidence = float(ocr_result.get("confidence", 0.0))
        extracted_fields = ocr_result.get("extracted_fields", {})

        fraud_score = 0.0
        suspicious_regions = []

        # Load image for CV and Forensics
        cv_img = cv2.imread(image_path)
        if cv_img is None:
            raise ValueError(f"Failed to read cheque image for analysis: {image_path}")

        # -------------------------------------------------------------
        # 1. PERCEPTUAL HASH & DUPLICATE CHEQUE CHECK
        # -------------------------------------------------------------
        phash = ForensicsService.compute_phash(cv_img)
        dhash = ForensicsService.compute_dhash(cv_img)
        is_duplicate = False
        duplicate_distance = 64

        if existing_hashes:
            for ex_hash in existing_hashes:
                dist = ForensicsService.hamming_distance(phash, ex_hash)
                if dist < duplicate_distance:
                    duplicate_distance = dist
                if dist <= 4:  # Exact or near-identical image match
                    is_duplicate = True
                    fraud_score += 50.0
                    suspicious_regions.append({
                        "type": "duplicate_cheque",
                        "description": f"DUPLICATE DETECTED: This cheque image has already been presented (Hamming distance: {dist})",
                        "severity": "high"
                    })
                    break

        # -------------------------------------------------------------
        # 2. LEGAL AMOUNT (WORDS) VS COURTESY AMOUNT (FIGURES)
        # -------------------------------------------------------------
        amount_figures = extracted_fields.get("amount_figures") or extracted_fields.get("amount")
        amount_words = extracted_fields.get("amount_words")

        amount_validation = AmountValidator.validate_amount_consistency(amount_figures, amount_words)
        if not amount_validation.get("is_matched", False):
            penalty = amount_validation.get("fraud_penalty", 0.0)
            if penalty > 0:
                fraud_score += penalty
                suspicious_regions.append({
                    "type": "amount_discrepancy",
                    "description": amount_validation.get("message"),
                    "severity": "high" if penalty >= 30.0 else "medium"
                })

        # -------------------------------------------------------------
        # 3. MICR / CTS-2010 VALIDATION
        # -------------------------------------------------------------
        micr_text = extracted_fields.get("micr_raw") or text
        micr_validation = self.micr_service.parse_micr_from_text(micr_text)
        if not micr_validation.get("is_valid", False):
            micr_penalty = micr_validation.get("fraud_penalty", 15.0)
            fraud_score += micr_penalty
            suspicious_regions.append({
                "type": "invalid_micr",
                "description": micr_validation.get("message"),
                "severity": "medium" if micr_penalty < 25.0 else "high"
            })
        elif micr_validation.get("checksum_warning"):
            fraud_score += 10.0
            suspicious_regions.append({
                "type": "micr_checksum_mismatch",
                "description": "MICR cheque number failed Mod-10 checksum validation (possible digit tampering)",
                "severity": "medium"
            })

        # -------------------------------------------------------------
        # 4. ERROR LEVEL ANALYSIS (ELA) FOR DIGITAL ALTERATION
        # -------------------------------------------------------------
        try:
            ela_score, _ = ForensicsService.perform_error_level_analysis(image_path)
            if ela_score > 60.0:
                fraud_score += 25.0
                suspicious_regions.append({
                    "type": "digital_tampering_ela",
                    "description": f"High digital alteration index detected ({ela_score}/100) indicating edited text or pasted regions",
                    "severity": "high"
                })
            elif ela_score > 40.0:
                fraud_score += 10.0
                suspicious_regions.append({
                    "type": "compression_artifacts",
                    "description": f"Minor compression discrepancy ({ela_score}/100)",
                    "severity": "low"
                })
        except Exception as e:
            ela_score = 0.0

        # -------------------------------------------------------------
        # 5. INK DISCREPANCY & MULTIPLE PEN OVERWRITING
        # -------------------------------------------------------------
        ink_analysis = ForensicsService.detect_ink_discrepancy(cv_img)
        if ink_analysis.get("is_suspicious", False):
            fraud_score += 20.0
            suspicious_regions.append({
                "type": "ink_inconsistency",
                "description": ink_analysis.get("message"),
                "severity": "medium"
            })

        # -------------------------------------------------------------
        # 6. WHITEOUT / ERASURE / INPAINTING DETECTION
        # -------------------------------------------------------------
        erasure_analysis = ForensicsService.detect_inpainting_and_whiteout(cv_img)
        if erasure_analysis.get("is_suspicious", False):
            fraud_score += 15.0
            suspicious_regions.append({
                "type": "whiteout_erasure",
                "description": erasure_analysis.get("message"),
                "severity": "medium"
            })

        # -------------------------------------------------------------
        # 7. SIGNATURE VERIFICATION
        # -------------------------------------------------------------
        template_key = extracted_fields.get("template_key") or ocr_result.get("template_key")
        signature_analysis = self.signature_service.verify_signatures(
            current_image_path_or_array=cv_img,
            reference_image_path_or_array=reference_specimen_path,
            template_key=template_key,
            ocr_fields=extracted_fields
        )
        sig_verdict = signature_analysis.get("decision")
        if sig_verdict == "mismatch":
            fraud_score += 45.0
            suspicious_regions.append({
                "type": "signature_forgery",
                "description": signature_analysis.get("message"),
                "severity": "high"
            })
        elif sig_verdict == "suspicious":
            fraud_score += 20.0
            suspicious_regions.append({
                "type": "signature_suspicious",
                "description": signature_analysis.get("message"),
                "severity": "medium"
            })
        elif sig_verdict == "missing_signature":
            fraud_score += 45.0
            suspicious_regions.append({
                "type": "missing_signature",
                "description": "Cheque is unsigned or signature region is blank",
                "severity": "high"
            })

        # -------------------------------------------------------------
        # 8. RULE-BASED CHECKS (KEYWORDS, CONFIDENCE, DATES, BLANK FIELDS)
        # -------------------------------------------------------------
        # Low OCR confidence
        if confidence < 0.50 and confidence > 0.0:
            fraud_score += 15.0
            suspicious_regions.append({
                "type": "low_ocr_confidence",
                "description": f"Low OCR text clarity ({int(confidence*100)}%) indicating degraded cheque or tampering",
                "severity": "medium"
            })

        # Fraud / Void keywords — simple list
        for keyword in self.fraud_keywords:
            if keyword in text:
                fraud_score += 20.0
                suspicious_regions.append({
                    "type": "suspicious_keyword",
                    "description": f"Found high-risk indicator term: '{keyword.upper()}'",
                    "severity": "high"
                })
                break

        # Context-aware keyword matching (word-boundary, avoids AC/PAYEE false positives)
        import re as _re
        for kw_pattern in self.context_keywords:
            if _re.search(kw_pattern, text, _re.IGNORECASE):
                # Skip if the match is embedded in legitimate crossing instructions
                if 'payee' in text and 'acpayee' in text.replace(' ', '').replace('/', ''):
                    continue
                fraud_score += 20.0
                suspicious_regions.append({
                    "type": "suspicious_keyword",
                    "description": f"Found high-risk indicator matching pattern: '{kw_pattern}'",
                    "severity": "high"
                })
                break

        # Date Policy Validation (Stale / Post-Dated)
        date_policy = extracted_fields.get("date_policy")
        if not date_policy and extracted_fields.get("date"):
            from .regex_ensemble_service import RegexEnsembleService
            date_policy = RegexEnsembleService.validate_date_policy(extracted_fields.get("date"))

        if date_policy:
            if date_policy.get("is_stale"):
                fraud_score += date_policy.get("fraud_penalty", 25.0)
                suspicious_regions.append({
                    "type": "stale_cheque",
                    "description": date_policy.get("message"),
                    "severity": "high"
                })
            elif date_policy.get("is_future_dated"):
                fraud_score += date_policy.get("fraud_penalty", 20.0)
                suspicious_regions.append({
                    "type": "future_dated_cheque",
                    "description": date_policy.get("message"),
                    "severity": "medium"
                })

        # Missing Payee or Blank High-Risk Fields
        has_payee = bool(extracted_fields.get("payee"))
        has_amount = bool(extracted_fields.get("amount_figures") or extracted_fields.get("amount"))
        has_words = bool(extracted_fields.get("amount_words"))

        is_blank_cheque = False
        if not has_payee and not has_amount and not has_words:
            # Completely blank cheque (high risk of unauthorized alteration or pre-signed blank leaf)
            fraud_score += 50.0
            is_blank_cheque = True
            suspicious_regions.append({
                "type": "blank_cheque",
                "description": "BLANK CHEQUE DETECTED: Payee, amount in figures, and amount in words are all missing/blank",
                "severity": "high"
            })
        elif not has_amount and not has_words:
            fraud_score += 35.0
            suspicious_regions.append({
                "type": "missing_amount",
                "description": "INCOMPLETE CHEQUE: Cheque has no amount in figures or words",
                "severity": "high"
            })
        elif not has_payee:
            # Payee missing while amount is present
            fraud_score += 25.0
            suspicious_regions.append({
                "type": "missing_payee",
                "description": "Payee name is blank on a filled cheque",
                "severity": "medium"
            })

        if not extracted_fields.get("date"):
            fraud_score += 15.0
            suspicious_regions.append({
                "type": "missing_date",
                "description": "Cheque issue date could not be extracted",
                "severity": "low"
            })

        # -------------------------------------------------------------
        # 9. EXPLAINABLE ML FRAUD SCORING (XGBoost + TreeSHAP)
        # -------------------------------------------------------------
        missing_count = sum([
            not has_payee,
            not has_amount,
            not has_words,
            not bool(extracted_fields.get("date"))
        ])

        raw_features = {
            "ela_score": round(ela_score, 2) if 'ela_score' in locals() else 0.0,
            "ink_discrepancy_score": ink_analysis.get("discrepancy_score", 0.0),
            "erasure_score": erasure_analysis.get("erasure_score", 0.0),
            "signature_similarity": signature_analysis.get("similarity_score", 0.85),
            "amount_match": amount_validation,
            "micr_checksum_valid": micr_validation.get("checksum_valid", True),
            "positive_pay_penalty": positive_pay_penalty if positive_pay_penalty is not None else 0.0,
            "blur_score": blur_score if blur_score is not None else 100.0,
            "ocr_confidence": ocr_result.get("calibrated_confidence", confidence),
            "is_duplicate": is_duplicate,
            "date_policy": date_policy or {},
            "missing_fields_count": missing_count,
        }

        xgb_score, shap_explanation, feature_vector = self.xgb_scorer.predict(raw_features)

        # -------------------------------------------------------------
        # FINAL SCORE & DECISION COMPUTATION
        # -------------------------------------------------------------
        # Mandatory CTS-2010 Clearance Rule:
        # A cheque CANNOT be approved if:
        # 1. Unsigned / Missing signature
        # 2. Both numerical and words amounts are missing
        # 3. It is a blank / unfilled cheque leaf
        if sig_verdict == "missing_signature" or is_blank_cheque or (not has_amount and not has_words):
            fraud_score = max(xgb_score, 80.0)
            risk_level = "high"
            decision = "reject"
        else:
            fraud_score = min(100.0, max(0.0, round(xgb_score, 2)))
            if fraud_score < 30.0:
                risk_level = "low"
                decision = "approve"
            elif fraud_score < 60.0:
                risk_level = "medium"
                decision = "flag"
            else:
                risk_level = "high"
                decision = "reject"

        # Forensic metadata dictionary
        forensic_details = {
            "perceptual_hash": phash,
            "difference_hash": dhash,
            "is_duplicate": is_duplicate,
            "ela_tampering_score": round(ela_score, 2) if 'ela_score' in locals() else 0.0,
            "ink_discrepancy_score": ink_analysis.get("discrepancy_score", 0.0),
            "erasure_score": erasure_analysis.get("erasure_score", 0.0),
            "amount_validation": amount_validation,
            "micr_validation": micr_validation,
            "signature_analysis": signature_analysis,
            "date_validation": date_policy or {},
            "micr_checksum_valid": micr_validation.get("checksum_valid", True),
            "shap_explanation": shap_explanation,
            "feature_vector": feature_vector,
            "scorer_engine": shap_explanation.get("engine", "xgboost_tree_shap")
        }

        return {
            "score": fraud_score,
            "risk_level": risk_level,
            "decision": decision,
            "suspicious_regions": json.dumps(suspicious_regions),
            "phash": phash,
            "micr_data": micr_validation,
            "micr_checksum_valid": micr_validation.get("checksum_valid", True),
            "date_policy": date_policy or {},
            "signature_data": signature_analysis,
            "amount_data": amount_validation,
            "shap_values": json.dumps(shap_explanation.get("feature_importances", {})),
            "shap_explanation": shap_explanation,
            "feature_vector": json.dumps(feature_vector),
            "forensic_details": forensic_details
        }

