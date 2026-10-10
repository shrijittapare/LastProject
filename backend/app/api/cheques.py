from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import os
import cv2
import json
import hashlib
from pathlib import Path
from datetime import datetime

from ..models.database import get_db
from ..models.cheque import (
    Cheque as ChequeModel,
    OCRResult as OCRResultModel,
    FraudAnalysis as FraudAnalysisModel,
    SpecimenSignature as SpecimenModel,
    AuditLog as AuditLogModel,
    Customer as CustomerModel,
    PositivePay as PositivePayModel,
    AuditHashChain as AuditHashChainModel
)
from ..models.schemas import (
    ChequeCreate,
    Cheque as ChequeSchema,
    OCRResultCreate,
    FraudAnalysisCreate,
    SpecimenSignatureCreate,
    SpecimenSignature as SpecimenSchema,
    AuditLogCreate,
    PositivePayCreate,
    PositivePay as PositivePaySchema
)
from ..services.ocr_service import OCRService
from ..services.fraud_service import FraudService
from ..services.forensics_service import ForensicsService
from ..services.quality_gate_service import QualityGateService
from ..services.positive_pay_service import PositivePayService
from ..services.audit_chain_service import AuditChainService
from ..services.graph_risk_service import GraphRiskService
from ..utils.storage import StorageService
from ..utils.auth import (
    require_role,
    ROLE_TELLER,
    ROLE_SUPERVISOR,
    ROLE_AUDITOR
)
from ..services.drift_monitor_service import DriftMonitorService
import re

router = APIRouter(prefix="/api/cheques", tags=["cheques"])

def run_analysis_pipeline(cheque_id: int, db_session_factory, triggered_by_user_id: str = "system"):
    """
    Background worker task to execute CTS-2010 Quality Gate, OCR, Positive Pay cross-check,
    and multi-modal fraud detection.
    """
    db = db_session_factory()
    try:
        cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
        if not cheque:
            return

        cheque.status = "processing"
        db.commit()

        # -------------------------------------------------------------
        # Step 0: CTS-2010 Image Quality Gate Check
        # ------------------------------------------------------------------
        # Routes images below CTS-2010 minimums directly to 'quality_rejected'
        # status so the OCR pipeline is never run on degraded inputs.
        # The composite_score (0-100) is stored in FraudAnalysis.image_quality_score
        # and fed as 'blur_score' into the XGBoost feature vector.
        # ------------------------------------------------------------------
        quality = QualityGateService.assess_quality(cheque.file_path)
        cheque.image_dpi = quality.get("dpi")
        cheque.blur_score = quality.get("blur_score")
        cheque.contrast_score = quality.get("contrast_score")
        cheque.image_format = quality.get("image_format")
        quality_passed = quality.get("quality_passed", True)
        cheque.quality_gate_passed = quality_passed

        if not quality_passed:
            cheque.status = "quality_rejected"
            db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).delete()
            db_fraud = FraudAnalysisModel(
                cheque_id=cheque_id,
                fraud_score=90.0,
                risk_level="high",
                decision="reject",
                image_quality_score=quality.get("composite_score", 0.0),
                positive_pay_status="not_registered",
                suspicious_regions=json.dumps([{
                    "type": "quality_gate_failure",
                    "description": f"CTS-2010 Quality Gate Rejected: {quality.get('rejection_reason')}",
                    "severity": "high"
                }]),
                forensic_details=json.dumps({"quality_gate": quality})
            )
            db.add(db_fraud)
            audit_log = AuditLogModel(
                action="quality_gate_rejected",
                details=f"Cheque #{cheque_id} rejected by CTS-2010 Quality Gate: {quality.get('rejection_reason')}"
            )
            db.add(audit_log)
            db.commit()
            AuditChainService.append_entry(
                db=db,
                action="quality_gate_rejected",
                user_id=triggered_by_user_id,
                details={"cheque_id": cheque_id, "quality": quality},
                audit_log_id=audit_log.id
            )
            return

        # -------------------------------------------------------------
        # Step 1: Run Dual-Pass OCR
        # -------------------------------------------------------------
        ocr_service = OCRService()
        ocr_result = ocr_service.process_cheque(cheque.file_path)

        # Delete any existing OCR results for this cheque
        db.query(OCRResultModel).filter(OCRResultModel.cheque_id == cheque_id).delete()

        # Combine extracted fields with template & overlay metadata
        extracted = ocr_result.get("extracted_fields", {})
        if "template_key" in ocr_result and "template_key" not in extracted:
            extracted["template_key"] = ocr_result["template_key"]
        if "overlay_metadata" in ocr_result and "overlay_metadata" not in extracted:
            extracted["overlay_metadata"] = ocr_result["overlay_metadata"]

        raw_conf = float(ocr_result.get("confidence", 0.0))
        # Simple post-hoc temperature scaling calibration
        import math
        logit = math.log(max(1e-4, min(1.0 - 1e-4, raw_conf)))
        calibrated_conf = round(1.0 / (1.0 + math.exp(-logit / 1.35)), 4)
        requires_review = (calibrated_conf < 0.65) or quality.get("requires_review", False)

        # Save OCR Result with confidence calibration
        db_ocr = OCRResultModel(
            cheque_id=cheque_id,
            extracted_text=ocr_result["text"],
            confidence=raw_conf,
            bounding_boxes=ocr_result.get("bounding_boxes"),
            extracted_fields=json.dumps(extracted),
            field_confidences=json.dumps(ocr_result.get("field_confidences", {})),
            calibrated_confidence=calibrated_conf,
            requires_human_review=requires_review
        )
        db.add(db_ocr)

        # Extract structured fields
        account_no = extracted.get("account_number")

        # -------------------------------------------------------------
        # Step 2: Check Customer record and Multi-Specimen Signatures (Phase 2)
        # -------------------------------------------------------------
        ref_specimen_paths = []
        customer = None
        if account_no:
            customer = db.query(CustomerModel).filter(CustomerModel.account_number == account_no).first()
            # Retrieve up to 3 enrolled specimens ordered by primary status, quality, and index
            specimens = db.query(SpecimenModel).filter(
                SpecimenModel.account_number == account_no
            ).order_by(
                SpecimenModel.is_primary.desc(),
                SpecimenModel.enrollment_quality.desc(),
                SpecimenModel.specimen_index.asc()
            ).limit(3).all()
            if specimens:
                ref_specimen_paths = [s.specimen_file_path for s in specimens]
            elif customer and customer.signature_path:
                ref_specimen_paths = [customer.signature_path]

        # -------------------------------------------------------------
        # Step 3: Fetch existing perceptual hashes for duplicate check
        # -------------------------------------------------------------
        existing_cheques = db.query(ChequeModel).filter(
            ChequeModel.id != cheque_id,
            ChequeModel.perceptual_hash.isnot(None)
        ).all()
        existing_hashes = [c.perceptual_hash for c in existing_cheques if c.perceptual_hash]

        # -------------------------------------------------------------
        # Step 3.5: RBI Positive Pay Pre-Registration Cross-Verification
        # -------------------------------------------------------------
        pps_cheque_no = extracted.get("cheque_number")
        pps_amount = None
        raw_amt = extracted.get("amount_figures") or extracted.get("amount")
        if raw_amt:
            try:
                clean_amt = re.sub(r'[^\d.]', '', str(raw_amt))
                pps_amount = float(clean_amt) if clean_amt else None
            except Exception:
                pps_amount = None

        pps_res = PositivePayService.verify_presented_cheque(
            db=db,
            account_number=account_no,
            cheque_number=pps_cheque_no,
            presented_payee=extracted.get("payee"),
            presented_amount=pps_amount,
            presented_date=extracted.get("date")
        )

        # -------------------------------------------------------------
        # Step 4: Run Multi-Modal Fraud Analysis (XGBoost + SHAP)
        # -------------------------------------------------------------
        fraud_service = FraudService()
        fraud_result = fraud_service.analyze_fraud(
            ocr_result=ocr_result,
            image_path=cheque.file_path,
            reference_specimen_path=ref_specimen_paths,
            existing_hashes=existing_hashes,
            positive_pay_status=pps_res["status"],
            positive_pay_penalty=pps_res["fraud_penalty"],
            blur_score=cheque.blur_score
        )

        # -------------------------------------------------------------
        # Step 4.5: Graph Risk — Cross-Account Structural Analysis (Phase 3)
        # -------------------------------------------------------------
        graph_service = GraphRiskService()
        graph_risk_score, graph_risk_detail = graph_service.compute_risk(
            account_number=account_no or "UNKNOWN",
            payee=extracted.get("payee") or "UNKNOWN",
            amount=pps_amount or 0.0,
            micr_code=extracted.get("micr_code") or cheque.micr_code,
            cheque_id=cheque_id,
            db=db,
        )

        # Blend graph risk into overall fraud score (Phase 3 contribution: 20% weight)
        base_score = fraud_result["score"]
        blended_score = round(min(100.0, base_score * 0.80 + graph_risk_score * 0.20), 2)
        fraud_result["score"] = blended_score
        fraud_result["graph_risk_score"] = graph_risk_score
        fraud_result["graph_risk_detail"] = graph_risk_detail

        # Re-calibrate risk level after blending
        if blended_score >= 70:
            fraud_result["risk_level"] = "high"
            fraud_result["decision"] = "reject"
        elif blended_score >= 40:
            if fraud_result["risk_level"] == "low":
                fraud_result["risk_level"] = "medium"

        suspicious = fraud_result.get("suspicious_regions") or []
        if isinstance(suspicious, str):
            try:
                suspicious = json.loads(suspicious)
            except Exception:
                suspicious = []

        # Surface graph risk signals as suspicious regions
        graph_signals = graph_risk_detail.get("signals", {})
        if graph_signals.get("velocity_surge", 0) > 0.4:
            suspicious.append({
                "type": "graph_velocity_surge",
                "description": f"Account submitted multiple cheques in {GraphRiskService and '24h'} window (structuring risk)",
                "severity": "high" if graph_signals["velocity_surge"] > 0.7 else "medium"
            })
        if graph_signals.get("hub_centrality", 0) > 0.3:
            suspicious.append({
                "type": "graph_hub_payee",
                "description": "Payee is a high-degree hub node receiving from many accounts (potential mule)",
                "severity": "high" if graph_signals["hub_centrality"] > 0.6 else "medium"
            })
        if graph_signals.get("amount_clustering", 0) > 0.3:
            suspicious.append({
                "type": "graph_amount_clustering",
                "description": "Amount clusters near round-number structuring threshold",
                "severity": "medium"
            })
        if graph_signals.get("micr_spoof", 0) > 0.3:
            suspicious.append({
                "type": "graph_micr_spoof",
                "description": "MICR routing code seen with unusually many distinct payees (possible spoofing)",
                "severity": "high"
            })

        # -------------------------------------------------------------
        # Step 5: Post-Analysis Policy Checks & Region Merging
        # -------------------------------------------------------------
        micr_data = fraud_result.get("micr_data", {})
        cheque_no_detected = micr_data.get("cheque_number") or pps_cheque_no
        amount_detected = (
            fraud_result.get("amount_data", {}).get("amount_figures_parsed")
            or pps_amount
            or raw_amt
        )
        payee_detected = extracted.get("payee")
        date_detected = extracted.get("date")

        if not pps_res["is_matched"]:
            suspicious.append({
                "type": "positive_pay_mismatch",
                "description": pps_res["message"],
                "severity": "high"
            })
            if fraud_result["score"] >= 60.0:
                fraud_result["risk_level"] = "high"
                fraud_result["decision"] = "reject"
        elif pps_res.get("is_high_value") and not pps_res.get("is_registered"):
            suspicious.append({
                "type": "positive_pay_unregistered_high_value",
                "description": pps_res["message"],
                "severity": "medium"
            })

        # Step 6: Check Chequebook Issuance Status
        if customer and not customer.chequebook_issued:
            fraud_result["score"] = max(fraud_result["score"], 85.0)
            fraud_result["risk_level"] = "high"
            fraud_result["decision"] = "reject"
            suspicious.append({
                "type": "chequebook_not_issued",
                "description": f"Customer '{customer.name}' (A/C: {customer.account_number}) has NOT been issued a chequebook by the bank",
                "severity": "high"
            })
        # Step 7: Automated STP Suppression for Low Confidence / Marginal Quality
        # CTS-2010 compliance: If calibrated OCR confidence < 0.65 or quality indicates review needed,
        # suppress automated approval and route to human review queue.
        if requires_review and fraud_result["decision"] == "approve":
            fraud_result["decision"] = "flag"
            if fraud_result["risk_level"] == "low":
                fraud_result["risk_level"] = "medium"
            suspicious.append({
                "type": "low_confidence_review_required",
                "description": f"STP approval suppressed: Low OCR/Quality confidence requires human verification (calibrated_conf={calibrated_conf:.2f})",
                "severity": "medium"
            })

        fraud_result["suspicious_regions"] = json.dumps(suspicious)

        # Update Cheque entity with extracted metadata & policy fields
        cheque.perceptual_hash = fraud_result.get("phash")
        cheque.cheque_number = cheque_no_detected
        cheque.micr_code = micr_data.get("micr_code") or extracted.get("micr_code")
        cheque.account_number = account_no or micr_data.get("account_number")
        cheque.payee = payee_detected
        cheque.amount_words = extracted.get("amount_words")
        cheque.cheque_date = date_detected
        cheque.bank_name = extracted.get("bank_name") or micr_data.get("bank_name")
        cheque.ifsc_code = extracted.get("ifsc_code")

        if amount_detected is not None:
            try:
                cheque.amount_figures = float(amount_detected)
            except (ValueError, TypeError):
                pass

        # Date policy fields
        date_policy = fraud_result.get("date_policy") or {}
        cheque.is_stale = date_policy.get("is_stale", False)
        cheque.is_post_dated = date_policy.get("is_future_dated", False)
        parsed_date_str = date_policy.get("parsed_date")
        if parsed_date_str:
            try:
                cheque.cheque_date_parsed = datetime.strptime(parsed_date_str, "%Y-%m-%d")
            except Exception:
                pass

        # Calculate cryptographic row audit hash
        audit_hash = hashlib.sha256(
            f"{cheque_id}_{cheque.cheque_number}_{fraud_result['score']}_{fraud_result['decision']}_{datetime.utcnow().isoformat()}".encode('utf-8')
        ).hexdigest()

        # Delete any existing fraud analysis
        db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).delete()

        # Save Fraud Analysis with novel research fields
        db_fraud = FraudAnalysisModel(
            cheque_id=cheque_id,
            fraud_score=fraud_result["score"],
            risk_level=fraud_result["risk_level"],
            suspicious_regions=fraud_result.get("suspicious_regions"),
            decision=fraud_result["decision"],
            signature_similarity=fraud_result.get("signature_data", {}).get("similarity_score"),
            ela_score=fraud_result.get("forensic_details", {}).get("ela_tampering_score"),
            forensic_details=json.dumps(fraud_result.get("forensic_details", {})),
            shap_values=fraud_result.get("shap_values"),
            feature_vector=fraud_result.get("feature_vector"),
            positive_pay_status=pps_res["status"],
            positive_pay_penalty=pps_res["fraud_penalty"],
            micr_checksum_valid=fraud_result.get("micr_checksum_valid"),
            date_policy_result=json.dumps(date_policy),
            image_quality_score=quality.get("composite_score", 0.0),
            cross_account_risk=graph_risk_score,
            audit_hash=audit_hash
        )
        db.add(db_fraud)

        cheque.status = "completed"

        # Log completion in mutable log table
        audit_log = AuditLogModel(
            action="analysis_complete",
            details=f"Analysis complete for Cheque #{cheque_id}. Score: {fraud_result['score']}/100 ({fraud_result['decision'].upper()}), PPS: {pps_res['status']}"
        )
        db.add(audit_log)
        db.commit()

        # Append to Cryptographic Tamper-Evident Hash Chain
        AuditChainService.append_entry(
            db=db,
            action="analysis_complete",
            user_id=triggered_by_user_id,
            details={
                "cheque_id": cheque_id,
                "score": fraud_result["score"],
                "decision": fraud_result["decision"],
                "positive_pay_status": pps_res["status"],
                "audit_hash": audit_hash
            },
            audit_log_id=audit_log.id
        )

    except Exception as e:
        db.rollback()
        cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
        if cheque:
            cheque.status = "failed"
            db.commit()

        audit_log = AuditLogModel(
            action="analysis_failed",
            details=f"Analysis failed for Cheque ID: {cheque_id}, Error: {str(e)}"
        )
        db.add(audit_log)
        db.commit()
    finally:
        db.close()


@router.post("/upload", response_model=ChequeSchema)
async def upload_cheque(
    file: UploadFile = File(...),
    auto_analyze: bool = Query(True, description="Automatically run analysis pipeline on upload"),
    user: Dict[str, Any] = Depends(require_role(ROLE_TELLER, ROLE_SUPERVISOR, ROLE_AUDITOR)),
    db: Session = Depends(get_db)
):
    """Upload and register a cheque image with immediate CTS-2010 intake quality assessment"""
    file_path, filename, size_bytes = await StorageService.save_uploaded_file(file)

    # Compute preliminary pHash
    try:
        cv_img = cv2.imread(file_path)
        phash = ForensicsService.compute_phash(cv_img) if cv_img is not None else None
    except Exception:
        phash = None

    # Assess initial CTS-2010 image quality metrics
    try:
        quality = QualityGateService.assess_quality(file_path)
        dpi = quality.get("dpi")
        blur = quality.get("blur_score")
        contrast = quality.get("contrast_score")
        q_pass = quality.get("quality_passed", False)
        fmt = quality.get("image_format")
    except Exception:
        dpi, blur, contrast, q_pass, fmt = None, None, None, False, None

    db_cheque = ChequeModel(
        filename=filename,
        file_path=file_path,
        status="pending",
        perceptual_hash=phash,
        image_dpi=dpi,
        blur_score=blur,
        contrast_score=contrast,
        quality_gate_passed=q_pass,
        image_format=fmt
    )
    db.add(db_cheque)
    db.commit()
    db.refresh(db_cheque)

    # Audit log
    audit_log = AuditLogModel(
        action="upload_cheque",
        user_id=user["sub"],
        details=f"Uploaded cheque: {filename} (ID: {db_cheque.id}, Size: {size_bytes // 1024} KB, Quality: {'PASS' if q_pass else 'REJECT/REVIEW'})"
    )
    db.add(audit_log)
    db.commit()

    # Append to cryptographic hash chain
    AuditChainService.append_entry(
        db=db,
        action="upload_cheque",
        user_id=user["sub"],
        details={
            "cheque_id": db_cheque.id,
            "filename": filename,
            "size_kb": size_bytes // 1024,
            "quality_gate_passed": q_pass
        },
        audit_log_id=audit_log.id
    )

    # Automatically trigger OCR and multi-modal fraud detection on upload
    if auto_analyze:
        from ..models.database import SessionLocal
        run_analysis_pipeline(db_cheque.id, SessionLocal, triggered_by_user_id=user["sub"])
        db.refresh(db_cheque)

    return db_cheque


@router.get("/", response_model=List[ChequeSchema])
async def get_cheques(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get all cheques with optional status filter"""
    query = db.query(ChequeModel)
    if status:
        query = query.filter(ChequeModel.status == status)
    cheques = query.order_by(ChequeModel.upload_date.desc()).offset(skip).limit(limit).all()
    return cheques


@router.get("/graph-risk/summary")
async def get_graph_risk_summary(db: Session = Depends(get_db)):
    """
    **[Research Endpoint]** Returns the live Temporal-Structural Cheque Fraud Graph (TSCFG)
    topology summary for the current 72-hour sliding window.

    Useful for:
    - Visualizing the cross-account risk graph in the research dashboard
    - Validating hub payee detection thresholds
    - Inspecting the graph engine mode (networkx vs. fallback)
    """
    service = GraphRiskService()
    summary = service.get_graph_summary(db)
    return summary

@router.get("/stats")
async def get_cheque_stats(db: Session = Depends(get_db)):
    """Get dashboard stats and metrics"""
    from sqlalchemy import func
    from datetime import timedelta
    try:
        # Total cheques count
        total_cheques = db.query(ChequeModel).count()
        
        # Status counts
        status_results = db.query(ChequeModel.status, func.count(ChequeModel.id)).group_by(ChequeModel.status).all()
        status_counts = {status: count for status, count in status_results}
        for s in ["pending", "processing", "completed", "failed"]:
            if s not in status_counts:
                status_counts[s] = 0
                
        # Risk level counts
        risk_results = db.query(FraudAnalysisModel.risk_level, func.count(FraudAnalysisModel.id))\
            .group_by(FraudAnalysisModel.risk_level).all()
        risk_counts = {risk: count for risk, count in risk_results}
        for r in ["low", "medium", "high"]:
            if r not in risk_counts:
                risk_counts[r] = 0
                
        # Decision counts
        decision_results = db.query(FraudAnalysisModel.decision, func.count(FraudAnalysisModel.id))\
            .group_by(FraudAnalysisModel.decision).all()
        decision_counts = {decision: count for decision, count in decision_results}
        for d in ["approve", "reject", "flag"]:
            if d not in decision_counts:
                decision_counts[d] = 0

        # Total amount processed
        total_amount = db.query(func.sum(ChequeModel.amount_figures)).filter(ChequeModel.status == "completed").scalar() or 0.0
        
        # Total amount flagged
        flagged_amount = db.query(func.sum(ChequeModel.amount_figures))\
            .join(FraudAnalysisModel, ChequeModel.id == FraudAnalysisModel.cheque_id)\
            .filter(
                ChequeModel.status == "completed",
                (FraudAnalysisModel.risk_level.in_(["medium", "high"])) | (FraudAnalysisModel.decision.in_(["reject", "flag"]))
            ).scalar() or 0.0

        # Recent alerts (High Risk / Flagged)
        recent_alerts_query = db.query(ChequeModel, FraudAnalysisModel)\
            .join(FraudAnalysisModel, ChequeModel.id == FraudAnalysisModel.cheque_id)\
            .order_by(FraudAnalysisModel.fraud_score.desc(), ChequeModel.upload_date.desc())\
            .limit(5).all()
            
        recent_alerts = []
        for cheque, fraud in recent_alerts_query:
            recent_alerts.append({
                "id": cheque.id,
                "filename": cheque.filename,
                "status": cheque.status,
                "amount_figures": cheque.amount_figures,
                "upload_date": cheque.upload_date.isoformat() if cheque.upload_date else None,
                "fraud_score": fraud.fraud_score,
                "risk_level": fraud.risk_level,
                "decision": fraud.decision
            })

        # Daily upload counts (last 7 days)
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        daily_cheques = db.query(ChequeModel.upload_date).filter(ChequeModel.upload_date >= seven_days_ago).all()
        
        daily_counts = {}
        for i in range(7):
            day_str = (datetime.utcnow() - timedelta(days=i)).strftime("%Y-%m-%d")
            daily_counts[day_str] = 0
            
        for (upload_date,) in daily_cheques:
            if upload_date:
                day_str = upload_date.strftime("%Y-%m-%d")
                if day_str in daily_counts:
                    daily_counts[day_str] += 1
                    
        daily_stats = [{"date": d, "count": daily_counts[d]} for d in sorted(daily_counts.keys())]

        return {
            "total_cheques": total_cheques,
            "status_counts": status_counts,
            "risk_counts": risk_counts,
            "decision_counts": decision_counts,
            "total_amount_processed": total_amount,
            "total_amount_flagged": flagged_amount,
            "recent_alerts": recent_alerts,
            "daily_stats": daily_stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch dashboard stats: {str(e)}")

@router.get("/{cheque_id}", response_model=dict)
async def get_cheque_details(cheque_id: int, db: Session = Depends(get_db)):
    """Get full cheque details including OCR results, fraud analysis, and forensic metrics"""
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")

    ocr_result = db.query(OCRResultModel).filter(OCRResultModel.cheque_id == cheque_id).first()
    fraud_analysis = db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).first()

    return {
        "cheque": {
            "id": cheque.id,
            "filename": cheque.filename,
            "file_path": cheque.file_path,
            "image_url": StorageService.get_file_url(cheque.file_path),
            "status": cheque.status,
            "cheque_number": cheque.cheque_number,
            "micr_code": cheque.micr_code,
            "account_number": cheque.account_number,
            "payee": cheque.payee,
            "amount_figures": cheque.amount_figures,
            "amount_words": cheque.amount_words,
            "cheque_date": cheque.cheque_date,
            "cheque_date_parsed": cheque.cheque_date_parsed.isoformat() if cheque.cheque_date_parsed else None,
            "is_stale": cheque.is_stale,
            "is_post_dated": cheque.is_post_dated,
            "bank_name": cheque.bank_name,
            "ifsc_code": cheque.ifsc_code,
            "image_dpi": cheque.image_dpi,
            "blur_score": cheque.blur_score,
            "contrast_score": cheque.contrast_score,
            "quality_gate_passed": cheque.quality_gate_passed,
            "image_format": cheque.image_format,
            "upload_date": cheque.upload_date.isoformat() if cheque.upload_date else None
        },
        "ocr_result": {
            "id": ocr_result.id,
            "cheque_id": ocr_result.cheque_id,
            "extracted_text": ocr_result.extracted_text,
            "confidence": ocr_result.confidence,
            "calibrated_confidence": ocr_result.calibrated_confidence,
            "requires_human_review": ocr_result.requires_human_review,
            "field_confidences": json.loads(ocr_result.field_confidences) if ocr_result.field_confidences else {},
            "bounding_boxes": ocr_result.bounding_boxes,
            "extracted_fields": json.loads(ocr_result.extracted_fields) if ocr_result.extracted_fields else {}
        } if ocr_result else None,
        "fraud_analysis": {
            "id": fraud_analysis.id,
            "cheque_id": fraud_analysis.cheque_id,
            "fraud_score": fraud_analysis.fraud_score,
            "risk_level": fraud_analysis.risk_level,
            "suspicious_regions": fraud_analysis.suspicious_regions,
            "decision": fraud_analysis.decision,
            "positive_pay_status": fraud_analysis.positive_pay_status,
            "positive_pay_penalty": fraud_analysis.positive_pay_penalty,
            "micr_checksum_valid": fraud_analysis.micr_checksum_valid,
            "image_quality_score": fraud_analysis.image_quality_score,
            "date_policy_result": json.loads(fraud_analysis.date_policy_result) if fraud_analysis.date_policy_result else {},
            "audit_hash": fraud_analysis.audit_hash,
            "signature_similarity": fraud_analysis.signature_similarity,
            "ela_score": fraud_analysis.ela_score,
            "cross_account_risk": fraud_analysis.cross_account_risk,
            "shap_values": json.loads(fraud_analysis.shap_values) if fraud_analysis.shap_values else None,
            "feature_vector": json.loads(fraud_analysis.feature_vector) if fraud_analysis.feature_vector else None,
            "forensic_details": json.loads(fraud_analysis.forensic_details) if fraud_analysis.forensic_details else {}
        } if fraud_analysis else None
    }


@router.post("/{cheque_id}/analyze")
async def analyze_cheque(
    cheque_id: int,
    background_tasks: BackgroundTasks,
    async_mode: bool = Query(False, description="Run analysis in background"),
    user: Dict[str, Any] = Depends(require_role(ROLE_TELLER, ROLE_SUPERVISOR, ROLE_AUDITOR)),
    db: Session = Depends(get_db)
):
    """Trigger multi-modal fraud analysis for a cheque (synchronous or async)"""
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")

    cheque.status = "processing"
    db.commit()

    from ..models.database import SessionLocal

    if async_mode:
        background_tasks.add_task(run_analysis_pipeline, cheque_id, SessionLocal, triggered_by_user_id=user["sub"])
        return {
            "status": "processing",
            "message": f"Analysis started in background for Cheque ID {cheque_id}",
            "cheque_id": cheque_id
        }

    # Run synchronously
    run_analysis_pipeline(cheque_id, SessionLocal, triggered_by_user_id=user["sub"])
    return await get_cheque_details(cheque_id, db)

@router.post("/{cheque_id}/extract-fields")
async def extract_fields_debug(cheque_id: int, db: Session = Depends(get_db)):
    """
    Debug Endpoint: Run Dual-Pass OCR and field extraction on an existing cheque
    without full fraud scoring, returning structured field details and confidences.
    """
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")

    ocr_service = OCRService()
    ocr_result = ocr_service.process_cheque(cheque.file_path)

    return {
        "cheque_id": cheque_id,
        "filename": cheque.filename,
        "overall_confidence": ocr_result.get("confidence"),
        "skew_angle": ocr_result.get("skew_angle"),
        "full_text": ocr_result.get("text"),
        "extracted_fields": ocr_result.get("extracted_fields"),
    }

@router.post("/extract-direct")
async def extract_fields_direct(file: UploadFile = File(...)):
    """
    Direct Testing Endpoint: Upload an image file and immediately extract and return
    structured cheque fields (payee, date, amounts, ac no, micr, bank, signature)
    without database commitment.
    """
    file_path, filename, _ = await StorageService.save_uploaded_file(file)
    try:
        ocr_service = OCRService()
        ocr_result = ocr_service.process_cheque(file_path)
        return {
            "filename": filename,
            "overall_confidence": ocr_result.get("confidence"),
            "skew_angle": ocr_result.get("skew_angle"),
            "full_text": ocr_result.get("text"),
            "extracted_fields": ocr_result.get("extracted_fields")
        }
    finally:
        # Clean up temporary test file if desired
        pass

# Specimen Signatures Management
@router.post("/specimens", response_model=SpecimenSchema)
async def upload_specimen_signature(
    account_number: str,
    account_holder_name: str,
    specimen_index: int = Query(1, ge=1, le=3, description="Specimen slot 1, 2, or 3"),
    is_primary: bool = Query(True, description="Mark as primary specimen for verification"),
    file: UploadFile = File(...),
    user: Dict[str, Any] = Depends(require_role(ROLE_SUPERVISOR)),
    db: Session = Depends(get_db)
):
    """Upload and register a specimen signature with automatic enrollment sharpness assessment"""
    file_path, filename, _ = await StorageService.save_uploaded_file(
        file, destination_dir=StorageService.SPECIMEN_UPLOAD_DIR
    )

    # Compute enrollment quality
    enrollment_quality = None
    try:
        cv_img = cv2.imread(file_path, cv2.IMREAD_GRAYSCALE)
        if cv_img is not None:
            enrollment_quality = round(float(cv2.Laplacian(cv_img, cv2.CV_64F).var()), 2)
    except Exception:
        enrollment_quality = None

    # If marked as primary, unmark other specimens for this account
    if is_primary:
        db.query(SpecimenModel).filter(SpecimenModel.account_number == account_number.strip()).update({"is_primary": False})
        db.commit()

    specimen = SpecimenModel(
        account_number=account_number.strip(),
        account_holder_name=account_holder_name.strip(),
        specimen_file_path=file_path,
        specimen_index=specimen_index,
        is_primary=is_primary,
        enrollment_quality=enrollment_quality
    )
    db.add(specimen)
    db.commit()
    db.refresh(specimen)

    AuditChainService.append_entry(
        db=db,
        action="specimen_enrolled",
        user_id=user["sub"],
        details={
            "account_number": account_number.strip(),
            "specimen_index": specimen_index,
            "enrollment_quality": enrollment_quality
        }
    )

    return specimen

@router.get("/specimens/{account_number}", response_model=List[SpecimenSchema])
async def get_specimen_signatures(account_number: str, db: Session = Depends(get_db)):
    """Retrieve specimen signatures on file for an account number (supports up to 3 slots)"""
    specimens = db.query(SpecimenModel).filter(
        SpecimenModel.account_number == account_number.strip()
    ).order_by(SpecimenModel.is_primary.desc(), SpecimenModel.specimen_index.asc()).all()
    return specimens

# -------------------------------------------------------------
# RBI Positive Pay System Endpoints
# -------------------------------------------------------------
@router.post("/positive-pay/register", response_model=PositivePaySchema)
async def register_positive_pay(
    payload: PositivePayCreate,
    user: Dict[str, Any] = Depends(require_role(ROLE_TELLER, ROLE_SUPERVISOR, ROLE_AUDITOR)),
    db: Session = Depends(get_db)
):
    """
    Pre-register cheque details into the Positive Pay System (RBI/2020-21/53).
    Mandated for cheques of ₹50,000 and above.
    """
    record = PositivePayService.register_cheque(
        db=db,
        account_number=payload.account_number,
        cheque_number=payload.cheque_number,
        registered_payee=payload.registered_payee,
        registered_amount=payload.registered_amount,
        registered_date=payload.registered_date
    )

    AuditChainService.append_entry(
        db=db,
        action="positive_pay_registered",
        user_id=user["sub"],
        details={
            "account_number": payload.account_number,
            "cheque_number": payload.cheque_number,
            "registered_amount": payload.registered_amount,
            "registered_payee": payload.registered_payee
        }
    )

    return record

@router.get("/positive-pay/{account_number}", response_model=List[PositivePaySchema])
async def list_positive_pay_records(
    account_number: str,
    db: Session = Depends(get_db)
):
    """List all Positive Pay pre-registered cheques for an account"""
    records = db.query(PositivePayModel).filter(
        PositivePayModel.account_number == account_number.strip()
    ).order_by(PositivePayModel.registration_ts.desc()).all()
    return records

@router.get("/positive-pay/{account_number}/{cheque_number}", response_model=Optional[PositivePaySchema])
async def get_positive_pay_record(
    account_number: str,
    cheque_number: str,
    db: Session = Depends(get_db)
):
    """Look up Positive Pay registration status for a specific cheque leaf"""
    record = db.query(PositivePayModel).filter(
        PositivePayModel.account_number == account_number.strip(),
        PositivePayModel.cheque_number == cheque_number.strip().zfill(6)
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="No Positive Pay record found for this cheque")
    return record

# -------------------------------------------------------------
# Review Decision & Audit Trail Logging
# -------------------------------------------------------------
@router.post("/{cheque_id}/review-decision")
async def submit_review_decision(
    cheque_id: int,
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(require_role(ROLE_SUPERVISOR, ROLE_AUDITOR)),
    db: Session = Depends(get_db)
):
    """
    Submit manual auditor / supervisor decision and optional corrected fields.
    Decision values: 'approve', 'flag', 'reject'
    Reviewer ID is extracted securely from verified JWT payload (reviewer_id_jwt).
    """
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")

    decision = payload.get("decision")
    if decision not in ["approve", "flag", "reject"]:
        raise HTTPException(status_code=400, detail="Decision must be 'approve', 'flag', or 'reject'")

    reason = payload.get("reason", "Manual reviewer assessment")
    # Reviewer ID extracted from verified JWT subject claim
    reviewer_id = user["sub"]
    corrected_fields = payload.get("corrected_fields", {})

    # Apply manual field corrections if provided
    corrections_applied = []
    if "payee" in corrected_fields and corrected_fields["payee"] != cheque.payee:
        corrections_applied.append(f"payee: '{cheque.payee}' -> '{corrected_fields['payee']}'")
        cheque.payee = corrected_fields["payee"]

    if "amount_figures" in corrected_fields:
        try:
            new_amount = float(corrected_fields["amount_figures"])
            if new_amount != cheque.amount_figures:
                corrections_applied.append(f"amount: '{cheque.amount_figures}' -> '{new_amount}'")
                cheque.amount_figures = new_amount
        except (ValueError, TypeError):
            pass

    if "amount_words" in corrected_fields and corrected_fields["amount_words"] != cheque.amount_words:
        corrections_applied.append(f"amount_words: '{cheque.amount_words}' -> '{corrected_fields['amount_words']}'")
        cheque.amount_words = corrected_fields["amount_words"]

    if "cheque_date" in corrected_fields and corrected_fields["cheque_date"] != cheque.cheque_date:
        corrections_applied.append(f"date: '{cheque.cheque_date}' -> '{corrected_fields['cheque_date']}'")
        cheque.cheque_date = corrected_fields["cheque_date"]

    if "account_number" in corrected_fields and corrected_fields["account_number"] != cheque.account_number:
        corrections_applied.append(f"account_number: '{cheque.account_number}' -> '{corrected_fields['account_number']}'")
        cheque.account_number = corrected_fields["account_number"]

    # Update FraudAnalysis decision and reviewer
    fraud_analysis = db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).first()
    if fraud_analysis:
        fraud_analysis.decision = decision
        fraud_analysis.reviewer_id_jwt = reviewer_id

    # Record Audit Log
    diff_msg = f" Corrections: {', '.join(corrections_applied)}" if corrections_applied else ""
    audit_log = AuditLogModel(
        action="manual_review_decision",
        user_id=reviewer_id,
        details=f"Reviewer override decision: {decision.upper()} for Cheque #{cheque_id}. Reason: {reason}.{diff_msg}"
    )
    db.add(audit_log)
    db.commit()

    # Append to Cryptographic Audit Hash Chain
    AuditChainService.append_entry(
        db=db,
        action="manual_review_decision",
        user_id=reviewer_id,
        details={
            "cheque_id": cheque_id,
            "decision": decision,
            "reason": reason,
            "corrections": corrections_applied,
            "reviewer_jwt": reviewer_id
        },
        audit_log_id=audit_log.id
    )

    # Record auditor feedback for model drift monitoring (research contribution).
    # Captures model_decision vs auditor_decision so DriftMonitorService can
    # compute precision/recall and trigger retraining alerts weekly.
    if fraud_analysis:
        DriftMonitorService.record_feedback(
            db=db,
            cheque_id=cheque_id,
            model_decision=fraud_analysis.decision,
            model_score=float(fraud_analysis.fraud_score),
            auditor_decision=decision,
            auditor_id=reviewer_id,
        )

    return await get_cheque_details(cheque_id, db)


