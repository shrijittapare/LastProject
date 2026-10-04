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
    
    # Image Quality Gate & Policy additions
    image_dpi: Optional[int] = None
    blur_score: Optional[float] = None
    contrast_score: Optional[float] = None
    quality_gate_passed: Optional[bool] = False
    image_format: Optional[str] = None
    cheque_date_parsed: Optional[datetime] = None
    is_stale: Optional[bool] = None
    is_post_dated: Optional[bool] = None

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
    field_confidences: Optional[str] = None
    calibrated_confidence: Optional[float] = None
    requires_human_review: Optional[bool] = False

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
    
    # Novel Research & Forensic Fields
    shap_values: Optional[str] = None
    feature_vector: Optional[str] = None
    positive_pay_status: Optional[str] = None
    positive_pay_penalty: Optional[float] = None
    micr_checksum_valid: Optional[bool] = None
    date_policy_result: Optional[str] = None
    image_quality_score: Optional[float] = None
    cross_account_risk: Optional[float] = None
    reviewer_id_jwt: Optional[str] = None
    audit_hash: Optional[str] = None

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
    specimen_index: int = 1
    is_primary: bool = True
    enrollment_quality: Optional[float] = None

class SpecimenSignatureCreate(SpecimenSignatureBase):
    pass

class SpecimenSignatureEnroll(BaseModel):
    account_number: str
    account_holder_name: str
    specimen_index: int = Field(default=1, ge=1, le=3)
    is_primary: bool = False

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

# --- New Research Schemas ---

class PositivePayCreate(BaseModel):
    account_number: str
    cheque_number: str
    registered_payee: str
    registered_amount: float
    registered_date: str

class PositivePayResult(BaseModel):
    status: str  # 'matched', 'mismatch', 'not_registered'
    penalty: float
    details: Dict[str, Any]

class PositivePay(PositivePayCreate):
    id: int
    registration_ts: datetime
    is_used: bool = False
    used_cheque_id: Optional[int] = None

    class Config:
        from_attributes = True

class ImageQualityResult(BaseModel):
    dpi: Optional[int] = None
    blur_score: float
    contrast_score: float
    quality_passed: bool
    composite_score: float
    image_format: str
    rejection_reason: Optional[str] = None

class SHAPExplanation(BaseModel):
    feature_importances: Dict[str, float]
    base_value: float
    predicted_score: float
    top_risk_factors: List[str]

class AuditHashChainBase(BaseModel):
    audit_log_id: Optional[int] = None
    block_hash: str
    prev_hash: str
    payload: str

class AuditHashChain(AuditHashChainBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


