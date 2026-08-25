import re
import cv2
import numpy as np
from typing import Dict, Optional, Tuple, List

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
        "31": "Demand Draft (At Par)"
    }

    def crop_micr_band(self, image: np.ndarray) -> np.ndarray:
        """Crop bottom 18% of the cheque where MICR band is located"""
        height, width = image.shape[:2]
        ymin = int(height * 0.82)
        ymax = height
        return image[ymin:ymax, 0:width]

    def parse_micr_from_text(self, text: str) -> Dict:
        """
        Parse MICR tokens from extracted OCR text or dedicated MICR string.
        Standard format: "c000123c 400024012: 0123456789c 10" or "000123 400024012 0123456789 10"
        """
        if not text:
            return self._empty_result("No text provided for MICR parsing")

        # Clean noise characters while preserving digits and delimiters
        cleaned = text.replace('o', '0').replace('O', '0').replace('I', '1').replace('l', '1')

        # Pattern 1: Exact CTS-2010 4-segment pattern
        # [Cheque No (6 digits)] [MICR Code (9 digits)] [Account No (6-18 digits)] [Txn Code (2 digits)]
        cts_pattern = r'(?:\b|["\'c|⑆])(\d{6})(?:\b|["\'c|⑆])\s*[:⑈]?\s*(\d{9})\s*[:⑈]?\s*(\d{6,18})\s*[:⑈]?\s*(\d{2})\b'
        match = re.search(cts_pattern, cleaned)

        if match:
            cheque_no, micr_code, account_no, txn_code = match.groups()
            return self._build_result(cheque_no, micr_code, account_no, txn_code, raw_micr=match.group(0))

        # Pattern 2: Relaxed 3-4 block search
        # Find 6-digit cheque number and 9-digit MICR code anywhere in bottom text
        cheque_no_match = re.search(r'\b\d{6}\b', cleaned)
        micr_code_match = re.search(r'\b\d{9}\b', cleaned)
        account_no_match = re.search(r'\b\d{10,18}\b', cleaned)
        txn_match = re.search(r'\b(10|11|12|13|29|30|31)\b', cleaned)

        cheque_no = cheque_no_match.group(0) if cheque_no_match else None
        micr_code = micr_code_match.group(0) if micr_code_match else None
        account_no = account_no_match.group(0) if account_no_match else None
        txn_code = txn_match.group(0) if txn_match else None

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
        """Validate components and generate structured result"""
        city_code = micr_code[:3] if micr_code and len(micr_code) == 9 else None
        bank_code = micr_code[3:6] if micr_code and len(micr_code) == 9 else None
        branch_code = micr_code[6:9] if micr_code and len(micr_code) == 9 else None

        is_valid = bool(cheque_number and micr_code and len(micr_code) == 9)
        fraud_penalty = 0.0
        warnings = []

        if not cheque_number:
            warnings.append("Cheque number missing from MICR band")
            fraud_penalty += 15.0

        if not micr_code or len(micr_code) != 9:
            warnings.append("Invalid or missing 9-digit MICR code")
            fraud_penalty += 20.0

        txn_desc = self.CTS_TRANSACTION_CODES.get(transaction_code, "Standard Transaction") if transaction_code else None

        return {
            "is_valid": is_valid,
            "raw_micr": raw_micr,
            "cheque_number": cheque_number,
            "micr_code": micr_code,
            "city_code": city_code,
            "bank_code": bank_code,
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
            "bank_code": None,
            "branch_code": None,
            "account_number": None,
            "transaction_code": None,
            "transaction_type": None,
            "fraud_penalty": 15.0,
            "warnings": [message],
            "message": message
        }
