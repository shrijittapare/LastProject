"""
Initialize MySQL database with schema
Run this script to create all tables
"""
from app.models.database import engine, Base
from app.models.cheque import Cheque, OCRResult, FraudAnalysis, AuditLog, SpecimenSignature, Customer
from sqlalchemy import text, inspect

def init_db():
    """Create all tables in the database and ensure columns are synchronized"""
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)

    # Sync missing columns for existing tables
    inspector = inspect(engine)
    with engine.connect() as conn:
        # Cheques columns
        cheques_cols = [c['name'] for c in inspector.get_columns('cheques')]
        columns_to_add = {
            'cheques': [
                ('perceptual_hash', 'VARCHAR(64) NULL'),
                ('cheque_number', 'VARCHAR(50) NULL'),
                ('micr_code', 'VARCHAR(50) NULL'),
                ('account_number', 'VARCHAR(50) NULL'),
                ('payee', 'VARCHAR(255) NULL'),
                ('amount_figures', 'FLOAT NULL'),
                ('amount_words', 'VARCHAR(500) NULL'),
                ('cheque_date', 'VARCHAR(50) NULL'),
            ],
            'fraud_analysis': [
                ('signature_similarity', 'FLOAT NULL'),
                ('ela_score', 'FLOAT NULL'),
                ('forensic_details', 'TEXT NULL'),
            ],
            'ocr_results': [
                ('extracted_fields', 'TEXT NULL'),
            ]
        }

        for table, cols in columns_to_add.items():
            existing_cols = [c['name'] for c in inspector.get_columns(table)]
            for col_name, col_def in cols:
                if col_name not in existing_cols:
                    conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {col_name} {col_def}'))
        conn.commit()

    print("Database tables and columns synchronized successfully!")

if __name__ == "__main__":
    init_db()

