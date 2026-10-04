from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os
from pathlib import Path

from .api import cheques, audit, customers, auth
from .models.database import engine, Base
from .models.cheque import Cheque, OCRResult, FraudAnalysis, SpecimenSignature, AuditLog, Customer
from .services.ocr_service import OCRService
from .services.fraud_service import FraudService
from .utils.storage import StorageService

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI Lifespan Context Manager.
    Executes startup and shutdown tasks:
    1. Ensure storage directories exist
    2. Initialize database schema tables
    3. Pre-warm OCR and Fraud ML singletons
    """
    print("--- Starting Cheque Fraud Detection Server ---")
    StorageService.ensure_directories()

    # Create tables and auto-migrate missing columns
    try:
        Base.metadata.create_all(bind=engine)
        from ..migrate_db import migrate_database
        migrate_database()
        print("Database schema verified, migrated and created successfully.")
    except Exception as e:
        print(f"Database table creation/migration notice: {e}")

    # Pre-warm ML Singletons
    try:
        ocr_instance = OCRService()
        fraud_instance = FraudService()
        print("ML & Forensics Services pre-warmed and ready.")
    except Exception as e:
        print(f"ML Pre-warm notice: {e}")

    yield

    print("--- Shutting down Cheque Fraud Detection Server ---")

app = FastAPI(
    title="Cheque Fraud Detection API",
    description="Advanced AI/ML Cheque Fraud Detection, Forensics, MICR, Positive Pay & Audit Trail API",
    version="2.0.0",
    lifespan=lifespan
)

# Configure CORS with specific origins and regex for local dev & desktop Electron environments
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "app://."
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(auth.router)
app.include_router(cheques.router)
app.include_router(audit.router)
app.include_router(customers.router)

# Mount static files for uploaded images
UPLOAD_DIR = Path("./uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

@app.get("/")
async def root():
    return {
        "message": "Cheque Fraud Detection API v2.0",
        "status": "operational",
        "features": [
            "PaddleOCR Structured Text Extraction",
            "Siamese & Multi-Modal Signature Verification",
            "Amount Words vs Figures NLP Cross-Validation",
            "MICR CTS-2010 Band Parser & Checksum",
            "Error Level Analysis (ELA) Digital Forensics",
            "Duplicate Cheque Detection (Perceptual Hashing)",
            "Async Background Task Processing"
        ]
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "cheque-fraud-api"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=5000, reload=True)
