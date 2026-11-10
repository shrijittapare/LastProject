"""
Delete all data from the database, respecting foreign key constraints.
"""
from app.models.database import SessionLocal
from app.models.cheque import (
    Cheque, AuditLog, OCRResult, FraudAnalysis,
    AuditHashChain, PositivePay, ModelFeedback
)

def clear_database():
    """Delete all records in correct FK dependency order."""
    db = SessionLocal()
    try:
        # 1. AuditHashChain references AuditLog — delete first
        count = db.query(AuditHashChain).count()
        db.query(AuditHashChain).delete()
        print(f"Deleted {count} audit hash chain records")

        # 2. AuditLog
        count = db.query(AuditLog).count()
        db.query(AuditLog).delete()
        print(f"Deleted {count} audit logs")

        # 3. ModelFeedback references Cheque — must delete before Cheque
        count = db.query(ModelFeedback).count()
        db.query(ModelFeedback).delete()
        print(f"Deleted {count} model feedback records")

        # 4. FraudAnalysis references Cheque
        count = db.query(FraudAnalysis).count()
        db.query(FraudAnalysis).delete()
        print(f"Deleted {count} fraud analysis records")

        # 5. OCRResult references Cheque
        count = db.query(OCRResult).count()
        db.query(OCRResult).delete()
        print(f"Deleted {count} OCR result records")

        # 6. PositivePay may reference Cheque
        count = db.query(PositivePay).count()
        db.query(PositivePay).delete()
        print(f"Deleted {count} positive pay records")

        # 7. Cheque (parent)
        count = db.query(Cheque).count()
        db.query(Cheque).delete()
        print(f"Deleted {count} cheques")

        db.commit()
        print("\nDatabase cleared successfully!")

    except Exception as e:
        db.rollback()
        print(f"Error clearing database: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    clear_database()
