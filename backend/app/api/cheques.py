from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import os
import cv2
import json
from pathlib import Path
from datetime import datetime

from ..models.database import get_db
from ..models.cheque import (
    Cheque as ChequeModel,
    OCRResult as OCRResultModel,
    FraudAnalysis as FraudAnalysisModel,
    SpecimenSignature as SpecimenModel,
    AuditLog as AuditLogModel,
    Customer as CustomerModel
)
from ..models.schemas import (
    ChequeCreate,
    Cheque as ChequeSchema,
    OCRResultCreate,
    FraudAnalysisCreate,
    SpecimenSignatureCreate,
    SpecimenSignature as SpecimenSchema,
    AuditLogCreate
)
from ..services.ocr_service import OCRService
from ..services.fraud_service import FraudService
from ..services.forensics_service import ForensicsService
from ..utils.storage import StorageService

router = APIRouter(prefix="/api/cheques", tags=["cheques"])

def run_analysis_pipeline(cheque_id: int, db_session_factory):
    """
    Background worker task to execute OCR and multi-modal fraud detection.
    """
    db = db_session_factory()
    try:
        cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
        if not cheque:
            return

        cheque.status = "processing"
        db.commit()

        # Step 1: Run OCR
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

        # Save OCR Result
        db_ocr = OCRResultModel(
            cheque_id=cheque_id,
            extracted_text=ocr_result["text"],
            confidence=ocr_result["confidence"],
            bounding_boxes=ocr_result.get("bounding_boxes"),
            extracted_fields=json.dumps(extracted)
        )
        db.add(db_ocr)

        # Extract structured fields
        account_no = extracted.get("account_number")

        # Step 2: Check Customer record and Specimen Signature
        ref_specimen_path = None
        customer = None
        if account_no:
            customer = db.query(CustomerModel).filter(CustomerModel.account_number == account_no).first()
            if customer and customer.signature_path:
                ref_specimen_path = customer.signature_path
            else:
                specimen = db.query(SpecimenModel).filter(SpecimenModel.account_number == account_no).first()
                if specimen:
                    ref_specimen_path = specimen.specimen_file_path

        # Step 3: Fetch existing perceptual hashes for duplicate check
        existing_cheques = db.query(ChequeModel).filter(
            ChequeModel.id != cheque_id,
            ChequeModel.perceptual_hash.isnot(None)
        ).all()
        existing_hashes = [c.perceptual_hash for c in existing_cheques if c.perceptual_hash]

        # Step 4: Run Multi-Modal Fraud Analysis
        fraud_service = FraudService()
        fraud_result = fraud_service.analyze_fraud(
            ocr_result=ocr_result,
            image_path=cheque.file_path,
            reference_specimen_path=ref_specimen_path,
            existing_hashes=existing_hashes
        )

        # Step 5: Check Chequebook Issuance Status
        if customer and not customer.chequebook_issued:
            fraud_result["score"] = max(fraud_result["score"], 85.0)
            fraud_result["risk_level"] = "high"
            fraud_result["decision"] = "reject"
            suspicious = fraud_result.get("suspicious_regions") or []
            if isinstance(suspicious, str):
                try:
                    suspicious = json.loads(suspicious)
                except Exception:
                    suspicious = []
            suspicious.append({
                "type": "chequebook_not_issued",
                "description": f"Customer '{customer.name}' (A/C: {customer.account_number}) has NOT been issued a chequebook by the bank",
                "severity": "high"
            })
            fraud_result["suspicious_regions"] = suspicious


        # Update Cheque entity with extracted metadata
        cheque.perceptual_hash = fraud_result.get("phash")
        micr_data = fraud_result.get("micr_data", {})
        cheque.cheque_number = micr_data.get("cheque_number") or extracted.get("cheque_number")
        cheque.micr_code = micr_data.get("micr_code") or extracted.get("micr_code")
        cheque.account_number = account_no or micr_data.get("account_number")
        cheque.payee = extracted.get("payee")
        cheque.amount_words = extracted.get("amount_words")
        cheque.cheque_date = extracted.get("date")
        cheque.bank_name = extracted.get("bank_name") or micr_data.get("bank_name")
        cheque.ifsc_code = extracted.get("ifsc_code")

        amount_parsed = fraud_result.get("amount_data", {}).get("amount_figures_parsed")
        if amount_parsed is not None:
            cheque.amount_figures = amount_parsed

        # Delete any existing fraud analysis
        db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).delete()

        # Save Fraud Analysis
        db_fraud = FraudAnalysisModel(
            cheque_id=cheque_id,
            fraud_score=fraud_result["score"],
            risk_level=fraud_result["risk_level"],
            suspicious_regions=fraud_result.get("suspicious_regions"),
            decision=fraud_result["decision"],
            signature_similarity=fraud_result.get("signature_data", {}).get("similarity_score"),
            ela_score=fraud_result.get("forensic_details", {}).get("ela_tampering_score"),
            forensic_details=json.dumps(fraud_result.get("forensic_details", {}))
        )
        db.add(db_fraud)

        cheque.status = "completed"

        # Log completion
        audit_log = AuditLogModel(
            action="analysis_complete",
            details=f"Analysis complete for Cheque ID: {cheque_id}. Score: {fraud_result['score']}/100 ({fraud_result['decision'].upper()})"
        )
        db.add(audit_log)
        db.commit()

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
    db: Session = Depends(get_db)
):
    """Upload and register a cheque image"""
    file_path, filename, size_bytes = await StorageService.save_uploaded_file(file)

    # Compute preliminary pHash
    try:
        cv_img = cv2.imread(file_path)
        phash = ForensicsService.compute_phash(cv_img) if cv_img is not None else None
    except Exception:
        phash = None

    db_cheque = ChequeModel(
        filename=filename,
        file_path=file_path,
        status="pending",
        perceptual_hash=phash
    )
    db.add(db_cheque)
    db.commit()
    db.refresh(db_cheque)

    # Audit log
    audit_log = AuditLogModel(
        action="upload_cheque",
        details=f"Uploaded cheque: {filename} (ID: {db_cheque.id}, Size: {size_bytes // 1024} KB)"
    )
    db.add(audit_log)
    db.commit()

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
            "bank_name": cheque.bank_name,
            "ifsc_code": cheque.ifsc_code,
            "upload_date": cheque.upload_date.isoformat() if cheque.upload_date else None
        },
        "ocr_result": {
            "id": ocr_result.id,
            "cheque_id": ocr_result.cheque_id,
            "extracted_text": ocr_result.extracted_text,
            "confidence": ocr_result.confidence,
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
            "signature_similarity": fraud_analysis.signature_similarity,
            "ela_score": fraud_analysis.ela_score,
            "forensic_details": json.loads(fraud_analysis.forensic_details) if fraud_analysis.forensic_details else {}
        } if fraud_analysis else None
    }

@router.post("/{cheque_id}/analyze")
async def analyze_cheque(
    cheque_id: int,
    background_tasks: BackgroundTasks,
    async_mode: bool = Query(False, description="Run analysis in background"),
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
        background_tasks.add_task(run_analysis_pipeline, cheque_id, SessionLocal)
        return {
            "status": "processing",
            "message": f"Analysis started in background for Cheque ID {cheque_id}",
            "cheque_id": cheque_id
        }

    # Run synchronously
    run_analysis_pipeline(cheque_id, SessionLocal)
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
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload and register a specimen signature for an account holder"""
    file_path, filename, _ = await StorageService.save_uploaded_file(
        file, destination_dir=StorageService.SPECIMEN_UPLOAD_DIR
    )

    specimen = SpecimenModel(
        account_number=account_number.strip(),
        account_holder_name=account_holder_name.strip(),
        specimen_file_path=file_path
    )
    db.add(specimen)
    db.commit()
    db.refresh(specimen)
    return specimen

@router.get("/specimens/{account_number}", response_model=List[SpecimenSchema])
async def get_specimen_signatures(account_number: str, db: Session = Depends(get_db)):
    """Retrieve specimen signatures on file for an account number"""
    specimens = db.query(SpecimenModel).filter(SpecimenModel.account_number == account_number.strip()).all()
    return specimens

@router.post("/{cheque_id}/review-decision")
async def submit_review_decision(
    cheque_id: int,
    payload: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """
    Submit manual auditor / teller decision and optional corrected fields.
    Decision values: 'approve', 'flag', 'reject'
    """
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")

    decision = payload.get("decision")
    if decision not in ["approve", "flag", "reject"]:
        raise HTTPException(status_code=400, detail="Decision must be 'approve', 'flag', or 'reject'")

    reason = payload.get("reason", "Manual reviewer assessment")
    reviewer_id = payload.get("reviewer_id", "auditor_ops")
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

    # Update FraudAnalysis decision
    fraud_analysis = db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).first()
    if fraud_analysis:
        fraud_analysis.decision = decision

    # Record Audit Log
    diff_msg = f" Corrections: {', '.join(corrections_applied)}" if corrections_applied else ""
    audit_log = AuditLogModel(
        action="manual_review_decision",
        user_id=reviewer_id,
        details=f"Reviewer override decision: {decision.upper()} for Cheque #{cheque_id}. Reason: {reason}.{diff_msg}"
    )
    db.add(audit_log)
    db.commit()

    return await get_cheque_details(cheque_id, db)

