import sys
import os
import json
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.ocr_service import OCRService

def test_cheque_ocr():
    ocr_service = OCRService()
    
    # Pick a sample image from uploads
    uploads_dir = Path("./uploads")
    sample_images = list(uploads_dir.glob("*.jpg")) + list(uploads_dir.glob("*.png")) + list(uploads_dir.glob("*.webp"))
    
    if not sample_images:
        print("No sample images found in uploads folder")
        return
        
    test_image = str(sample_images[0])
    print(f"Testing Dual-Pass OCR on sample image: {test_image}")
    
    result = ocr_service.process_cheque(test_image)
    
    print("\n--- OCR Processing Results ---")
    print(f"Confidence: {result.get('confidence')}")
    print(f"Skew Angle: {result.get('skew_angle')}")
    print(f"Full Text Extracted:\n  {result.get('text')}\n")
    
    fields = result.get('extracted_fields', {})
    print("--- Extracted Structured Fields ---")
    print(f"Payee:           {fields.get('payee')}")
    print(f"Date:            {fields.get('date')}")
    print(f"Amount (Figures):{fields.get('amount_figures')}")
    print(f"Amount (Words):  {fields.get('amount_words')}")
    print(f"Account Number:  {fields.get('account_number')}")
    print(f"Cheque Number:   {fields.get('cheque_number')}")
    print(f"MICR Code:       {fields.get('micr_code')}")
    print(f"Bank Name:       {fields.get('bank_name')}")
    print(f"IFSC Code:       {fields.get('ifsc_code')}")
    print(f"Signature ROI:   {fields.get('signature_roi')}")
    
    print("\n--- Field Details & Confidences ---")
    print(json.dumps(fields.get('field_details', {}), indent=2))
    
    print("\n[OK] Cheque OCR test completed successfully!")

if __name__ == "__main__":
    test_cheque_ocr()
