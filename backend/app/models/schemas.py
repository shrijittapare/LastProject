from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class ChequeBase(BaseModel):
    filename: str
    file_path: str
    status: str = "pending"

class ChequeCreate(ChequeBase):
    pass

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

class FraudAnalysisCreate(FraudAnalysisBase):
    pass

class FraudAnalysis(FraudAnalysisBase):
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
