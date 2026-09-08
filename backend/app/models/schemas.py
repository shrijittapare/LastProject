from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class ChequeBase(BaseModel):
    filename: str
    file_path: str
    status: str = "pending"
    perceptual_hash: Optional[str] = None
    cheque_number: Optional[str] = None
    micr_code: Optional[str] = None
    account_number: Optional[str] = None
    payee: Optional[str] = None
    amount_figures: Optional[float] = None
    amount_words: Optional[str] = None
    cheque_date: Optional[str] = None
    bank_name: Optional[str] = None
    ifsc_code: Optional[str] = None

class ChequeCreate(BaseModel):
    filename: str
    file_path: str
    status: str = "pending"
    perceptual_hash: Optional[str] = None

class Cheque(ChequeBase):
    id: int
    upload_date: datetime

    class Config:
        from_attributes = True

class OCRResultBase(BaseModel):
    cheque_id: int
    extracted_text: str
    confidence: float
    bounding_boxes: Optional[str] = None
    extracted_fields: Optional[str] = None

class OCRResultCreate(OCRResultBase):
    pass

class OCRResult(OCRResultBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class FraudAnalysisBase(BaseModel):
    cheque_id: int
    fraud_score: float
    risk_level: str
    suspicious_regions: Optional[str] = None
    decision: str
    signature_similarity: Optional[float] = None
    ela_score: Optional[float] = None
    forensic_details: Optional[str] = None

class FraudAnalysisCreate(FraudAnalysisBase):
    pass

class FraudAnalysis(FraudAnalysisBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class SpecimenSignatureBase(BaseModel):
    account_number: str
    account_holder_name: str
    specimen_file_path: str

class SpecimenSignatureCreate(SpecimenSignatureBase):
    pass

class SpecimenSignature(SpecimenSignatureBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class AuditLogBase(BaseModel):
    action: str
    user_id: Optional[str] = "system"
    details: Optional[str] = None

class AuditLogCreate(AuditLogBase):
    pass

class AuditLog(AuditLogBase):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True

class CustomerBase(BaseModel):
    account_number: str
    name: str
    chequebook_issued: bool = False

class CustomerCreate(CustomerBase):
    pass

class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    chequebook_issued: Optional[bool] = None

class Customer(CustomerBase):
    id: int
    signature_path: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

