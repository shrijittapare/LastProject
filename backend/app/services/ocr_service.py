import cv2
import numpy as np
from paddleocr import PaddleOCR, PPStructure
import json
import re
import threading
from pathlib import Path
from typing import Dict, Optional, Tuple, List
from .forensics_service import ForensicsService

class OCRService:
    """
    Singleton OCR Service using PaddleOCR with advanced cheque preprocessing,
    deskewing, structured field extraction (Amount in Words & Figures, Payee, Date, Account, MICR).
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(OCRService, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if getattr(self, '_initialized', False):
            return

        print("Initializing PaddleOCR and PPStructure engine...")
        # Use English model for cheques
        self.ocr = PaddleOCR(
            use_angle_cls=True,
            lang='en',
            use_gpu=False,
            show_log=False
        )

        try:
            # Initialize PPStructure for layout analysis
            self.structure = PPStructure(
                show_log=False,
                lang='en',
                use_gpu=False
            )
        except Exception as e:
            print(f"PPStructure optional layout initialization skipped: {e}")
            self.structure = None

        self._initialized = True
        print("OCRService initialized successfully as Singleton.")

    def preprocess_image(self, image_path: str) -> Tuple[np.ndarray, float]:
        """
        Preprocess cheque image: Deskewing, shadow removal, and contrast enhancement.
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Cannot read image: {image_path}")

        # Deskew image
        deskewed_img, skew_angle = ForensicsService.deskew_image(img)
        # Enhance for OCR
        enhanced = ForensicsService.enhance_for_ocr(deskewed_img)

        return enhanced, skew_angle

    def process_cheque(self, image_path: str) -> Dict:
        """
        Process cheque image with PaddleOCR and extract structured fields.
        """
        try:
            # Load raw image and preprocessed image
            raw_img = cv2.imread(image_path)
            if raw_img is None:
                raise ValueError(f"Cannot read image at: {image_path}")

            processed_img, skew_angle = self.preprocess_image(image_path)

            # Run OCR
            result = self.ocr.ocr(processed_img, cls=True)

            if not result or not result[0]:
                return {
                    "text": "",
                    "confidence": 0.0,
                    "bounding_boxes": "[]",
                    "extracted_fields": {},
                    "skew_angle": skew_angle
                }

            # Extract text lines and detailed bounding boxes
            text_parts = []
            bounding_boxes = []
            total_confidence = 0
            count = 0

            for line in result[0]:
                box = line[0]
                text_info = line[1]
                text = text_info[0]
                confidence = float(text_info[1])

                text_parts.append(text)
                bounding_boxes.append({
                    "text": text,
                    "box": box,
                    "confidence": round(confidence, 4)
                })
                total_confidence += confidence
                count += 1

            full_text = " ".join(text_parts)
            avg_confidence = total_confidence / count if count > 0 else 0.0

            # Extract structured fields using spatial ROI layout analysis
            extracted_fields = self.extract_structured_fields(full_text, bounding_boxes, raw_img.shape, raw_img=processed_img)

            return {
                "text": full_text,
                "confidence": round(float(avg_confidence), 4),
                "bounding_boxes": json.dumps(bounding_boxes),
                "extracted_fields": extracted_fields,
                "skew_angle": skew_angle
            }

        except Exception as e:
            print(f"OCR Error processing {image_path}: {str(e)}")
            return {
                "text": "",
                "confidence": 0.0,
                "bounding_boxes": "[]",
                "extracted_fields": {},
                "skew_angle": 0.0
            }

    def extract_structured_fields(
        self,
        text: str,
        bounding_boxes: List[Dict],
        img_shape: Tuple,
        raw_img: Optional[np.ndarray] = None
    ) -> Dict:
        """
        Extract structured fields using Spatial Region of Interest (ROI) classification
        calibrated to the Indian CTS-2010 cheque layout:

        Standard Indian cheque zones (normalised coordinates):
        ┌─────────────────────────────────────────────────────────────┐
        │ Bank Header (top-left, cx<0.52, cy<0.30) │ Date (top-right)│
        ├──────────────────────┬──────────────────────────────────────┤
        │ PAY label │  Payee Name (cx 0.15-0.68, cy 0.22-0.42)       │
        ├──────────────────────┴──────────────────────────────────────┤
        │ RUPEES label │ Amount in Words (cx 0.13-0.72, cy 0.35-0.60) │  Amount Box (cx>=0.68)
        ├─────────────────────────────────────────────────────────────┤
        │ Account No (cx<0.58, cy 0.48-0.80)      │ Signature        │
        ├─────────────────────────────────────────────────────────────┤
        │ MICR Band (cy >= 0.80)                                      │
        └─────────────────────────────────────────────────────────────┘

        - Date:            Top-Right  (cy < 0.25, cx >= 0.58)
        - Payee Name:      cy 0.22–0.42, cx 0.15–0.68  (excludes bank header left block)
        - Amount (Words):  cy 0.35–0.62, cx 0.13–0.72
        - Amount (Figures):cy 0.25–0.62, cx >= 0.68
        - Account Number:  cy 0.48–0.80, cx < 0.58
        - MICR Band:       cy >= 0.80
        - Bank Header:     cy < 0.30, cx < 0.52  (excluded from payee)
        """
        h, w = img_shape[:2]
        h = max(h, 1)
        w = max(w, 1)

        # 1. Group detected bounding boxes into geometric cheque zones
        date_boxes = []
        payee_boxes = []
        amount_words_boxes = []
        amount_figures_boxes = []
        account_boxes = []
        micr_boxes = []

        # Bank-header noise keywords — these appear in the top-left block
        BANK_HEADER_RE = re.compile(
            r'(?i)^('
            r'state\s+bank|bank\s+of|sbi|hdfc|icici|axis|pnb|canara|union\s+bank|'
            r'kotak|yes\s+bank|idbi|central\s+bank|indian\s+bank|'
            r'tel[e]?[:.\s]?\d|fax[:.\s]?\d|ph[:.\s]?\d|ifsc|ifs\s+code|'
            r'branch[:.\s]|br[:.\s]|distt?[:.\s]|dist[:.\s]|pin[:.\s]?\d|'
            r'\d{6,}|savings\s+a/?c|current\s+a/?c|prefix|'
            r'valid\s+upto|payable\s+at|multi.city|non.home'
            r').*$'
        )

        for item in bounding_boxes:
            box = item.get("box", [[0, 0], [0, 0], [0, 0], [0, 0]])
            if len(box) >= 3:
                cx = (box[0][0] + box[1][0]) / (2.0 * w)
                cy = (box[0][1] + box[2][1]) / (2.0 * h)
            else:
                cx, cy = 0.5, 0.5

            item_with_pos = {**item, "cx": cx, "cy": cy}

            # Classify into specific spatial cheque regions
            # Priority order matters — check most specific first
            if cy >= 0.80:
                # MICR band (bottom strip)
                micr_boxes.append(item_with_pos)
            elif cy < 0.25 and cx >= 0.58:
                # Date: top-right corner (date box)
                date_boxes.append(item_with_pos)
            elif 0.25 <= cy < 0.62 and cx >= 0.68:
                # Courtesy amount box: right side box
                amount_figures_boxes.append(item_with_pos)
            elif 0.22 <= cy < 0.42 and 0.15 <= cx < 0.68:
                # Payee name: middle strip, excludes bank header (left) and amount box (right)
                payee_boxes.append(item_with_pos)
            elif 0.35 <= cy < 0.62 and 0.13 <= cx < 0.72:
                # Amount in words: below payee, the RUPEES line
                amount_words_boxes.append(item_with_pos)
            elif 0.48 <= cy < 0.80 and cx < 0.58:
                # Account number: lower section, left-center
                account_boxes.append(item_with_pos)

        # Helper to join text sorted top-to-bottom, left-to-right
        def join_boxes(boxes: List[Dict]) -> str:
            sorted_b = sorted(boxes, key=lambda b: (round(b.get("cy", 0), 2), b.get("cx", 0)))
            return " ".join([b.get("text", "") for b in sorted_b]).strip()

        # -------------------------------------------------------------
        # A. DATE EXTRACTION (Top Right Region)
        # -------------------------------------------------------------
        date_raw = join_boxes(date_boxes)
        date = None
        date_search_text = f"{date_raw} {text}" if date_raw else text
        
        # Clean noise words
        cleaned_date_str = re.sub(r'(?i)\b(date|dd|mm|yyyy|months|valid|for|upto|d\s*d\s*m\s*m\s*y\s*y\s*y\s*y)\b', '', date_search_text)
        
        # Format 1: DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY
        m_date = re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b', cleaned_date_str)
        if m_date:
            date = f"{int(m_date.group(1)):02d}/{int(m_date.group(2)):02d}/{m_date.group(3)}"
        else:
            # Format 2: 8 Digits in sequence (DDMMYYYY)
            m_8 = re.search(r'\b(\d{2})(\d{2})(\d{4})\b', cleaned_date_str)
            if m_8:
                date = f"{m_8.group(1)}/{m_8.group(2)}/{m_8.group(3)}"
            else:
                # Format 3: 6-7 Digits in sequence (DDMMYY)
                m_6 = re.search(r'\b(\d{2})(\d{2})(\d{2,3})\b', cleaned_date_str)
                if m_6:
                    yr = '20' + m_6.group(3)[:2] if len(m_6.group(3)) <= 3 else m_6.group(3)
                    date = f"{m_6.group(1)}/{m_6.group(2)}/{yr}"
                else:
                    # Format 4: DD Month YYYY
                    m_mth = re.search(r'\b(\d{1,2})\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{2,4})\b', cleaned_date_str, re.IGNORECASE)
                    if m_mth:
                        date = m_mth.group(0).strip()

        # -------------------------------------------------------------
        # B. PAYEE EXTRACTION (Upper Middle Region)
        # -------------------------------------------------------------
        # Step 1: Filter out label words AND bank-header noise
        PAYEE_LABEL_RE = re.compile(
            r'(?i)^(?:pay\.?le|pay\.?|pay\s+to|a/c\s+payee\s+only|a/c\s+payee|'
            r'account\s+payee|or\s+bearer|bearer|only|ya\s+dhaarak|ya\s+dharak)$'
        )
        filtered_payee_boxes = [
            b for b in payee_boxes
            if not PAYEE_LABEL_RE.match(b.get("text", "").strip())
            and not BANK_HEADER_RE.match(b.get("text", "").strip())
        ]
        payee_raw = join_boxes(filtered_payee_boxes) if filtered_payee_boxes else join_boxes(payee_boxes)
        payee = None
        if payee_raw:
            p_clean = re.sub(r'([a-z])([A-Z])', r'\1 \2', payee_raw)
            # Remove leading PAY / PAY TO labels
            p_clean = re.sub(r'(?i)^\s*(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay\.?le|pay\.?|a/c\s+payee\s+only|a/c\s+payee|account\s+payee)\s*', '', p_clean)
            # Remove trailing noise
            p_clean = re.sub(r'(?i)\s*(?:or\s+bearer|rupees|rs\.?|₹|sum\s+of|\/\-).*$', '', p_clean)
            p_clean = re.sub(r'(?i)\b(?:pay\.?le|pay\.?|only)\b', '', p_clean)
            # Strip out any bank-name tokens that leaked through
            p_clean = re.sub(
                r'(?i)\b(state\s+bank|bank\s+of\s+india|sbi|punjab|shikar|gurdaspur|'
                r'tel\w*|fax\w*|ifsc|ifs\s+code|branch|br\s+tel|distt?|prefix)\b',
                '', p_clean
            )
            p_clean = re.sub(r'[^a-zA-Z0-9\s.,&/\'-]', '', p_clean).strip()
            p_clean = " ".join(p_clean.split())
            if len(p_clean) > 2 and p_clean.lower() not in ['pay', 'only', 'bearer', 'to']:
                payee = p_clean

        # Crop-OCR fallback: directly OCR the payee strip if ROI approach failed
        if not payee and raw_img is not None:
            try:
                # Payee line is typically cy 0.22-0.42 of cheque height, cx 0.15-0.68
                ymin_p = int(0.22 * h)
                ymax_p = int(0.42 * h)
                xmin_p = int(0.15 * w)
                xmax_p = int(0.68 * w)
                crop_pay = raw_img[ymin_p:ymax_p, xmin_p:xmax_p]
                if crop_pay.size > 0:
                    crop_res = self.ocr.ocr(crop_pay, cls=False)
                    if crop_res and crop_res[0]:
                        crop_texts = [l[1][0] for l in crop_res[0]]
                        # Pick longest token sequence that looks like a name
                        for ct in crop_texts:
                            ct_clean = re.sub(r'(?i)\b(pay\.?|pay\s+to|rupees|only|bearer)\b', '', ct).strip()
                            ct_clean = re.sub(r'[^a-zA-Z\s\'-]', '', ct_clean).strip()
                            if len(ct_clean) > 3 and not BANK_HEADER_RE.match(ct_clean):
                                payee = ct_clean
                                break
            except Exception as e:
                print(f"Payee crop-OCR notice: {e}")

        # Full-text regex fallback (last resort)
        if not payee:
            p_match = re.search(r'(?i)(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay)\s+([a-zA-Z0-9\s.,&/\'-]+?)(?:or\s+bearer|rupees|sum\s+of|\n|\$|₹|rs|\d{2,})', text)
            if p_match:
                candidate = p_match.group(1).strip()
                if len(candidate) > 2 and candidate.lower() not in ['to', 'the', 'order', 'bearer', 'only']:
                    payee = candidate

        # -------------------------------------------------------------
        # C. AMOUNT IN WORDS EXTRACTION (Middle Region)
        # -------------------------------------------------------------
        words_raw = join_boxes(amount_words_boxes)
        amount_words = None
        if words_raw:
            w_clean = re.sub(r'([a-z])([A-Z])', r'\1 \2', words_raw)
            w_clean = re.sub(r'(?i)^\s*(?:rupees|rupee|the\s+sum\s+of|sum\s+of|pay)\s*', '', w_clean)
            w_clean = re.sub(r'(?i)\s*(?:only|\/\-|\/=|bearer).*$', '', w_clean)
            w_clean = re.sub(r'[^a-zA-Z\s]', ' ', w_clean).strip()
            num_keywords = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
                            'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen',
                            'eighteen', 'nineteen', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy',
                            'eighty', 'ninety', 'hundred', 'thousand', 'lakh', 'lac', 'lakhs', 'crore', 'crores', 'million']
            if any(k in w_clean.lower().split() for k in num_keywords):
                amount_words = " ".join(w_clean.split())

        # Fallback to full-text amount in words pattern
        if not amount_words:
            w_match = re.search(r'(?i)(?:rupees|the\s+sum\s+of|sum\s+of)\s+([a-zA-Z\s]+?)(?:only|\/\-|\/=|\d|$)', text)
            if w_match:
                candidate = w_match.group(1).strip()
                if any(w in candidate.lower() for w in ['thousand', 'hundred', 'lakh', 'lac', 'crore', 'million', 'twenty', 'thirty', 'fifty', 'one', 'two', 'three']):
                    amount_words = candidate

        # -------------------------------------------------------------
        # D. COURTESY AMOUNT (FIGURES) EXTRACTION (Middle-Right Box)
        # -------------------------------------------------------------
        figures_raw = join_boxes(amount_figures_boxes)
        amount_figures = None

        def _parse_best_amount(raw_text: str) -> Optional[str]:
            """
            Multi-strategy amount parser — handles both comma-formatted Indian
            amounts (50,25,000) and no-comma OCR output (5025000).

            Strategy order (most specific → most general):
              1. Comma-formatted Indian number: 50,25,000 or 1,00,000
              2. Plain digit sequence of ≥4 digits: 5025000
              3. 3-digit number preceded by currency symbol (e.g. ₹502 edge case)
            Returns the best candidate or None.
            """
            if not raw_text:
                return None

            # Normalise: remove currency symbols, spaces, trailing /- or /=
            cleaned = re.sub(r'[₹$€£\s]', '', raw_text)
            cleaned = re.sub(r'[/\\=\-]+$', '', cleaned)

            # Strategy 1 — Indian comma-separated format (requires at least one comma)
            m1 = re.search(r'(\d{1,3}(?:,\d{2,3})+(?:\.\d{2})?)', cleaned)
            if m1:
                return m1.group(1)

            # Strategy 2 — Plain digits ≥ 4 (no commas, e.g. OCR dropped separators)
            m2 = re.search(r'(\d{4,}(?:\.\d{2})?)', cleaned)
            if m2:
                val = m2.group(1)
                # Re-format to Indian comma style for consistency
                num_part = val.split('.')[0]
                dec_part = val[len(num_part):]  # includes dot if present
                # Insert Indian commas: last 3, then pairs
                if len(num_part) > 3:
                    last3 = num_part[-3:]
                    rest = num_part[:-3]
                    groups = [rest[max(0, i - 2):i] for i in range(len(rest), 0, -2)]
                    groups.reverse()
                    num_formatted = ','.join(groups) + ',' + last3
                else:
                    num_formatted = num_part
                return num_formatted + dec_part

            # Strategy 3 — Any number ≥ 2 digits (last resort, small amounts)
            m3 = re.search(r'(\d{2,}(?:\.\d{2})?)', cleaned)
            if m3 and len(m3.group(1)) >= 2:
                return m3.group(1)

            return None

        # Apply parser to ROI-detected text
        if figures_raw:
            amount_figures = _parse_best_amount(figures_raw)

        # Fallback to full text amount patterns
        if not amount_figures:
            # Try currency-symbol-anchored patterns first (most reliable)
            anchor_patterns = [
                r'(?:rs\.?|inr|₹|\$)\s*([\d,]+(?:\.\d{2})?)',
                r'(?:amount|sum\s+of)\s*[:=-]?\s*(?:rs\.?|inr|₹|\$)?\s*([\d,]+(?:\.\d{2})?)',
                r'\b(\d{1,3}(?:,\d{2,3})+(?:\.\d{2})?)\b',   # comma-formatted
                r'\b(\d{5,}(?:\.\d{2})?)\b',                   # plain long digits
            ]
            for pattern in anchor_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    candidate = _parse_best_amount(match.group(1))
                    if candidate:
                        amount_figures = candidate
                        break

        # Targeted ROI Crop OCR fallback for Amount Box if still missing
        if not amount_figures and raw_img is not None:
            try:
                # Crop Courtesy Amount Box (Middle Right: y: 25-62%, x: 68-98%)
                ymin_c = int(0.25 * h)
                ymax_c = int(0.62 * h)
                xmin_c = int(0.68 * w)
                xmax_c = int(0.98 * w)
                crop_box = raw_img[ymin_c:ymax_c, xmin_c:xmax_c]
                if crop_box.size > 0:
                    crop_res = self.ocr.ocr(crop_box, cls=False)
                    if crop_res and crop_res[0]:
                        crop_text = " ".join([l[1][0] for l in crop_res[0]])
                        print(f"[AmountCrop] Raw crop OCR text: {crop_text!r}")
                        amount_figures = _parse_best_amount(crop_text)
            except Exception as e:
                print(f"Targeted amount crop notice: {e}")

        # -------------------------------------------------------------
        # E. ACCOUNT NUMBER EXTRACTION (Lower-Left / Middle)
        # -------------------------------------------------------------
        account_raw = join_boxes(account_boxes)
        account_number = None
        if account_raw:
            m_acc = re.search(r'\b(\d{9,18})\b', account_raw)
            if m_acc:
                account_number = m_acc.group(1).strip()

        # Fallback to full text account number search
        if not account_number:
            acc_match = re.search(r'(?i)(?:a/c\s*no\.?|ac\s*no\.?|account\s*no\.?|account\s*number)\s*[:.-]?\s*(\d{9,18})', text)
            if acc_match:
                account_number = acc_match.group(1).strip()
            else:
                gen_match = re.search(r'\b(\d{10,18})\b', text)
                if gen_match:
                    account_number = gen_match.group(1).strip()

        # -------------------------------------------------------------
        # F. MICR BAND (Bottom 22%)
        # -------------------------------------------------------------
        micr_raw = join_boxes(micr_boxes)
        if not micr_raw:
            bottom_b = [b for b in bounding_boxes if b.get("box", [[0, 0]])[0][1] > (h * 0.78)]
            if bottom_b:
                micr_raw = " ".join([b.get("text", "") for b in bottom_b])

        return {
            "date": date,
            "amount": amount_figures,
            "amount_figures": amount_figures,
            "amount_words": amount_words,
            "account_number": account_number,
            "payee": payee,
            "micr_raw": micr_raw or text
        }
