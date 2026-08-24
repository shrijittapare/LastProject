import cv2
import numpy as np
from paddleocr import PaddleOCR, PPStructure
import json
import re
from pathlib import Path

class OCRService:
    def __init__(self):
        """Initialize PaddleOCR and PPStructure"""
        # Use English model for cheques
        self.ocr = PaddleOCR(
            use_angle_cls=True, 
            lang='en',
            use_gpu=False,
            show_log=False
        )
        
        # Initialize PPStructure for layout analysis
        self.structure = PPStructure(
            show_log=False,
            lang='en',
            use_gpu=False
        )
    
    def preprocess_image(self, image_path: str) -> np.ndarray:
        """Preprocess cheque image for better OCR"""
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Cannot read image: {image_path}")
        
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Simple preprocessing - just return grayscale
        return gray
    
    def process_cheque(self, image_path: str) -> dict:
        """Process cheque image with PaddleOCR"""
        try:
            # Preprocess image
            processed_img = self.preprocess_image(image_path)
            
            # Run OCR
            result = self.ocr.ocr(processed_img, cls=True)
            
            if not result or not result[0]:
                return {
                    "text": "",
                    "confidence": 0.0,
                    "bounding_boxes": "[]"
                }
            
            # Extract text and bounding boxes
            text_parts = []
            bounding_boxes = []
            total_confidence = 0
            count = 0
            
            for line in result[0]:
                box = line[0]
                text_info = line[1]
                text = text_info[0]
                confidence = text_info[1]
                
                text_parts.append(text)
                bounding_boxes.append({
                    "text": text,
                    "box": box,
                    "confidence": confidence
                })
                total_confidence += confidence
                count += 1
            
            full_text = " ".join(text_parts)
            avg_confidence = total_confidence / count if count > 0 else 0
            
            # Use layout analysis for better field extraction
            try:
                extracted_fields = self.extract_fields_with_layout_analysis(image_path)
            except Exception as e:
                print(f"Layout analysis failed, falling back to regex extraction: {str(e)}")
                extracted_fields = self.extract_structured_fields(full_text)
            
            return {
                "text": full_text,
                "confidence": avg_confidence,
                "bounding_boxes": json.dumps(bounding_boxes),
                "extracted_fields": extracted_fields
            }
            
        except Exception as e:
            print(f"OCR Error: {str(e)}")
            return {
                "text": "",
                "confidence": 0.0,
                "bounding_boxes": "[]",
                "extracted_fields": {}
            }
    
    def extract_structured_fields(self, text: str) -> dict:
        """Extract structured fields from OCR text"""
        text_lower = text.lower()
        
        # Extract date (multiple formats)
        date_patterns = [
            r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',  # DD/MM/YYYY or MM/DD/YYYY
            r'\d{4}[/-]\d{1,2}[/-]\d{1,2}',  # YYYY/MM/DD
            r'\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{4}',  # DD Month YYYY
        ]
        date = None
        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date = match.group()
                break
        
        # Extract amount (multiple formats)
        amount_patterns = [
            r'\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?',  # $1,234.56 or 1,234.56
            r'\$?\s*\d+\.\d{2}',  # $123.45
            r'amount[:\s]*\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?',  # Amount: $1,234.56
        ]
        amount = None
        for pattern in amount_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount = match.group()
                break
        
        # Extract account number (10-18 digits)
        account_pattern = r'\b\d{10,18}\b'
        account_match = re.search(account_pattern, text)
        account_number = account_match.group() if account_match else None
        
        # Extract payee (look for "pay to the order of" or similar patterns)
        payee_patterns = [
            r'pay\s+(?:to\s+)?(?:the\s+)?order\s+of\s+([^\n]+)',
            r'payee[:\s]+([^\n]+)',
        ]
        payee = None
        for pattern in payee_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                payee = match.group(1).strip()
                break
        
        return {
            "date": date,
            "amount": amount,
            "account_number": account_number,
            "payee": payee
        }
    
    def extract_fields_with_layout_analysis(self, image_path: str) -> dict:
        """Extract fields using PPStructure layout analysis"""
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Cannot read image: {image_path}")
        
        # Run layout analysis
        structure_result = self.structure(img)
        
        extracted_fields = {
            "date": None,
            "amount": None,
            "account_number": None,
            "payee": None
        }
        
        # Process each detected region
        for region in structure_result:
            region_type = region.get('type', '')
            region_data = region.get('res', [])
            
            # Extract text from this region
            region_text = ""
            if isinstance(region_data, list) and len(region_data) > 0:
                for item in region_data:
                    if isinstance(item, dict) and 'text' in item:
                        region_text += item['text'] + " "
                    elif isinstance(item, list) and len(item) > 1:
                        region_text += item[1][0] + " "
            
            region_text = region_text.strip()
            if not region_text:
                continue
            
            # Try to identify field type based on content and position
            # Date detection
            date_match = re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}', region_text)
            if date_match and not extracted_fields['date']:
                extracted_fields['date'] = date_match.group()
            
            # Amount detection
            amount_match = re.search(r'\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?', region_text)
            if amount_match and not extracted_fields['amount']:
                extracted_fields['amount'] = amount_match.group()
            
            # Account number detection
            account_match = re.search(r'\b\d{10,18}\b', region_text)
            if account_match and not extracted_fields['account_number']:
                extracted_fields['account_number'] = account_match.group()
            
            # Payee detection - look for "pay to the order of" patterns
            payee_match = re.search(r'pay\s+(?:to\s+)?(?:the\s+)?order\s+of\s+([^\n]+)', region_text, re.IGNORECASE)
            if payee_match and not extracted_fields['payee']:
                extracted_fields['payee'] = payee_match.group(1).strip()
        
        return extracted_fields
