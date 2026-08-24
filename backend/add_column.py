from app.models.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    conn.execute(text('ALTER TABLE ocr_results ADD COLUMN extracted_fields TEXT'))
    conn.commit()
    print('Added extracted_fields column to ocr_results table')
