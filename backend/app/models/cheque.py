from sqlalchemy import Column, Integer, String, DateTime, Float, Text, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.mysql import LONGTEXT
from datetime import datetime
from .database import Base

class Cheque(Base):
    __tablename__ = "cheques"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    status = Column(String(50), default="pending")  # pending, processing, completed, failed, quality_rejected
    perceptual_hash = Column(String(64), nullable=True, index=True)

    # Extracted metadata columns for quick query & duplicate checking
    cheque_number = Column(String(50), nullable=True, index=True)
    micr_code = Column(String(50), nullable=True, index=True)
    account_number = Column(String(50), nullable=True, index=True)
    payee = Column(String(255), nullable=True)
    amount_figures = Column(Float, nullable=True)
    amount_words = Column(String(500), nullable=True)
    cheque_date = Column(String(50), nullable=True)
    bank_name = Column(String(255), nullable=True)
    ifsc_code = Column(String(50), nullable=True)

    # Image Quality Gate & CTS-2010 Policy Fields
    image_dpi = Column(Integer, nullable=True)
    blur_score = Column(Float, nullable=True)
    contrast_score = Column(Float, nullable=True)
    quality_gate_passed = Column(Boolean, default=False)
    image_format = Column(String(10), nullable=True)
    cheque_date_parsed = Column(DateTime, nullable=True)
    is_stale = Column(Boolean, nullable=True)
    is_post_dated = Column(Boolean, nullable=True)

    upload_date = Column(DateTime, default=datetime.utcnow)

    # Relationships
    ocr_results = relationship("OCRResult", back_populates="cheque", cascade="all, delete-orphan")
    fraud_analysis = relationship("FraudAnalysis", back_populates="cheque", cascade="all, delete-orphan")

class OCRResult(Base):
    __tablename__ = "ocr_results"

    id = Column(Integer, primary_key=True, index=True)
    cheque_id = Column(Integer, ForeignKey("cheques.id"), nullable=False)
    extracted_text = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False)
    bounding_boxes = Column(Text)  # JSON string of bounding boxes
    extracted_fields = Column(Text)  # JSON string of structured fields (date, amount, account_number, payee)
    field_confidences = Column(Text, nullable=True)  # JSON of individual field confidences
    calibrated_confidence = Column(Float, nullable=True)  # Temperature-scaled confidence
    requires_human_review = Column(Boolean, default=False)  # Auto-flagged if confidence < threshold
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    cheque = relationship("Cheque", back_populates="ocr_results")

class FraudAnalysis(Base):
    __tablename__ = "fraud_analysis"

    id = Column(Integer, primary_key=True, index=True)
    cheque_id = Column(Integer, ForeignKey("cheques.id"), nullable=False)
    fraud_score = Column(Float, nullable=False)  # 0-100
    risk_level = Column(String(20), nullable=False)  # low, medium, high
    suspicious_regions = Column(Text().with_variant(LONGTEXT, "mysql"))  # JSON string of suspicious regions
    decision = Column(String(20), nullable=False)  # approve, reject, flag
    signature_similarity = Column(Float, nullable=True)
    ela_score = Column(Float, nullable=True)
    forensic_details = Column(Text().with_variant(LONGTEXT, "mysql"), nullable=True)  # Detailed JSON of all sub-analyses
    
    # Explainable AI, Policy & Multi-Modal Research Fields
    shap_values = Column(Text().with_variant(LONGTEXT, "mysql"), nullable=True)  # JSON SHAP attribution per feature
    feature_vector = Column(Text().with_variant(LONGTEXT, "mysql"), nullable=True)  # Normalized features fed to model
    positive_pay_status = Column(String(30), nullable=True)  # matched, mismatch, not_registered
    positive_pay_penalty = Column(Float, nullable=True)
    micr_checksum_valid = Column(Boolean, nullable=True)
    date_policy_result = Column(Text().with_variant(LONGTEXT, "mysql"), nullable=True)  # Stale / future-dated breakdown
    image_quality_score = Column(Float, nullable=True)  # Composite quality index (0-100)
    cross_account_risk = Column(Float, nullable=True)  # Graph network risk score
    reviewer_id_jwt = Column(String(100), nullable=True)  # Verified reviewer ID
    audit_hash = Column(String(64), nullable=True)  # Tamper-evident row hash

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    cheque = relationship("Cheque", back_populates="fraud_analysis")

class SpecimenSignature(Base):
    __tablename__ = "specimen_signatures"

    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String(50), nullable=False, index=True)
    account_holder_name = Column(String(255), nullable=False)
    specimen_file_path = Column(String(500), nullable=False)
    specimen_index = Column(Integer, default=1)  # 1, 2, or 3 (multi-specimen enrollment)
    is_primary = Column(Boolean, default=True)
    enrollment_quality = Column(Float, nullable=True)  # Clarity/sharpness score
    created_at = Column(DateTime, default=datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    action = Column(String(255), nullable=False)
    user_id = Column(String(100), default="system")
    details = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    chequebook_issued = Column(Boolean, default=False, nullable=False)
    signature_path = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PositivePay(Base):
    """
    Simulates RBI Positive Pay System (RBI/2020-21/53).
    Issuer pre-registers cheque details before presentation.
    """
    __tablename__ = "positive_pay"

    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String(50), nullable=False, index=True)
    cheque_number = Column(String(20), nullable=False, index=True)
    registered_payee = Column(String(255), nullable=False)
    registered_amount = Column(Float, nullable=False)
    registered_date = Column(String(50), nullable=False)
    registration_ts = Column(DateTime, default=datetime.utcnow)
    is_used = Column(Boolean, default=False)
    used_cheque_id = Column(Integer, ForeignKey("cheques.id"), nullable=True)

    __table_args__ = (UniqueConstraint('account_number', 'cheque_number', name='uq_account_cheque'),)

class AuditHashChain(Base):
    """
    Append-only cryptographic hash chain for tamper-evident audit trail.
    Provides verifiable immutability for regulatory auditability (IT Act 2000).
    """
    __tablename__ = "audit_hash_chain"

    id = Column(Integer, primary_key=True, index=True)
    audit_log_id = Column(Integer, ForeignKey("audit_logs.id"), nullable=True)
    block_hash = Column(String(64), nullable=False)
    prev_hash = Column(String(64), nullable=False)
    payload = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class ModelFeedback(Base):
    """
    Research Component: Model Drift Monitoring Feedback Table.

    Records each (model_decision, auditor_override_decision) pair for every
    manually reviewed cheque. Used to compute precision/recall weekly and
    trigger retraining alerts when override_rate > threshold.

    Academic reference: Gama et al. (2014), "A Survey on Concept Drift
    Adaptation", ACM Computing Surveys.
    """
    __tablename__ = "model_feedback"

    id = Column(Integer, primary_key=True, index=True)
    cheque_id = Column(Integer, ForeignKey("cheques.id"), nullable=False)
    model_decision = Column(String(20), nullable=False)   # approve | flag | reject
    model_score = Column(Float, nullable=False)            # 0-100 raw fraud score
    auditor_decision = Column(String(20), nullable=False)  # approve | flag | reject
    auditor_id = Column(String(100), nullable=False)       # JWT sub claim
    agreed = Column(Boolean, nullable=False)               # model == auditor?
    recorded_at = Column(DateTime, default=datetime.utcnow, index=True)
