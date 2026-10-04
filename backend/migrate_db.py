from app.models.database import engine, Base
from app.models.cheque import (
    Cheque, OCRResult, FraudAnalysis, AuditLog,
    SpecimenSignature, Customer, PositivePay, AuditHashChain
)
from sqlalchemy import text, inspect
import sys

def migrate_database():
    print("Checking and creating any new database tables...")
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    is_sqlite = engine.url.drivername.startswith("sqlite")
    
    # Mapping of tables to their required new columns: (col_name, col_type_sql)
    schema_updates = {
        'cheques': {
            'perceptual_hash': 'VARCHAR(64)',
            'cheque_number': 'VARCHAR(50)',
            'micr_code': 'VARCHAR(50)',
            'account_number': 'VARCHAR(50)',
            'payee': 'VARCHAR(255)',
            'amount_figures': 'FLOAT',
            'amount_words': 'VARCHAR(500)',
            'cheque_date': 'VARCHAR(50)',
            'bank_name': 'VARCHAR(255)',
            'ifsc_code': 'VARCHAR(50)',
            'image_dpi': 'INTEGER',
            'blur_score': 'FLOAT',
            'contrast_score': 'FLOAT',
            'quality_gate_passed': 'BOOLEAN DEFAULT 0',
            'image_format': 'VARCHAR(10)',
            'cheque_date_parsed': 'DATETIME',
            'is_stale': 'BOOLEAN DEFAULT 0',
            'is_post_dated': 'BOOLEAN DEFAULT 0',
        },
        'ocr_results': {
            'extracted_fields': 'TEXT',
            'field_confidences': 'TEXT',
            'calibrated_confidence': 'FLOAT',
            'requires_human_review': 'BOOLEAN DEFAULT 0',
        },
        'fraud_analysis': {
            'signature_similarity': 'FLOAT',
            'ela_score': 'FLOAT',
            'forensic_details': 'TEXT' if is_sqlite else 'LONGTEXT',
            'shap_values': 'TEXT' if is_sqlite else 'LONGTEXT',
            'feature_vector': 'TEXT' if is_sqlite else 'LONGTEXT',
            'positive_pay_status': 'VARCHAR(30)',
            'positive_pay_penalty': 'FLOAT',
            'micr_checksum_valid': 'BOOLEAN DEFAULT 1',
            'date_policy_result': 'TEXT' if is_sqlite else 'LONGTEXT',
            'image_quality_score': 'FLOAT',
            'cross_account_risk': 'FLOAT',
            'reviewer_id_jwt': 'VARCHAR(100)',
            'audit_hash': 'VARCHAR(64)',
        },
        'specimen_signatures': {
            'specimen_index': 'INTEGER DEFAULT 1',
            'is_primary': 'BOOLEAN DEFAULT 1',
            'enrollment_quality': 'FLOAT',
        }
    }

    with engine.connect() as conn:
        for table_name, needed_columns in schema_updates.items():
            if table_name in inspector.get_table_names():
                existing_cols = [col['name'] for col in inspector.get_columns(table_name)]
                for col_name, col_type in needed_columns.items():
                    if col_name not in existing_cols:
                        print(f"Adding column '{col_name}' ({col_type}) to '{table_name}' table...")
                        try:
                            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
                            conn.commit()
                            print(f"  Successfully added '{col_name}' to '{table_name}'")
                        except Exception as e:
                            print(f"  Notice adding '{col_name}' to '{table_name}': {e}")

    print("\nDatabase migration and schema synchronization completed successfully!")

if __name__ == '__main__':
    migrate_database()
