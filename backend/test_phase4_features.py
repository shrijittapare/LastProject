"""
Phase 4 — Audit & Auth Layer Verification Test Suite
ChequeShield CTS-2010 Research Prototype

Tests:
1. JWT Token Issuance, Decoding & Expiration
2. RBAC Role Enforcement (Teller, Supervisor, Auditor, Admin)
3. Verified Reviewer Identity (reviewer_id_jwt extracted from token, preventing spoofing)
4. Cryptographic Hash Chain Immutability & Tamper Detection
5. HTTP Endpoint Protection with FastAPI TestClient

Run: python test_phase4_features.py
"""

import sys
import os
import json
import hashlib
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

PASS = "[PASS]"
FAIL = "[FAIL]"
results = []

print("\n" + "="*60)
print("=== Phase 4 — Audit & Auth Layer Test Suite ===")
print("="*60 + "\n")

# -------------------------------------------------------------------
# 1. JWT Issuance & Verification Tests
# -------------------------------------------------------------------
print("1. JWT Issuance & Decoding")
try:
    from app.utils.auth import (
        create_access_token,
        decode_access_token,
        require_role,
        get_current_user,
        ROLE_TELLER,
        ROLE_SUPERVISOR,
        ROLE_AUDITOR,
        ROLE_ADMIN,
        DEMO_USERS
    )
    from fastapi import HTTPException

    # Test valid token creation
    payload = {"sub": "usr_teller_001", "role": ROLE_TELLER, "name": "Alice Teller"}
    token = create_access_token(payload, expires_delta=timedelta(minutes=30))
    decoded = decode_access_token(token)

    ok1a = decoded["sub"] == "usr_teller_001" and decoded["role"] == ROLE_TELLER
    print(f"  {PASS if ok1a else FAIL} Token issuance & decode: sub={decoded.get('sub')}, role={decoded.get('role')}")
    results.append(ok1a)

    # Test expired token rejection
    expired_token = create_access_token(payload, expires_delta=timedelta(seconds=-10))
    try:
        decode_access_token(expired_token)
        ok1b = False
    except HTTPException as e:
        ok1b = (e.status_code == 401)
    print(f"  {PASS if ok1b else FAIL} Expired token rejection: status_code=401")
    results.append(ok1b)

    # Test tampered token rejection
    tampered_token = token[:-5] + "AAAAA"
    try:
        decode_access_token(tampered_token)
        ok1c = False
    except HTTPException as e:
        ok1c = (e.status_code == 401)
    print(f"  {PASS if ok1c else FAIL} Tampered signature rejection: status_code=401")
    results.append(ok1c)

except Exception as e:
    print(f"  {FAIL} JWT test error: {e}")
    results.append(False)


# -------------------------------------------------------------------
# 2. RBAC Role Checker Unit Tests
# -------------------------------------------------------------------
print("\n2. RBAC Role Hierarchy Enforcement")
try:
    teller_user = {"sub": "usr_teller_001", "role": ROLE_TELLER, "name": "Alice Teller"}
    supervisor_user = {"sub": "usr_super_002", "role": ROLE_SUPERVISOR, "name": "Bob Supervisor"}
    auditor_user = {"sub": "usr_audit_003", "role": ROLE_AUDITOR, "name": "Carol Auditor"}
    admin_user = {"sub": "usr_admin_000", "role": ROLE_ADMIN, "name": "Clearing House Admin"}

    # Teller permission check on teller route
    teller_checker = require_role(ROLE_TELLER, ROLE_SUPERVISOR)
    res_teller = teller_checker(user=teller_user)
    ok2a = (res_teller["sub"] == teller_user["sub"])
    print(f"  {PASS if ok2a else FAIL} Teller access to intake/analyze: Allowed")
    results.append(ok2a)

    # Teller attempt on supervisor-only review-decision route -> must raise 403
    supervisor_checker = require_role(ROLE_SUPERVISOR, ROLE_AUDITOR)
    try:
        supervisor_checker(user=teller_user)
        ok2b = False
    except HTTPException as e:
        ok2b = (e.status_code == 403)
    print(f"  {PASS if ok2b else FAIL} Teller attempt on review-decision: 403 Forbidden")
    results.append(ok2b)

    # Supervisor access on supervisor route
    res_super = supervisor_checker(user=supervisor_user)
    ok2c = (res_super["sub"] == supervisor_user["sub"])
    print(f"  {PASS if ok2c else FAIL} Supervisor access to review-decision: Allowed")
    results.append(ok2c)

    # Auditor access on verify-chain route
    auditor_checker = require_role(ROLE_AUDITOR)
    res_audit = auditor_checker(user=auditor_user)
    ok2d = (res_audit["sub"] == auditor_user["sub"])
    print(f"  {PASS if ok2d else FAIL} Auditor access to cryptographic verification: Allowed")
    results.append(ok2d)

    # Admin superuser bypass check on any restricted route
    res_admin = auditor_checker(user=admin_user)
    ok2e = (res_admin["sub"] == admin_user["sub"])
    print(f"  {PASS if ok2e else FAIL} Admin superuser access on restricted route: Allowed")
    results.append(ok2e)

except Exception as e:
    print(f"  {FAIL} RBAC test error: {e}")
    results.append(False)


# -------------------------------------------------------------------
# 3. Cryptographic Hash Chain Immutability & Tamper Detection
# -------------------------------------------------------------------
print("\n3. Cryptographic Hash Chain & Tamper Detection")
try:
    from app.models.database import SessionLocal
    from app.services.audit_chain_service import AuditChainService
    from app.models.cheque import AuditHashChain as AuditHashChainModel

    db = SessionLocal()
    try:
        # Create unique test entries
        test_run_id = f"test_run_{datetime.utcnow().timestamp()}"
        block1 = AuditChainService.append_entry(
            db=db,
            action="cheque_presented",
            user_id="usr_teller_001",
            details={"cheque_id": 99901, "test_run": test_run_id}
        )
        block2 = AuditChainService.append_entry(
            db=db,
            action="fraud_analyzed",
            user_id="system",
            details={"cheque_id": 99901, "score": 12.5, "test_run": test_run_id}
        )
        block3 = AuditChainService.append_entry(
            db=db,
            action="manual_review_decision",
            user_id="usr_super_002",
            details={"cheque_id": 99901, "decision": "APPROVE", "test_run": test_run_id}
        )

        # 3a. Chain links verify correctly
        ok3a = (block2.prev_hash == block1.block_hash) and (block3.prev_hash == block2.block_hash)
        print(f"  {PASS if ok3a else FAIL} Hash Chain block linkage: block2.prev == block1.hash, block3.prev == block2.hash")
        results.append(ok3a)

        # 3b. Verify chain integrity on clean database
        integrity = AuditChainService.verify_chain_integrity(db)
        ok3b = (integrity["is_valid"] is True) and (integrity["total_blocks"] >= 3)
        print(f"  {PASS if ok3b else FAIL} Clean Chain Integrity: is_valid=True ({integrity['total_blocks']} blocks)")
        results.append(ok3b)

        # 3c. Deliberate Tampering Attack Simulation: Modify block payload
        original_payload = block2.payload
        block2.payload = json.dumps({"cheque_id": 99901, "score": 0.0, "tampered": True})
        db.commit()

        tampered_integrity = AuditChainService.verify_chain_integrity(db)
        ok3c = (tampered_integrity["is_valid"] is False) and (len(tampered_integrity["corrupted_blocks"]) > 0)
        print(f"  {PASS if ok3c else FAIL} Tamper Detection (Payload mutation): is_valid=False (Detected corruption in block #{tampered_integrity['corrupted_blocks'][0]['id']})")
        results.append(ok3c)

        # Restore original payload
        block2.payload = original_payload
        db.commit()

        restored_integrity = AuditChainService.verify_chain_integrity(db)
        ok3d = (restored_integrity["is_valid"] is True)
        print(f"  {PASS if ok3d else FAIL} Post-restoration verification: is_valid=True")
        results.append(ok3d)

    finally:
        db.close()

except Exception as e:
    print(f"  {FAIL} Hash chain test error: {e}")
    results.append(False)


# -------------------------------------------------------------------
# 4. HTTP API Endpoints RBAC & JWT Reviewer Extraction Tests
# -------------------------------------------------------------------
print("\n4. HTTP API Endpoints & Reviewer Identity Protection")
import asyncio

async def run_http_tests():
    try:
        import httpx
        from app.main import app
        from app.models.cheque import Cheque as ChequeModel, FraudAnalysis as FraudAnalysisModel

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

            # 4a. Authenticate via /api/auth/token
            login_resp = await client.post("/api/auth/token", json={
                "username": "supervisor_bob",
                "password": "password123"
            })
            ok4a = (login_resp.status_code == 200) and ("access_token" in login_resp.json())
            token_super = login_resp.json().get("access_token")
            print(f"  {PASS if ok4a else FAIL} POST /api/auth/token (Supervisor): status={login_resp.status_code}")
            results.append(ok4a)

            # 4b. Authenticate with bad credentials
            bad_login = await client.post("/api/auth/token", json={
                "username": "supervisor_bob",
                "password": "wrong_password"
            })
            ok4b = (bad_login.status_code == 401)
            print(f"  {PASS if ok4b else FAIL} POST /api/auth/token (Bad password): status=401 Unauthorized")
            results.append(ok4b)

            # 4c. Quick Demo Token for Auditor
            auditor_token_resp = await client.post("/api/auth/demo-token?role=auditor")
            ok4c = (auditor_token_resp.status_code == 200) and (auditor_token_resp.json().get("role") == "auditor")
            token_audit = auditor_token_resp.json().get("access_token")
            print(f"  {PASS if ok4c else FAIL} POST /api/auth/demo-token (Auditor): status=200, role=auditor")
            results.append(ok4c)

            # 4d. Profile endpoint /api/auth/me
            me_resp = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_super}"})
            ok4d = (me_resp.status_code == 200) and (me_resp.json().get("user_id") == "usr_super_002")
            print(f"  {PASS if ok4d else FAIL} GET /api/auth/me: user_id={me_resp.json().get('user_id')}, role={me_resp.json().get('role')}")
            results.append(ok4d)

            # 4e. RBAC Protected /api/audit-logs/verify-chain:
            # - Without token -> 401
            chain_no_auth = await client.get("/api/audit-logs/verify-chain")
            ok4e = (chain_no_auth.status_code == 401)
            print(f"  {PASS if ok4e else FAIL} GET /api/audit-logs/verify-chain (No Token): status=401")
            results.append(ok4e)

            # - With Teller token -> 403
            teller_token_resp = await client.post("/api/auth/demo-token?role=teller")
            token_teller = teller_token_resp.json().get("access_token")
            chain_teller = await client.get("/api/audit-logs/verify-chain", headers={"Authorization": f"Bearer {token_teller}"})
            ok4f = (chain_teller.status_code == 403)
            print(f"  {PASS if ok4f else FAIL} GET /api/audit-logs/verify-chain (Teller token): status=403 Forbidden")
            results.append(ok4f)

            # - With Auditor token -> 200
            chain_auditor = await client.get("/api/audit-logs/verify-chain", headers={"Authorization": f"Bearer {token_audit}"})
            ok4g = (chain_auditor.status_code == 200) and ("is_valid" in chain_auditor.json())
            print(f"  {PASS if ok4g else FAIL} GET /api/audit-logs/verify-chain (Auditor token): status=200 (is_valid={chain_auditor.json().get('is_valid')})")
            results.append(ok4g)

            # 4h. Review Decision & Reviewer Identity Extraction (Gap 8)
            # Create a test cheque in the DB to review
            db = SessionLocal()
            try:
                test_cheque = ChequeModel(
                    filename="phase4_test_cheque.jpg",
                    file_path="uploads/test.jpg",
                    status="completed",
                    amount_figures=50000.0,
                    payee="Apex Logistics"
                )
                db.add(test_cheque)
                db.commit()
                db.refresh(test_cheque)

                test_analysis = FraudAnalysisModel(
                    cheque_id=test_cheque.id,
                    fraud_score=45.0,
                    risk_level="medium",
                    decision="flag"
                )
                db.add(test_analysis)
                db.commit()
                ch_id = test_cheque.id

                # Teller attempts review-decision -> 403
                rev_teller = await client.post(
                    f"/api/cheques/{ch_id}/review-decision",
                    headers={"Authorization": f"Bearer {token_teller}"},
                    json={"decision": "approve", "reason": "Attempt by teller"}
                )
                ok4h = (rev_teller.status_code == 403)
                print(f"  {PASS if ok4h else FAIL} POST /api/cheques/{ch_id}/review-decision (Teller): status=403 Forbidden")
                results.append(ok4h)

                # Supervisor submits review decision with spoofed reviewer_id in payload:
                # Expected: Endpoint ignores spoofed 'attacker_id' in body and records verified token sub 'usr_super_002'
                rev_super = await client.post(
                    f"/api/cheques/{ch_id}/review-decision",
                    headers={"Authorization": f"Bearer {token_super}"},
                    json={
                        "decision": "approve",
                        "reason": "Supervisor verified legitimate vendor payment",
                        "reviewer_id": "spoofed_attacker_id",
                        "corrected_fields": {"payee": "Apex Logistics Ltd"}
                    }
                )
                ok4i = (rev_super.status_code == 200)
                print(f"  {PASS if ok4i else FAIL} POST /api/cheques/{ch_id}/review-decision (Supervisor): status=200")
                results.append(ok4i)

                # Verify in database that reviewer_id_jwt was set from JWT claims using fresh session
                db.close()
                db_verify = SessionLocal()
                try:
                    updated_fa = db_verify.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == ch_id).first()
                    verified_reviewer = updated_fa.reviewer_id_jwt if updated_fa else None
                    ok4j = (verified_reviewer == "usr_super_002")
                    print(f"  {PASS if ok4j else FAIL} Verified Reviewer Extraction: reviewer_id_jwt='{verified_reviewer}' (Spoofed 'spoofed_attacker_id' prevented)")
                    results.append(ok4j)
                finally:
                    db_verify.close()
            finally:
                pass
                db.close()

    except Exception as e:
        print(f"  {FAIL} HTTP test error: {e}")
        results.append(False)

asyncio.run(run_http_tests())


# -------------------------------------------------------------------
# Final Summary
# -------------------------------------------------------------------
print("\n" + "="*60)
passed = sum(results)
total = len(results)
print(f"PHASE 4 TEST SUMMARY: {passed}/{total} Passed")
if passed == total:
    print("[SUCCESS] ALL PHASE 4 AUDIT & AUTH LAYER FEATURES VERIFIED!")
else:
    print(f"[WARNING] {total - passed} test(s) failed.")
print("="*60 + "\n")
