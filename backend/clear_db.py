"""
Delete all cheques and audit logs from the database
"""
from app.models.database import SessionLocal
from app.models.cheque import Cheque, AuditLog, OCRResult, FraudAnalysis

def clear_database():
    """Delete all cheques and audit logs"""
    db = SessionLocal()
    try:
        # Delete all audit logs
        audit_count = db.query(AuditLog).count()
        db.query(AuditLog).delete()
        print(f"Deleted {audit_count} audit logs")
        
        # Delete fraud analysis first (child table)
        fraud_count = db.query(FraudAnalysis).count()
        db.query(FraudAnalysis).delete()
        print(f"Deleted {fraud_count} fraud analysis records")
        
        # Delete OCR results (child table)
        ocr_count = db.query(OCRResult).count()
        db.query(OCRResult).delete()
        print(f"Deleted {ocr_count} OCR result records")
        
        # Delete all cheques (parent table)
        cheque_count = db.query(Cheque).count()
        db.query(Cheque).delete()
        print(f"Deleted {cheque_count} cheques")
        
        db.commit()
        print("Database cleared successfully!")
        
    except Exception as e:
        db.rollback()
        print(f"Error clearing database: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    clear_database()
