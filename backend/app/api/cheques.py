from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import os
import uuid
import json
from pathlib import Path
from datetime import datetime

from ..models.database import get_db
from ..models.cheque import Cheque as ChequeModel, OCRResult as OCRResultModel, FraudAnalysis as FraudAnalysisModel, AuditLog as AuditLogModel
from ..models.schemas import ChequeCreate, Cheque as ChequeSchema, OCRResultCreate, FraudAnalysisCreate, AuditLogCreate

router = APIRouter(prefix="/api/cheques", tags=["cheques"])

UPLOAD_DIR = Path("./uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

@router.post("/upload", response_model=ChequeSchema)
async def upload_cheque(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload a cheque image"""
    # Validate file type
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Generate unique filename
    file_extension = file.filename.split(".")[-1]
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    file_path = UPLOAD_DIR / unique_filename
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Create database record
    cheque_data = ChequeCreate(
        filename=file.filename,
        file_path=str(file_path),
        status="pending"
    )
    
    db_cheque = ChequeModel(**cheque_data.model_dump())
    db.add(db_cheque)
    db.commit()
    db.refresh(db_cheque)
    
    # Create audit log
    audit_log = AuditLogModel(
        action="upload_cheque",
        details=f"Uploaded cheque: {file.filename} (ID: {db_cheque.id})"
    )
    db.add(audit_log)
    db.commit()
    
    return db_cheque

@router.get("/", response_model=List[ChequeSchema])
async def get_cheques(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all cheques"""
    cheques = db.query(ChequeModel).order_by(ChequeModel.upload_date.desc()).offset(skip).limit(limit).all()
    return cheques

@router.get("/{cheque_id}", response_model=dict)
async def get_cheque_details(cheque_id: int, db: Session = Depends(get_db)):
    """Get cheque details with OCR results and fraud analysis"""
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")
    
    ocr_result = db.query(OCRResultModel).filter(OCRResultModel.cheque_id == cheque_id).first()
    fraud_analysis = db.query(FraudAnalysisModel).filter(FraudAnalysisModel.cheque_id == cheque_id).first()
    
    return {
        "cheque": {"id": cheque.id, "filename": cheque.filename, "file_path": cheque.file_path, "status": cheque.status, "upload_date": cheque.upload_date.isoformat() if cheque.upload_date else None},
        "ocr_result": {"id": ocr_result.id, "cheque_id": ocr_result.cheque_id, "extracted_text": ocr_result.extracted_text, "confidence": ocr_result.confidence, "bounding_boxes": ocr_result.bounding_boxes, "extracted_fields": json.loads(ocr_result.extracted_fields) if ocr_result.extracted_fields else {}} if ocr_result else None,
        "fraud_analysis": {"id": fraud_analysis.id, "cheque_id": fraud_analysis.cheque_id, "fraud_score": fraud_analysis.fraud_score, "risk_level": fraud_analysis.risk_level, "suspicious_regions": fraud_analysis.suspicious_regions, "decision": fraud_analysis.decision} if fraud_analysis else None
    }

@router.post("/{cheque_id}/analyze")
async def analyze_cheque(cheque_id: int, db: Session = Depends(get_db)):
    """Trigger OCR and fraud analysis for a cheque"""
    cheque = db.query(ChequeModel).filter(ChequeModel.id == cheque_id).first()
    if not cheque:
        raise HTTPException(status_code=404, detail="Cheque not found")
    
    # Update status
    cheque.status = "processing"
    db.commit()
    
    # Create audit log
    audit_log = AuditLogModel(
        action="analyze_cheque",
        details=f"Started analysis for cheque ID: {cheque_id}"
    )
    db.add(audit_log)
    db.commit()
    
    # Import and run analysis service
    from ..services.ocr_service import OCRService
    from ..services.fraud_service import FraudService
    
    try:
        # Run OCR
        ocr_service = OCRService()
        ocr_result = ocr_service.process_cheque(str(cheque.file_path))
        
        # Save OCR result
        db_ocr = OCRResultModel(
            cheque_id=cheque_id,
            extracted_text=ocr_result["text"],
            confidence=ocr_result["confidence"],
            bounding_boxes=ocr_result.get("bounding_boxes"),
            extracted_fields=json.dumps(ocr_result.get("extracted_fields", {}))
        )
        db.add(db_ocr)
        
        # Run fraud analysis
        fraud_service = FraudService()
        fraud_result = fraud_service.analyze_fraud(ocr_result)
        
        # Save fraud analysis
        db_fraud = FraudAnalysisModel(
            cheque_id=cheque_id,
            fraud_score=fraud_result["score"],
            risk_level=fraud_result["risk_level"],
            suspicious_regions=fraud_result.get("suspicious_regions"),
            decision=fraud_result["decision"]
        )
        db.add(db_fraud)
        
        # Update cheque status
        cheque.status = "completed"
        
        # Create audit log
        audit_log = AuditLogModel(
            action="analysis_complete",
            details=f"Analysis complete for cheque ID: {cheque_id}, Score: {fraud_result['score']}"
        )
        db.add(audit_log)
        
        db.commit()
        
        return {
            "message": "Analysis completed successfully",
            "ocr_result": {"id": db_ocr.id, "cheque_id": db_ocr.cheque_id, "extracted_text": db_ocr.extracted_text, "confidence": db_ocr.confidence, "bounding_boxes": db_ocr.bounding_boxes, "extracted_fields": json.loads(db_ocr.extracted_fields) if db_ocr.extracted_fields else {}},
            "fraud_analysis": {"id": db_fraud.id, "cheque_id": db_fraud.cheque_id, "fraud_score": db_fraud.fraud_score, "risk_level": db_fraud.risk_level, "suspicious_regions": db_fraud.suspicious_regions, "decision": db_fraud.decision}
        }
        
    except Exception as e:
        cheque.status = "failed"
        db.commit()
        
        audit_log = AuditLogModel(
            action="analysis_failed",
            details=f"Analysis failed for cheque ID: {cheque_id}, Error: {str(e)}"
        )
        db.add(audit_log)
        db.commit()
        
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
