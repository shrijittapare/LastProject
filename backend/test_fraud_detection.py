import sys
import os
import numpy as np
import cv2

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.amount_validator import AmountValidator
from app.services.micr_service import MICRService
from app.services.signature_service import SignatureService
from app.services.forensics_service import ForensicsService
from app.services.fraud_service import FraudService

def test_amount_validator():
    print("\n--- 1. Testing AmountValidator (NLP Words vs Figures) ---")

    # Test 1: Indian Numbering System
    text_indian = "Rupees Five Lakh Twenty Thousand Five Hundred and Fifty Only"
    val1 = AmountValidator.words_to_number(text_indian)
    print(f"Input Words: '{text_indian}' -> Parsed: {val1}")
    assert val1 == 520550.0, f"Expected 520550.0, got {val1}"

    # Test 2: Western Numbering System
    text_western = "One Million Two Hundred Thousand Dollars Only"
    val2 = AmountValidator.words_to_number(text_western)
    print(f"Input Words: '{text_western}' -> Parsed: {val2}")
    assert val2 == 1200000.0, f"Expected 1200000.0, got {val2}"

    # Test 3: Fuzzy OCR Typos Handling (thousend, hunderd, lacs)
    text_typos = "Rupees Three Lacs Fifty Thousend Two Hunderd Only"
    val3 = AmountValidator.words_to_number(text_typos)
    print(f"Input with Typos: '{text_typos}' -> Parsed: {val3}")
    assert val3 == 350200.0, f"Expected 350200.0, got {val3}"

    # Test 4: Concatenated Words Handling (fiftythousand)
    text_concat = "Rupees FiftyThousand and Fifty Paise"
    val4 = AmountValidator.words_to_number(text_concat)
    print(f"Input with Concat & Paise: '{text_concat}' -> Parsed: {val4}")
    assert val4 == 50000.50, f"Expected 50000.50, got {val4}"

    # Test 5: Consistency Match
    res_match = AmountValidator.validate_amount_consistency("5,20,550.00", text_indian)
    print(f"Match Check: is_matched={res_match['is_matched']}, status={res_match['status']}")
    assert res_match["is_matched"] is True

    # Test 6: Mismatch Fraud Case
    res_mismatch = AmountValidator.validate_amount_consistency("52,00,000.00", text_indian)
    print(f"Mismatch Check: is_matched={res_mismatch['is_matched']}, penalty={res_mismatch['fraud_penalty']}")
    assert res_mismatch["is_matched"] is False
    assert res_mismatch["fraud_penalty"] >= 30.0

    print("[OK] AmountValidator tests passed successfully!")

def test_micr_service():
    print("\n--- 2. Testing MICRService (CTS-2010 Parsing & Resolution) ---")
    micr_service = MICRService()

    # Test standard CTS-2010 MICR band line
    sample_micr = "c000123c 400024012: 0123456789c 10"
    res = micr_service.parse_micr_from_text(sample_micr)
    print(f"Raw MICR: '{sample_micr}'")
    print(f"Parsed: ChequeNo={res['cheque_number']}, MICR={res['micr_code']}, City={res['city_name']} ({res['city_code']}), Bank={res['bank_name']} ({res['bank_code']}), Txn={res['transaction_code']}")

    assert res["is_valid"] is True
    assert res["cheque_number"] == "000123"
    assert res["micr_code"] == "400024012"
    assert res["city_code"] == "400"
    assert res["city_name"] == "Mumbai"
    assert res["bank_code"] == "024"
    assert res["bank_name"] == "Punjab National Bank"
    assert res["transaction_code"] == "10"

    print("[OK] MICRService tests passed successfully!")

def test_forensics_service():
    print("\n--- 3. Testing ForensicsService (pHash, Duplicates, ELA, Deskew) ---")

    # Create synthetic test cheque image (white canvas with some text/signatures)
    img1 = np.ones((400, 800, 3), dtype=np.uint8) * 255
    cv2.putText(img1, "PAY John Doe", (50, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    cv2.putText(img1, "Rs. 50,000/-", (600, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    cv2.putText(img1, "000123 400024012 1234567890 10", (150, 360), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)

    # Compute pHash & dHash
    phash1 = ForensicsService.compute_phash(img1)
    dhash1 = ForensicsService.compute_dhash(img1)
    print(f"Image 1 pHash: {phash1}")
    print(f"Image 1 dHash: {dhash1}")
    assert len(phash1) == 64

    # Create identical copy with slight compression
    img2 = img1.copy()
    cv2.circle(img2, (700, 300), 5, (0, 0, 0), -1) # subtle dot
    phash2 = ForensicsService.compute_phash(img2)
    dist = ForensicsService.hamming_distance(phash1, phash2)
    print(f"Hamming distance between near-duplicate images: {dist}")
    assert dist <= 4, f"Expected near duplicate distance <= 4, got {dist}"

    # Ink discrepancy
    ink_res = ForensicsService.detect_ink_discrepancy(img1)
    print(f"Ink Consistency check: {ink_res}")

    print("[OK] ForensicsService tests passed successfully!")

def test_signature_service():
    print("\n--- 4. Testing SignatureService ---")
    sig_service = SignatureService()

    # Create 2 synthetic signature crops
    sig1 = np.ones((100, 200, 3), dtype=np.uint8) * 255
    cv2.line(sig1, (20, 50), (180, 50), (0, 0, 0), 3)
    cv2.circle(sig1, (100, 50), 30, (0, 0, 0), 2)

    # Identical signature
    sig2 = sig1.copy()

    # Different forged signature
    sig3 = np.ones((100, 200, 3), dtype=np.uint8) * 255
    cv2.rectangle(sig3, (30, 20), (170, 80), (0, 0, 0), 2)

    # Verify identical signatures
    match_res = sig_service.verify_signatures(sig1, sig2)
    print(f"Identical Signature Verification: Score={match_res['similarity_score']}, Decision={match_res['decision']}")
    assert match_res["decision"] == "match"
    assert match_res["similarity_score"] >= 0.80

    # Verify mismatched signatures
    mismatch_res = sig_service.verify_signatures(sig1, sig3)
    print(f"Mismatched Signature Verification: Score={mismatch_res['similarity_score']}, Decision={mismatch_res['decision']}")
    assert mismatch_res["decision"] in ["mismatch", "suspicious"]
    assert mismatch_res["similarity_score"] < match_res["similarity_score"]

    print("[OK] SignatureService tests passed successfully!")

def test_fraud_service_integration():
    print("\n--- 5. Testing Unified FraudService Integration ---")
    fraud_service = FraudService()

    # Mock clean OCR result
    clean_ocr = {
        "text": "pay to the order of Rahul Sharma rupees fifty thousand only rs 50,000 000123 400024012 1234567890 10",
        "confidence": 0.95,
        "extracted_fields": {
            "payee": "Rahul Sharma",
            "date": "15/08/2026",
            "amount": "50,000",
            "amount_figures": "50,000",
            "amount_words": "fifty thousand",
            "account_number": "1234567890",
            "micr_raw": "000123 400024012 1234567890 10"
        }
    }

    # Save a temporary test image
    test_img_path = "test_cheque_temp.jpg"
    test_img = np.ones((400, 800, 3), dtype=np.uint8) * 255
    cv2.putText(test_img, "PAY Rahul Sharma", (50, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    cv2.putText(test_img, "Rupees Fifty Thousand Only", (50, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    cv2.putText(test_img, "50000", (600, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    cv2.putText(test_img, "000123 400024012 1234567890 10", (100, 360), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    # Add signature stroke
    cv2.line(test_img, (550, 280), (700, 260), (0, 0, 0), 3)
    cv2.imwrite(test_img_path, test_img)

    try:
        fraud_result = fraud_service.analyze_fraud(
            ocr_result=clean_ocr,
            image_path=test_img_path
        )
        print(f"Fraud Analysis Result: Score={fraud_result['score']}, Risk={fraud_result['risk_level']}, Decision={fraud_result['decision']}")
        assert fraud_result["score"] < 50.0

        # Now test forged altered amount
        forged_ocr = {
            "text": "pay Rahul Sharma rupees fifty thousand only rs 500,000 000123 400024012 1234567890 10",
            "confidence": 0.90,
            "extracted_fields": {
                "payee": "Rahul Sharma",
                "date": "15/08/2026",
                "amount": "500,000",
                "amount_figures": "500,000",
                "amount_words": "fifty thousand",
                "account_number": "1234567890",
                "micr_raw": "000123 400024012 1234567890 10"
            }
        }
        forged_result = fraud_service.analyze_fraud(
            ocr_result=forged_ocr,
            image_path=test_img_path
        )
        print(f"Forged Amount Result: Score={forged_result['score']}, Risk={forged_result['risk_level']}, Decision={forged_result['decision']}")
        assert forged_result["score"] > fraud_result["score"]
        assert any(r["type"] == "amount_discrepancy" for r in eval(forged_result["suspicious_regions"]))

        print("[OK] FraudService integration tests passed successfully!")
    finally:
        if os.path.exists(test_img_path):
            os.remove(test_img_path)

if __name__ == "__main__":
    test_amount_validator()
    test_micr_service()
    test_forensics_service()
    test_signature_service()
    test_fraud_service_integration()
    print("\n========================================================")
    print("ALL CHEQUE FRAUD DETECTION ENGINE TESTS PASSED!")
    print("========================================================")
