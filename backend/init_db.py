"""
Initialize MySQL database with schema
Run this script to create all tables
"""
from app.models.database import engine, Base
from app.models.cheque import Cheque, OCRResult, FraudAnalysis, AuditLog

def init_db():
    """Create all tables in the database"""
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")

if __name__ == "__main__":
    init_db()
