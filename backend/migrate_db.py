from app.models.database import engine
from sqlalchemy import text, inspect
import sys

def migrate_database():
    inspector = inspect(engine)
    
    # 1. Update 'cheques' table
    if 'cheques' in inspector.get_table_names():
        existing_cols = [col['name'] for col in inspector.get_columns('cheques')]
        print(f"Existing 'cheques' columns: {existing_cols}")
        
        needed_columns = {
            'perceptual_hash': 'VARCHAR(64)',
            'cheque_number': 'VARCHAR(50)',
            'micr_code': 'VARCHAR(50)',
            'account_number': 'VARCHAR(50)',
            'payee': 'VARCHAR(255)',
            'amount_figures': 'FLOAT',
            'amount_words': 'VARCHAR(500)',
            'cheque_date': 'VARCHAR(50)',
            'bank_name': 'VARCHAR(255)',
            'ifsc_code': 'VARCHAR(50)'
        }
        
        with engine.connect() as conn:
            for col_name, col_type in needed_columns.items():
                if col_name not in existing_cols:
                    print(f"Adding column '{col_name}' ({col_type}) to 'cheques' table...")
                    try:
                        conn.execute(text(f"ALTER TABLE cheques ADD COLUMN {col_name} {col_type}"))
                        conn.commit()
                        print(f"  Successfully added '{col_name}'")
                    except Exception as e:
                        print(f"  Notice adding '{col_name}': {e}")
                        
    # 2. Update 'ocr_results' table
    if 'ocr_results' in inspector.get_table_names():
        existing_ocr_cols = [col['name'] for col in inspector.get_columns('ocr_results')]
        with engine.connect() as conn:
            if 'extracted_fields' not in existing_ocr_cols:
                print("Adding column 'extracted_fields' (TEXT) to 'ocr_results' table...")
                try:
                    conn.execute(text("ALTER TABLE ocr_results ADD COLUMN extracted_fields TEXT"))
                    conn.commit()
                except Exception as e:
                    print(f"Notice: {e}")

    # 3. Update 'fraud_analysis' table
    if 'fraud_analysis' in inspector.get_table_names():
        existing_fraud_cols = [col['name'] for col in inspector.get_columns('fraud_analysis')]
        needed_fraud_cols = {
            'signature_similarity': 'FLOAT',
            'ela_score': 'FLOAT',
            'forensic_details': 'LONGTEXT'
        }
        with engine.connect() as conn:
            for col_name, col_type in needed_fraud_cols.items():
                if col_name not in existing_fraud_cols:
                    print(f"Adding column '{col_name}' ({col_type}) to 'fraud_analysis' table...")
                    try:
                        conn.execute(text(f"ALTER TABLE fraud_analysis ADD COLUMN {col_name} {col_type}"))
                        conn.commit()
                    except Exception as e:
                        print(f"Notice: {e}")
                elif col_name == 'forensic_details':
                    try:
                        conn.execute(text("ALTER TABLE fraud_analysis MODIFY COLUMN forensic_details LONGTEXT"))
                        conn.commit()
                    except Exception as e:
                        pass

    print("\nDatabase migration completed successfully!")

if __name__ == '__main__':
    migrate_database()
