from sqlalchemy import Column, Integer, String, DateTime, Float, Text, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.mysql import LONGTEXT
from datetime import datetime
from .database import Base

class Cheque(Base):
    __tablename__ = "cheques"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    status = Column(String(50), default="pending")  # pending, processing, completed, failed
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
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    cheque = relationship("Cheque", back_populates="fraud_analysis")

class SpecimenSignature(Base):
    __tablename__ = "specimen_signatures"

    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String(50), nullable=False, index=True)
    account_holder_name = Column(String(255), nullable=False)
    specimen_file_path = Column(String(500), nullable=False)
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

