import re
import cv2
import numpy as np
from typing import Dict, Optional, Tuple, List
from .forensics_service import ForensicsService

class MICRService:
    """
    MICR (Magnetic Ink Character Recognition) and CTS-2010 Cheque Parser.
    Extracts and validates Cheque Number, 9-digit MICR Code, Account Number,
    and Transaction Code from the cheque's MICR band.
    """

    # Known CTS-2010 Transaction codes in India
    CTS_TRANSACTION_CODES = {
        "10": "Savings Account Cheque",
        "11": "Current Account Cheque",
        "12": "Overdraft / Cash Credit Cheque",
        "13": "Demand Draft / Banker's Cheque",
        "29": "Current Account Cheque (At Par)",
        "30": "Savings Account Cheque (At Par)",
        "31": "Demand Draft (At Par)",
        "09": "Dividend Warrant",
        "14": "Gift Cheque",
        "15": "Interest Warrant"
    }

    # Major Indian City Codes in MICR
    CITY_CODES = {
        "110": "New Delhi", "400": "Mumbai", "560": "Bengaluru",
        "600": "Chennai", "700": "Kolkata", "500": "Hyderabad",
        "380": "Ahmedabad", "411": "Pune", "302": "Jaipur",
        "226": "Lucknow", "160": "Chandigarh", "682": "Kochi",
        "440": "Nagpur", "452": "Indore", "800": "Patna",
        "781": "Guwahati", "751": "Bhubaneswar", "834": "Ranchi",
        "395": "Surat", "390": "Vadodara", "641": "Coimbatore",
        "625": "Madurai", "530": "Visakhapatnam", "143": "Amritsar",
        "141": "Ludhiana", "248": "Dehradun", "282": "Agra"
    }

    # Major Indian Bank Codes in MICR
    BANK_CODES = {
        "002": "State Bank of India",
        "018": "Bank of Baroda",
        "024": "Punjab National Bank",
        "012": "Canara Bank",
        "026": "Union Bank of India",
        "019": "Indian Bank",
        "028": "Central Bank of India",
        "013": "Bank of India",
        "016": "Indian Overseas Bank",
        "020": "UCO Bank",
        "023": "Punjab & Sind Bank",
        "240": "HDFC Bank",
        "229": "ICICI Bank",
        "211": "Axis Bank",
        "485": "Kotak Mahindra Bank",
        "234": "IndusInd Bank",
        "532": "Yes Bank",
        "259": "Federal Bank",
        "043": "IDBI Bank",
        "260": "South Indian Bank",
        "244": "RBL Bank"
    }

    def crop_micr_band(self, image: np.ndarray) -> np.ndarray:
        """Crop bottom 18% of the cheque where MICR band is located"""
        height, width = image.shape[:2]
        ymin = int(height * 0.80)
        ymax = height
        return image[ymin:ymax, 0:width]

    def extract_micr_from_image(self, image: np.ndarray, ocr_engine) -> Dict:
        """
        Crop the MICR band, apply dedicated high-contrast MICR enhancement,
        run targeted OCR, and parse structured CTS-2010 fields.
        """
        try:
            crop = self.crop_micr_band(image)
            if crop.size == 0:
                return self._empty_result("MICR crop region empty")

            enhanced_crop = ForensicsService.enhance_for_micr_ocr(crop)

            # Run OCR on enhanced MICR strip
            ocr_res = ocr_engine.ocr(enhanced_crop, cls=False)
            if not ocr_res or not ocr_res[0]:
                # Fall back to raw crop
                ocr_res = ocr_engine.ocr(crop, cls=False)

            if not ocr_res or not ocr_res[0]:
                return self._empty_result("No text detected in MICR strip")

            lines = [l[1][0] for l in ocr_res[0]]
            raw_text = " ".join(lines)

            # Clean and parse text
            return self.parse_micr_from_text(raw_text)

        except Exception as e:
            return self._empty_result(f"MICR extraction error: {str(e)}")

    def parse_micr_from_text(self, text: str) -> Dict:
        """
        Parse MICR tokens from extracted OCR text or dedicated MICR string.
        Handles both standard and symbol-annotated CTS-2010 formats:
        Standard: "000123 400024012 1234567890 10"
        Delimited: "c000123c 400024012: 1234567890c 10" or "⑆000123⑆ 400024012⑈ 1234567890⑆ 10"
        """
        if not text or len(text.strip()) == 0:
            return self._empty_result("No text provided for MICR parsing")

        # Normalize common OCR character confusions in numeric zones
        cleaned = text.replace('o', '0').replace('O', '0').replace('I', '1').replace('l', '1')
        cleaned = cleaned.replace('S', '5').replace('s', '5').replace('B', '8')

        # Strategy 1: Extract all digit sequences after stripping E-13B delimiters (c, a, b, d, ⑆, ⑈, ⑉, ⑇, :, ', ", |)
        token_str = re.sub(r'[cCabCd⑆⑈⑉⑇:\'\"|]+', ' ', cleaned)
        tokens = [t.strip() for t in token_str.split() if t.strip().isdigit()]

        cheque_no = None
        micr_code = None
        account_no = None
        txn_code = None

        # Check sequential 4-tuple or 3-tuple
        if len(tokens) >= 4:
            if len(tokens[0]) == 6 and len(tokens[1]) == 9 and 6 <= len(tokens[2]) <= 18 and len(tokens[3]) == 2:
                return self._build_result(tokens[0], tokens[1], tokens[2], tokens[3], raw_micr=text)

        if len(tokens) >= 3:
            if len(tokens[0]) == 6 and len(tokens[1]) == 9 and 6 <= len(tokens[2]) <= 18:
                t_code = tokens[3] if len(tokens) > 3 and len(tokens[3]) == 2 else None
                return self._build_result(tokens[0], tokens[1], tokens[2], t_code, raw_micr=text)

        # Strategy 2: Search by token lengths individually
        for t in tokens:
            if not cheque_no and len(t) == 6:
                cheque_no = t
            elif not micr_code and len(t) == 9:
                micr_code = t
            elif not account_no and 10 <= len(t) <= 18:
                account_no = t
            elif not txn_code and len(t) == 2 and t in self.CTS_TRANSACTION_CODES:
                txn_code = t

        # Strategy 3: Regex fallbacks if tokens were merged
        if not cheque_no:
            m_c = re.search(r'(?:^|[^\d])(\d{6})(?:[^\d]|$)', cleaned)
            if m_c:
                cheque_no = m_c.group(1)

        if not micr_code:
            m_m = re.search(r'(?:^|[^\d])(\d{9})(?:[^\d]|$)', cleaned)
            if m_m:
                micr_code = m_m.group(1)

        if not account_no:
            m_a = re.search(r'(?:^|[^\d])(\d{10,18})(?:[^\d]|$)', cleaned)
            if m_a:
                account_no = m_a.group(1)

        if not txn_code:
            m_t = re.search(r'(?:^|[^\d])(10|11|12|13|29|30|31|09|14|15)(?:[^\d]|$)', cleaned)
            if m_t:
                txn_code = m_t.group(1)

        if cheque_no or micr_code or account_no:
            return self._build_result(cheque_no, micr_code, account_no, txn_code, raw_micr=text)

        return self._empty_result("No valid MICR format detected")

    def _build_result(
        self,
        cheque_number: Optional[str],
        micr_code: Optional[str],
        account_number: Optional[str],
        transaction_code: Optional[str],
        raw_micr: str = ""
    ) -> Dict:
        """Validate components, resolve city/bank names, and generate structured result"""
        city_code = micr_code[:3] if micr_code and len(micr_code) == 9 else None
        bank_code = micr_code[3:6] if micr_code and len(micr_code) == 9 else None
        branch_code = micr_code[6:9] if micr_code and len(micr_code) == 9 else None

        city_name = self.CITY_CODES.get(city_code) if city_code else None
        bank_name = self.BANK_CODES.get(bank_code) if bank_code else None

        is_valid = bool(cheque_number and micr_code and len(micr_code) == 9)
        fraud_penalty = 0.0
        warnings = []

        if not cheque_number:
            warnings.append("Cheque number missing from MICR band")
            fraud_penalty += 10.0

        if not micr_code or len(micr_code) != 9:
            warnings.append("Invalid or missing 9-digit MICR code")
            fraud_penalty += 15.0

        txn_desc = self.CTS_TRANSACTION_CODES.get(transaction_code, "Standard Transaction") if transaction_code else None

        return {
            "is_valid": is_valid,
            "raw_micr": raw_micr,
            "cheque_number": cheque_number,
            "micr_code": micr_code,
            "city_code": city_code,
            "city_name": city_name,
            "bank_code": bank_code,
            "bank_name": bank_name,
            "branch_code": branch_code,
            "account_number": account_number,
            "transaction_code": transaction_code,
            "transaction_type": txn_desc,
            "fraud_penalty": fraud_penalty,
            "warnings": warnings,
            "message": "Valid CTS-2010 MICR band parsed" if is_valid else f"MICR warnings: {', '.join(warnings)}"
        }

    def _empty_result(self, message: str) -> Dict:
        return {
            "is_valid": False,
            "raw_micr": "",
            "cheque_number": None,
            "micr_code": None,
            "city_code": None,
            "city_name": None,
            "bank_code": None,
            "bank_name": None,
            "branch_code": None,
            "account_number": None,
            "transaction_code": None,
            "transaction_type": None,
            "fraud_penalty": 0.0,  # Do not falsely penalize if simply undetectable on degraded scans
            "warnings": [message],
            "message": message
        }
