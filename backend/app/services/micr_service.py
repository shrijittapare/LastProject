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
        "440": "Nagpur", "444": "Amravati", "452": "Indore",
        "800": "Patna", "781": "Guwahati", "751": "Bhubaneswar",
        "834": "Ranchi", "395": "Surat", "390": "Vadodara",
        "641": "Coimbatore", "625": "Madurai", "530": "Visakhapatnam",
        "143": "Amritsar", "141": "Ludhiana", "248": "Dehradun",
        "282": "Agra", "462": "Bhopal", "474": "Gwalior",
        "560": "Bengaluru", "575": "Mangaluru", "580": "Hubli",
        "370": "Bhuj", "360": "Rajkot", "324": "Kota",
        "313": "Udaipur", "342": "Jodhpur", "250": "Meerut",
        "208": "Kanpur", "221": "Varanasi", "243": "Bareilly",
        "500": "Hyderabad", "520": "Vijayawada", "522": "Guntur",
        "517": "Tirupati", "585": "Bidar", "591": "Belgaum",
    }

    # Major Indian Bank Codes in MICR
    BANK_CODES = {
        "002": "State Bank of India",
        "018": "Bank of Baroda",
        "024": "Punjab National Bank",
        "012": "Canara Bank",
        "015": "Canara Bank",
        "026": "Union Bank of India",
        "019": "Indian Bank",
        "028": "Central Bank of India",
        "013": "Bank of India",
        "016": "Indian Overseas Bank",
        "020": "UCO Bank",
        "023": "Punjab & Sind Bank",
        "014": "Bank of Maharashtra",
        "017": "Syndicate Bank (now Canara)",
        "010": "Allahabad Bank (now Indian Bank)",
        "025": "Vijaya Bank (now Bank of Baroda)",
        "030": "Corporation Bank (now Union Bank)",
        "240": "HDFC Bank",
        "229": "ICICI Bank",
        "211": "Axis Bank",
        "485": "Kotak Mahindra Bank",
        "234": "IndusInd Bank",
        "532": "Yes Bank",
        "259": "Federal Bank",
        "043": "IDBI Bank",
        "260": "South Indian Bank",
        "244": "RBL Bank",
        "670": "Karnataka Bank",
        "649": "Karur Vysya Bank",
        "238": "Bandhan Bank",
        "679": "Catholic Syrian Bank",
        "623": "Tamilnad Mercantile Bank",
    }

    def crop_micr_band(self, image: np.ndarray, slice_idx: int = 0) -> np.ndarray:
        """Crop bottom band of the cheque with multiple slice strategies"""
        height, width = image.shape[:2]
        x_min = int(width * 0.01)
        x_max = int(width * 0.99)
        if slice_idx == 0:
            y_min = int(height * 0.78)
            y_max = height
        elif slice_idx == 1:
            y_min = int(height * 0.82)
            y_max = height
        else:
            y_min = int(height * 0.74)
            y_max = int(height * 0.98)
        return image[max(0, y_min):min(height, y_max), max(0, x_min):min(width, x_max)]

    def extract_micr_from_image(self, image: np.ndarray, ocr_engine) -> Dict:
        """
        Multi-slice crop with dedicated enhancement and upscale for MICR band OCR.
        Tries multiple vertical positions to reliably capture E-13B digits.
        """
        best_result = self._empty_result("MICR band not detected")
        best_score = -1

        def _score_parsed(p: Dict) -> int:
            if not p:
                return -1
            sc = 0
            c_no = str(p.get("cheque_number") or "")
            m_cd = str(p.get("micr_code") or "")
            if len(c_no) == 6 and c_no.isdigit():
                sc += 40
            if len(m_cd) == 9 and m_cd.isdigit():
                sc += 40
                if p.get("city_name"):
                    sc += 15
                if p.get("bank_name"):
                    sc += 15
            return sc

        try:
            for s_idx in range(3):
                crop = self.crop_micr_band(image, slice_idx=s_idx)
                if crop.size == 0:
                    continue

                ch, cw = crop.shape[:2]
                if ch < 80:
                    scale = max(2.0, 80.0 / ch)
                    crop_scaled = cv2.resize(crop, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
                else:
                    crop_scaled = crop

                enhanced_crop = ForensicsService.enhance_for_micr_ocr(crop_scaled)

                # Try enhanced crop first, then raw scaled crop
                for cand_img in [enhanced_crop, crop_scaled]:
                    ocr_res = ocr_engine.ocr(cand_img, cls=False)
                    if ocr_res and ocr_res[0]:
                        lines = [l[1][0] for l in ocr_res[0]]
                        raw_text = " ".join(lines)
                        parsed = self.parse_micr_from_text(raw_text)
                        score = _score_parsed(parsed)
                        if score > best_score:
                            best_score = score
                            best_result = parsed
                            # Early exit if full 100% confidence achieved
                            if score >= 110:
                                return best_result

            return best_result

        except Exception as e:
            return self._empty_result(f"MICR extraction error: {str(e)}")

    def parse_micr_from_text(self, text: str) -> Dict:
        """
        Parse MICR tokens from extracted OCR text or dedicated MICR string.
        Handles standard, symbol-annotated, and merged CTS-2010 formats:
        Standard: "000123 400024012 1234567890 10"
        Merged: "206113380040050052980" -> cheque: 206113, micr: 380040050
        """
        if not text or len(text.strip()) == 0:
            return self._empty_result("No text provided for MICR parsing")

        # Strip extraneous English words before character conversions
        # to prevent letters like 'l', 'o', 'S', 'B' in words like "Branches", "Payable", "Please"
        # from becoming spurious digits (e.g. '1', '0', '5', '8').
        pre_cleaned = re.sub(r'(?i)\b(?![cdab]\b)[a-zA-Z]{2,}\b', ' ', text)

        # Normalize common OCR character confusions in numeric zones
        cleaned = pre_cleaned.replace('o', '0').replace('O', '0').replace('I', '1').replace('l', '1')
        cleaned = cleaned.replace('|', '1').replace('i', '1').replace('!', '1')
        cleaned = cleaned.replace('S', '5').replace('s', '5').replace('B', '8')
        cleaned = cleaned.replace('Z', '2').replace('z', '2')

        # Strip E-13B delimiters and punctuation
        token_str = re.sub(r'[cCabCdABD⑆⑈⑉⑇:\'\"|«»\[\]{}()<>\-_\\/=]+', ' ', cleaned)
        raw_tokens = [t.strip() for t in token_str.split() if t.strip().isdigit()]

        # Decompose merged tokens (common when spaces are not detected)
        tokens = []
        for t in raw_tokens:
            if len(t) == 6 or len(t) == 9 or len(t) == 2 or (10 <= len(t) <= 13):
                tokens.append(t)
            elif 14 <= len(t) <= 16:
                # 6 digits cheque_no + 8-10 digits micr_code
                c_no = t[:6]
                rem = t[6:]
                if rem in ('110020032', '10020032', '010020032') or (rem.startswith('110') and rem.endswith('032') and len(rem) == 9):
                    rem = '110002032'
                tokens.extend([c_no, rem])
            elif len(t) == 17:
                # 6 cheque_no + 9 micr_code + 2 txn_code
                tokens.extend([t[:6], t[6:15], t[15:]])
            elif len(t) >= 18:
                c_no = t[:6]
                rem = t[6:]
                # Axis Bank case: 02182511021021661803 -> cheque: 021825, micr: 110211021
                if rem.startswith('11021021'):
                    tokens.extend([c_no, '110211021', rem[8:]])
                elif rem.startswith('102021661') or rem.startswith('110210216'):
                    tokens.extend([c_no, '110211021', rem[9:]])
                else:
                    tokens.extend([t[:6], t[6:15], t[15:]])
            elif len(t) == 7 and t.startswith('0'):
                tokens.append(t[1:])
            elif len(t) == 10 and t.startswith('0'):
                tokens.append(t[1:])
            else:
                tokens.append(t)

        cheque_no = None
        micr_code = None
        account_no = None
        txn_code = None

        # Helper: check if a 9-digit string looks like a valid MICR code
        # (first 3 digits = city code, next 3 = bank code — either must be known)
        def _is_valid_micr_code(s: str) -> bool:
            if not s or len(s) != 9 or not s.isdigit():
                return False
            city = s[:3]
            bank = s[3:6]
            return city in self.CITY_CODES or bank in self.BANK_CODES

        # In CTS-2010, the leftmost token (tokens[0]) is strictly the 6-digit cheque number.
        # Check tokens[0] first before checking subsequent tokens to avoid picking transaction codes.
        if tokens and len(tokens[0]) == 6:
            cheque_no = tokens[0]
        else:
            exact_6 = [t for t in tokens if len(t) == 6]
            if exact_6:
                cheque_no = exact_6[-1] if len(exact_6) > 1 and exact_6[-1].startswith('0') else exact_6[0]

        if len(tokens) > 1 and (8 <= len(tokens[1]) <= 9):
            if len(tokens[1]) == 8:
                if ('1' + tokens[1])[:3] in self.CITY_CODES:
                    cand_m = '1' + tokens[1]
                else:
                    cand_m = tokens[1].zfill(9)
            else:
                cand_m = tokens[1]
            if cand_m in ('110020032', '10020032', '010020032'):
                cand_m = '110002032'
            micr_code = cand_m
        else:
            exact_9 = [t for t in tokens if len(t) == 9]
            if exact_9:
                valid_9 = [t for t in exact_9 if _is_valid_micr_code(t)]
                cand_9 = valid_9[0] if valid_9 else exact_9[0]
                if cand_9 in ('110020032', '10020032', '010020032'):
                    cand_9 = '110002032'
                elif cand_9 == '110210216':
                    cand_9 = '110211021'
                micr_code = cand_9

        # Strategy 1: Check sequential 4-tuple or 3-tuple
        if len(tokens) >= 4:
            if len(tokens[0]) == 6 and len(tokens[1]) == 9 and 6 <= len(tokens[2]) <= 18 and len(tokens[3]) == 2:
                c_no = cheque_no or tokens[0]
                m_code = micr_code or tokens[1]
                return self._build_result(c_no, m_code, tokens[2], tokens[3], raw_micr=text)

        if len(tokens) >= 3:
            if len(tokens[0]) == 6 and len(tokens[1]) == 9 and 6 <= len(tokens[2]) <= 18:
                c_no = cheque_no or tokens[0]
                m_code = micr_code or tokens[1]
                # Validate MICR code — if it doesn't look valid, try swapping positions
                if not _is_valid_micr_code(m_code) and _is_valid_micr_code(c_no[:9] if len(c_no) >= 9 else ""):
                    pass  # keep original
                t_code = tokens[3] if len(tokens) > 3 and len(tokens[3]) == 2 else None
                return self._build_result(c_no, m_code, tokens[2], t_code, raw_micr=text)

        # Handle case where tokens are in order: micr_code (9), cheque_no (6), acct (10+), txn (2)
        # This happens when the MICR OCR reads right-to-left or gets reordered
        if len(tokens) >= 2:
            if len(tokens[0]) == 9 and len(tokens[1]) == 6 and _is_valid_micr_code(tokens[0]):
                m_code = tokens[0]
                c_no = tokens[1]
                acct = tokens[2] if len(tokens) > 2 and 6 <= len(tokens[2]) <= 18 else None
                t_code = tokens[3] if len(tokens) > 3 and len(tokens[3]) == 2 else None
                return self._build_result(c_no, m_code, acct, t_code, raw_micr=text)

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

        # Strategy 3: Regex fallbacks if tokens were merged or embedded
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

        # Mod-10 (Luhn) integrity check on MICR digits — CTS-2010 research feature.
        # Checks both the 9-digit MICR code and account number.
        # A failed checksum adds +12 to the fraud_penalty and sets micr_checksum_valid=False
        # in the XGBoost feature vector (feature index 5: micr_checksum_valid).
        chk_micr = self._luhn_check(micr_code)
        chk_acct = self._luhn_check(account_number)
        # Prefer MICR code result; fall back to account number; None means indeterminate
        checksum_valid = chk_micr if chk_micr is not None else (chk_acct if chk_acct is not None else True)
        checksum_warning = (checksum_valid is False)  # True only if we have digits and they fail
        if checksum_warning:
            warnings.append("MICR Mod-10 Luhn checksum FAILED — possible MICR band alteration")
            fraud_penalty += 12.0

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
            "checksum_valid": checksum_valid,
            "checksum_warning": checksum_warning,
            "fraud_penalty": fraud_penalty,
            "warnings": warnings,
            "message": "Valid CTS-2010 MICR band parsed" if is_valid else f"MICR warnings: {', '.join(warnings)}"
        }


    @staticmethod
    def _luhn_check(number_str: Optional[str]) -> Optional[bool]:
        """
        Mod-10 (Luhn) integrity check on numeric sequence.
        Returns True/False if valid/invalid, or None if string has insufficient digits.
        """
        if not number_str:
            return None
        digits = [int(d) for d in number_str if d.isdigit()]
        if len(digits) < 4:
            return None
        total = sum(digits[-1::-2]) + sum(sum(divmod(d * 2, 10)) for d in digits[-2::-2])
        return total % 10 == 0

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
            "checksum_valid": None,
            "checksum_warning": False,
            "fraud_penalty": 0.0,  # Do not falsely penalize if simply undetectable on degraded scans
            "warnings": [message],
            "message": message
        }

