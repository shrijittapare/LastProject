"""
Phase 2 Feature Verification Test Suite.
Tests: XGBoost Scorer, SHAP Explanations, TemperatureScaler, Multi-Specimen Signature, OCR Calibration.
Run: python test_phase2_features.py
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_phase2.db")

PASS = "[PASS]"
FAIL = "[FAIL]"
results = []

# -------------------------------------------------------------------
# 1. XGBoostFraudScorer — import and predict
# -------------------------------------------------------------------
print("\n=== Phase 2 Test Suite ===\n")
print("1. XGBoostFraudScorer")
try:
    from app.services.xgboost_scorer import XGBoostFraudScorer, FEATURE_NAMES
    scorer = XGBoostFraudScorer()

    # Test 1a: Clean cheque -> low risk
    score_clean, expl_clean, vec_clean = scorer.predict({
        "ela_score": 5.0,
        "ink_discrepancy_score": 0.05,
        "erasure_score": 0.03,
        "signature_similarity": 0.88,
        "amount_match": {"is_matched": True},
        "micr_checksum_valid": True,
        "positive_pay_penalty": 0.0,
        "blur_score": 120.0,
        "ocr_confidence": 0.92,
        "is_duplicate": False,
        "date_policy": {},
        "missing_fields_count": 0,
    })

    ok1a = score_clean < 50.0
    print(f"  {PASS if ok1a else FAIL} Clean cheque score = {score_clean} (expected < 50)")
    results.append(ok1a)

    # Test 1b: Tampered cheque -> high risk
    score_fraud, expl_fraud, vec_fraud = scorer.predict({
        "ela_score": 85.0,
        "ink_discrepancy_score": 0.65,
        "erasure_score": 0.72,
        "signature_similarity": 0.21,
        "amount_match": {"is_matched": False},
        "micr_checksum_valid": False,
        "positive_pay_penalty": 40.0,
        "blur_score": 35.0,
        "ocr_confidence": 0.48,
        "is_duplicate": True,
        "date_policy": {"is_stale": True, "days_past_valid": 180},
        "missing_fields_count": 2,
    })

    ok1b = score_fraud > 50.0
    print(f"  {PASS if ok1b else FAIL} Fraud cheque score = {score_fraud} (expected > 50)")
    results.append(ok1b)

    # Test 1c: SHAP explanation has correct keys
    ok1c = (
        "feature_importances" in expl_fraud and
        "top_risk_factors" in expl_fraud and
        "engine" in expl_fraud and
        len(expl_fraud["top_risk_factors"]) >= 0
    )
    print(f"  {PASS if ok1c else FAIL} SHAP explanation keys present. Engine: {expl_fraud.get('engine')}")
    print(f"    Top risk factors: {expl_fraud.get('top_risk_factors')}")
    results.append(ok1c)

    # Test 1d: Feature vector has all 12 features
    ok1d = len(vec_fraud) == len(FEATURE_NAMES)
    print(f"  {PASS if ok1d else FAIL} Feature vector has {len(vec_fraud)} features (expected {len(FEATURE_NAMES)})")
    results.append(ok1d)

    # Test 1e: Feature extraction normalizes correctly
    vec_dict = scorer.extract_feature_vector({
        "ela_score": 999.0,  # clipped to 100
        "ocr_confidence": -0.5,  # clipped to 0
        "positive_pay_penalty": 40.0
    })
    ok1e = vec_dict["ela_score"] == 100.0 and vec_dict["ocr_confidence"] == 0.0
    print(f"  {PASS if ok1e else FAIL} Feature clipping: ela={vec_dict['ela_score']}, ocr={vec_dict['ocr_confidence']}")
    results.append(ok1e)

except Exception as e:
    print(f"  {FAIL} XGBoostFraudScorer import/predict failed: {e}")
    results.extend([False] * 5)

# -------------------------------------------------------------------
# 2. TemperatureScaler (OCR Calibration)
# -------------------------------------------------------------------
print("\n2. TemperatureScaler (OCR Confidence Calibration)")
try:
    from app.services.ocr_service import TemperatureScaler

    # T=1.4 -> should compress high confidence slightly and raise low
    cases = [
        (0.99, "high raw"),
        (0.75, "mid raw"),
        (0.50, "midpoint"),
        (0.30, "low raw"),
    ]
    ok2_all = True
    for raw, label in cases:
        cal = TemperatureScaler.calibrate(raw)
        in_range = 0.0 <= cal <= 1.0
        print(f"  {PASS if in_range else FAIL} {label}: raw={raw} -> calibrated={cal}")
        if not in_range:
            ok2_all = False

    # Verify T=1.4 compresses: calibrated(0.99) < 0.99
    cal_high = TemperatureScaler.calibrate(0.99)
    ok2_compress = cal_high < 0.99
    print(f"  {PASS if ok2_compress else FAIL} Temperature scaling compresses confidence: {cal_high:.4f} < 0.99")
    results.append(ok2_all and ok2_compress)

except Exception as e:
    print(f"  {FAIL} TemperatureScaler failed: {e}")
    results.append(False)

# -------------------------------------------------------------------
# 3. Multi-Specimen Signature Aggregation
# -------------------------------------------------------------------
print("\n3. Multi-Specimen Signature Aggregation")
try:
    from app.services.signature_service import SignatureService
    svc = SignatureService()

    # Test _aggregate_specimen_scores logic
    single = svc._aggregate_specimen_scores([0.82])
    double_score = svc._aggregate_specimen_scores([0.82, 0.75])
    triple_score = svc._aggregate_specimen_scores([0.82, 0.61, 0.90])  # drop 0.61, mean of [0.90, 0.82]

    ok3a = abs(single - 0.82) < 0.001
    ok3b = abs(double_score - 0.785) < 0.001
    expected_triple = (0.90 + 0.82) / 2  # mean of top-2
    ok3c = abs(triple_score - expected_triple) < 0.001

    print(f"  {PASS if ok3a else FAIL} Single specimen passthrough: {single:.4f} == 0.82")
    print(f"  {PASS if ok3b else FAIL} Two-specimen mean: {double_score:.4f} == 0.785")
    print(f"  {PASS if ok3c else FAIL} Three-specimen top-2 mean: {triple_score:.4f} == {expected_triple:.4f}")
    results.extend([ok3a, ok3b, ok3c])

    # Test calculate_enrollment_quality returns numeric
    import numpy as np
    test_img = np.random.randint(0, 255, (128, 256, 3), dtype=np.uint8)
    quality = svc.calculate_enrollment_quality(test_img)
    ok3d = isinstance(quality, float) and quality >= 0.0
    print(f"  {PASS if ok3d else FAIL} Enrollment quality from numpy array: {quality}")
    results.append(ok3d)

    # Test verify_signatures with list input (multi-specimen path)
    result_no_spec = svc.verify_signatures(
        current_image_path_or_array=test_img,
        reference_image_path_or_array=[]  # empty list -> presence-only
    )
    ok3e = "specimens_evaluated" in result_no_spec and result_no_spec["specimens_evaluated"] == 0
    print(f"  {PASS if ok3e else FAIL} Empty specimen list -> presence-only check. Specimens evaluated: {result_no_spec.get('specimens_evaluated')}")
    results.append(ok3e)

    result_with_spec = svc.verify_signatures(
        current_image_path_or_array=test_img,
        reference_image_path_or_array=[test_img, test_img]  # 2 identical -> should match
    )
    ok3f = "specimens_evaluated" in result_with_spec and result_with_spec["specimens_evaluated"] == 2
    print(f"  {PASS if ok3f else FAIL} Two-specimen evaluation. Specimens evaluated: {result_with_spec.get('specimens_evaluated')}, Score: {result_with_spec.get('similarity_score')}")
    results.append(ok3f)

except Exception as e:
    import traceback
    print(f"  {FAIL} Multi-specimen aggregation failed: {e}")
    traceback.print_exc()
    results.extend([False] * 6)

# -------------------------------------------------------------------
# 4. FraudService integration with XGBoostFraudScorer
# -------------------------------------------------------------------
print("\n4. FraudService XGBoost integration")
try:
    from app.services.fraud_service import FraudService
    fs = FraudService()

    # Check scorer is wired
    ok4a = hasattr(fs, "xgb_scorer") and fs.xgb_scorer is not None
    print(f"  {PASS if ok4a else FAIL} xgb_scorer attribute wired in FraudService")
    results.append(ok4a)

    # Check analyze_fraud signature accepts new params
    import inspect
    sig = inspect.signature(fs.analyze_fraud)
    params = list(sig.parameters.keys())
    ok4b = "positive_pay_penalty" in params and "blur_score" in params
    print(f"  {PASS if ok4b else FAIL} analyze_fraud accepts positive_pay_penalty and blur_score params")
    results.append(ok4b)

except Exception as e:
    print(f"  {FAIL} FraudService integration check failed: {e}")
    results.extend([False] * 2)

# -------------------------------------------------------------------
# 5. Pipeline Wiring Verification
# -------------------------------------------------------------------
print("\n5. Pipeline wiring checks (cheques.py)")
try:
    import inspect as pyinspect
    from app.api import cheques as ch_mod

    src = pyinspect.getsource(ch_mod.run_analysis_pipeline)

    checks = [
        ("ref_specimen_paths", "Multi-specimen path list"),
        (".limit(3)", "Limit to 3 specimens"),
        ("positive_pay_penalty", "PPS penalty passed to FraudService"),
        ("blur_score=cheque.blur_score", "blur_score passed to FraudService"),
        ("shap_values=fraud_result.get", "SHAP values stored in FraudAnalysis"),
        ("feature_vector=fraud_result.get", "Feature vector stored in FraudAnalysis"),
        ("pps_res = PositivePayService.verify_presented_cheque", "PPS called before fraud analysis"),
        ("positive_pay_status=pps_res", "PPS status stored"),
    ]

    all_pass = True
    for needle, label in checks:
        found = needle in src
        status = PASS if found else FAIL
        if not found:
            all_pass = False
        print(f"  {status} {label}")
        results.append(found)

except Exception as e:
    print(f"  {FAIL} Pipeline wiring check failed: {e}")
    results.extend([False] * 8)

# -------------------------------------------------------------------
# 6. OCR service calibrated_confidence output
# -------------------------------------------------------------------
print("\n6. OCR service returns calibrated_confidence")
try:
    import inspect as pyinspect
    from app.services import ocr_service as ocr_mod

    src = pyinspect.getsource(ocr_mod.OCRService.process_cheque)
    ok6a = "calibrated_confidence" in src and "TemperatureScaler.calibrate" in src
    print(f"  {PASS if ok6a else FAIL} process_cheque uses TemperatureScaler and returns calibrated_confidence")
    results.append(ok6a)

    ok6b = "requires_human_review" in src
    print(f"  {PASS if ok6b else FAIL} process_cheque returns requires_human_review flag")
    results.append(ok6b)

except Exception as e:
    print(f"  {FAIL} OCR calibration check failed: {e}")
    results.extend([False] * 2)

# -------------------------------------------------------------------
# Final Summary
# -------------------------------------------------------------------
print("\n" + "="*50)
passed = sum(1 for r in results if r)
total = len(results)
pct = int(passed / total * 100) if total else 0

print(f"\nPhase 2 Verification: {passed}/{total} checks passed ({pct}%)")

if passed == total:
    print("\nAll Phase 2 components verified. Ready to begin evaluation runs.")
else:
    failed_indices = [i+1 for i, r in enumerate(results) if not r]
    print(f"\nFailed checks at indices: {failed_indices}")
    sys.exit(1)
