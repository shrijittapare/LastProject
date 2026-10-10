import os
import sys

# Ensure UTF-8 output encoding for terminals
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from app.models.database import SessionLocal
from app.services.quality_gate_service import QualityGateService
from app.services.micr_service import MICRService
from app.services.positive_pay_service import PositivePayService
from app.services.audit_chain_service import AuditChainService

def test_quality_gate():
    print("=== Testing QualityGateService ===")
    sample_path = os.path.abspath("../Samples/Raw-scanned-image-of-a-sample-cheque.jpg")
    if not os.path.exists(sample_path):
        sample_path = os.path.abspath("Samples/Raw-scanned-image-of-a-sample-cheque.jpg")

    result = QualityGateService.assess_quality(sample_path)
    print(f"Sample: {os.path.basename(sample_path)}")
    print(f"  DPI: {result['dpi']}")
    print(f"  Blur score: {result['blur_score']}")
    print(f"  Contrast score: {result['contrast_score']}")
    print(f"  Quality passed: {result['quality_passed']}")
    print(f"  Composite score: {result['composite_score']}/100")
    print(f"  Image format: {result['image_format']}")
    assert "composite_score" in result
    print("  [PASS] QualityGateService verified.\n")

def test_micr_luhn():
    print("=== Testing MICR Luhn Checksum ===")
    micr_service = MICRService()
    
    # Standard Luhn test vectors
    # E.g. "79927398713" is valid Luhn mod-10
    valid_luhn = "79927398713"
    invalid_luhn = "79927398714"
    assert micr_service._luhn_check(valid_luhn) is True, "Expected valid Luhn"
    assert micr_service._luhn_check(invalid_luhn) is False, "Expected invalid Luhn"
    
    # Test through parse_micr_from_text
    parsed = micr_service.parse_micr_from_text("c123456c 400002001a 1234567890c 10")
    assert "checksum_valid" in parsed
    print(f"  Luhn check on {valid_luhn}: {micr_service._luhn_check(valid_luhn)}")
    print(f"  Luhn check on {invalid_luhn}: {micr_service._luhn_check(invalid_luhn)}")
    print(f"  Parsed MICR checksum result: {parsed.get('checksum_valid')}")
    print("  [PASS] MICR Luhn checksum verified.\n")

def test_positive_pay():
    print("=== Testing PositivePayService ===")
    db = SessionLocal()
    try:
        ac = "TEST_AC_9988"
        ch = "001234"
        payee = "Sharma Enterprises"
        amount = 75000.00
        date_str = "15-08-2024"

        # 1. Pre-register
        reg = PositivePayService.register_cheque(
            db=db,
            account_number=ac,
            cheque_number=ch,
            registered_payee=payee,
            registered_amount=amount,
            registered_date=date_str
        )
        print(f"  Registered: A/C {reg.account_number}, Cheque #{reg.cheque_number}, Rs. {reg.registered_amount}")

        # 2. Matching presentation
        match_res = PositivePayService.verify_presented_cheque(
            db=db,
            account_number=ac,
            cheque_number=ch,
            presented_payee="Sharma Enterprises Ltd",
            presented_amount=75000.00,
            presented_date="15-08-2024"
        )
        print(f"  Match Test: status={match_res['status']}, penalty={match_res['fraud_penalty']}")
        assert match_res["is_matched"] is True

        # 3. Altered amount presentation (Fraud attempt)
        mismatch_res = PositivePayService.verify_presented_cheque(
            db=db,
            account_number=ac,
            cheque_number=ch,
            presented_payee="Sharma Enterprises Ltd",
            presented_amount=95000.00,  # Altered!
            presented_date="15-08-2024"
        )
        print(f"  Mismatch Test: status={mismatch_res['status']}, penalty={mismatch_res['fraud_penalty']}")
        assert mismatch_res["is_matched"] is False
        assert mismatch_res["fraud_penalty"] > 0
        print(f"  Discrepancy: {mismatch_res['mismatches']}")
        print("  [PASS] PositivePayService verified.\n")
    finally:
        db.close()

def test_audit_hash_chain():
    print("=== Testing AuditChainService ===")
    db = SessionLocal()
    try:
        # Append two blocks
        b1 = AuditChainService.append_entry(
            db=db,
            action="test_block_1",
            user_id="test_runner",
            details={"event": "initial_scan"}
        )
        b2 = AuditChainService.append_entry(
            db=db,
            action="test_block_2",
            user_id="test_runner",
            details={"event": "decision_logged"}
        )
        print(f"  Block 1 hash: {b1.block_hash[:16]}... (prev: {b1.prev_hash[:16]}...)")
        print(f"  Block 2 hash: {b2.block_hash[:16]}... (prev: {b2.prev_hash[:16]}...)")

        # Verify chain integrity
        check = AuditChainService.verify_chain_integrity(db)
        print(f"  Integrity Check: {check['message']} (Total: {check['total_blocks']})")
        assert check["is_valid"] is True
        print("  [PASS] AuditChainService verified.\n")
    finally:
        db.close()

def test_drift_monitor():
    print("=== Testing DriftMonitorService ===")
    from app.services.drift_monitor_service import DriftMonitorService
    from app.models.cheque import Cheque
    db = SessionLocal()
    try:
        # Create a mock cheque if needed or get existing
        cheque = db.query(Cheque).first()
        ch_id = cheque.id if cheque else 1

        # Record test agreements and overrides
        DriftMonitorService.record_feedback(
            db=db,
            cheque_id=ch_id,
            model_decision="approve",
            model_score=15.0,
            auditor_decision="approve",
            auditor_id="test_auditor_1"
        )
        DriftMonitorService.record_feedback(
            db=db,
            cheque_id=ch_id,
            model_decision="approve",
            model_score=25.0,
            auditor_decision="reject",  # Override!
            auditor_id="test_auditor_2"
        )

        metrics = DriftMonitorService.compute_metrics(db, days=1)
        print(f"  Drift Metrics computed: total={metrics['total_reviewed']}, overrides={metrics['override_count']}")
        print(f"  Override Rate: {metrics['override_rate']*100:.1f}%, Drift Alert: {metrics['drift_alert']}")
        print(f"  Drift Message: {metrics['drift_message']}")
        assert metrics["total_reviewed"] >= 2
        assert "override_rate" in metrics

        log_entries = DriftMonitorService.get_feedback_log(db, days=1, limit=5)
        print(f"  Retrieved {len(log_entries)} feedback log entries.")
        print("  [PASS] DriftMonitorService verified.\n")
    finally:
        db.close()

if __name__ == "__main__":
    test_quality_gate()
    test_micr_luhn()
    test_positive_pay()
    test_audit_hash_chain()
    test_drift_monitor()
    print("ALL RESEARCH NOVELTY & CTS-2010 FEATURES PASSED TESTS SUCCESSFULLY!")

