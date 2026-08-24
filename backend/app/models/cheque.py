from sqlalchemy import Column, Integer, String, DateTime, Float, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Cheque(Base):
    __tablename__ = "cheques"
    
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    status = Column(String(50), default="pending")  # pending, processing, completed, failed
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
    suspicious_regions = Column(Text)  # JSON string of suspicious regions
    decision = Column(String(20), nullable=False)  # approve, reject, flag
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    cheque = relationship("Cheque", back_populates="fraud_analysis")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    action = Column(String(255), nullable=False)
    user_id = Column(String(100), default="system")
    details = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)
