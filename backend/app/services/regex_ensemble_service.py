import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple


class RegexEnsembleService:
    """
    Multi-Class Regex Ensembling — Layer 3 of the fraud detection pipeline.

    Runs an ensemble of regex patterns against OCR-extracted raw text and
    uses confidence-ranked voting to select the best normalized value for
    each field. Handles all major Indian cheque format variants across
    SBI, Axis, Citibank, IOB, Union Bank, HDFC, ICICI layouts.

    Key responsibilities:
    - Date normalization: DD/MM/YYYY, DDMMYYYY, grid-box digits, DD-MM-YY
    - Amount normalization: ₹ symbols, /-, /=, Indian comma grouping (1,00,000)
    - MICR normalization: E-13B delimiter stripping and field segmentation
    - Date policy validation: stale (>6 months) and future-date (>7 days)
    """

    # ------------------------------------------------------------------ #
    # Date normalization                                                   #
    # ------------------------------------------------------------------ #

    # Each pattern: (regex, group_extractor) → (day, month, year) ints
    _DATE_PATTERNS: List[Tuple[re.Pattern, str]] = [
        # "05/04/2019", "5/4/2019", "05-04-2019"
        (re.compile(r'\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})\b'), "dmy4"),
        # "05/04/19"
        (re.compile(r'\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2})\b'), "dmy2"),
        # "05042019" (8 contiguous digits)
        (re.compile(r'\b(\d{2})(\d{2})(\d{4})\b'), "dmy4_raw"),
        # "050419" (6 contiguous digits)
        (re.compile(r'\b(\d{2})(\d{2})(\d{2})\b'), "dmy2_raw"),
        # Grid-box OCR: "0 5 0 4 2 0 1 9" → 8 spaced single digits
        (re.compile(r'\b(\d)\s+(\d)\s+(\d)\s+(\d)\s+(\d)\s+(\d)\s+(\d)\s+(\d)\b'), "grid8"),
        # Grid-box OCR: "0 5 0 4 1 9" → 6 spaced single digits
        (re.compile(r'\b(\d)\s+(\d)\s+(\d)\s+(\d)\s+(\d)\s+(\d)\b'), "grid6"),
        # "25 September 2023"
        (re.compile(
            r'\b(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|'
            r'jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)'
            r'\s+(\d{4})\b', re.IGNORECASE), "text_month"),
    ]

    _MONTH_MAP = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }

    @classmethod
    def normalize_date(cls, raw_text: str) -> Optional[str]:
        """
        Try each date pattern in confidence order, return first valid
        'DD/MM/YYYY' string. Validates day (1-31) and month (1-12).
        """
        if not raw_text:
            return None

        # Strip common OCR noise around date zones
        text = re.sub(
            r'(?i)\b(date|dd|mm|yyyy|yy|valid|for|months?|upto|only|d\s*d\s*m\s*m\s*y+)\b',
            ' ', raw_text
        )
        text = " ".join(text.split())

        for pattern, mode in cls._DATE_PATTERNS:
            m = pattern.search(text)
            if not m:
                continue

            try:
                if mode == "dmy4":
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                elif mode == "dmy2":
                    d, mo = int(m.group(1)), int(m.group(2))
                    y = 2000 + int(m.group(3))
                elif mode == "dmy4_raw":
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                elif mode == "dmy2_raw":
                    d, mo = int(m.group(1)), int(m.group(2))
                    y = 2000 + int(m.group(3))
                elif mode == "grid8":
                    # "D1 D2 M1 M2 Y1 Y2 Y3 Y4"
                    digits = [int(m.group(i)) for i in range(1, 9)]
                    d = digits[0] * 10 + digits[1]
                    mo = digits[2] * 10 + digits[3]
                    y = digits[4] * 1000 + digits[5] * 100 + digits[6] * 10 + digits[7]
                elif mode == "grid6":
                    digits = [int(m.group(i)) for i in range(1, 7)]
                    d = digits[0] * 10 + digits[1]
                    mo = digits[2] * 10 + digits[3]
                    y = 2000 + digits[4] * 10 + digits[5]
                elif mode == "text_month":
                    d = int(m.group(1))
                    mo = cls._MONTH_MAP.get(m.group(2).lower()[:3], 0)
                    y = int(m.group(3))
                else:
                    continue

                if 1 <= d <= 31 and 1 <= mo <= 12 and 1900 <= y <= 2100:
                    return f"{d:02d}/{mo:02d}/{y:04d}"
            except (ValueError, IndexError):
                continue

        return None

    # ------------------------------------------------------------------ #
    # Amount figures normalization                                         #
    # ------------------------------------------------------------------ #

    _AMOUNT_PATTERNS = [
        # Indian comma format: 50,25,000.00 or 50,25,000/-
        re.compile(r'(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?)'),
        # Plain digits ≥ 3 with optional decimal
        re.compile(r'(\d{3,}(?:\.\d{1,2})?)'),
        # With currency prefix: ₹ 12000 or Rs. 12000
        re.compile(r'(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)', re.IGNORECASE),
    ]

    @classmethod
    def normalize_amount_figures(cls, raw_text: str) -> Optional[Decimal]:
        """
        Extract and normalize the numerical courtesy amount from raw OCR text.
        Returns a Decimal or None. Handles ₹ symbol, /-, Indian comma grouping.
        """
        if not raw_text:
            return None

        cleaned = re.sub(r'[₹$€£\s]', '', str(raw_text))
        cleaned = re.sub(r'[/\\=\-]+$', '', cleaned)   # remove trailing /- etc.
        cleaned = re.sub(r'\.-$', '', cleaned)

        for pat in cls._AMOUNT_PATTERNS:
            m = pat.search(cleaned)
            if m:
                candidate = m.group(1).replace(',', '')
                try:
                    val = Decimal(candidate)
                    if val > 0:
                        return val
                except InvalidOperation:
                    continue

        return None

    # ------------------------------------------------------------------ #
    # MICR ensemble normalization                                          #
    # ------------------------------------------------------------------ #

    @classmethod
    def normalize_micr(cls, raw_text: str) -> Dict[str, Optional[str]]:
        """
        Extract cheque_number (6 digits), micr_code (9 digits), and
        transaction_code (2 digits) from raw MICR OCR text using
        multiple strategies in confidence order.
        """
        if not raw_text:
            return {"cheque_number": None, "micr_code": None, "transaction_code": None}

        # Normalize common OCR confusions
        cleaned = (raw_text
                   .replace('o', '0').replace('O', '0')
                   .replace('I', '1').replace('l', '1')
                   .replace('S', '5').replace('B', '8'))

        # Strategy 1: strip E-13B delimiters (c, ⑆, ⑈, :, |)
        stripped = re.sub(r'[cCabdABD⑆⑈⑉⑇:\'\"|«»\[\]{}()<>\-_\\/=]+', ' ', cleaned)
        raw_tokens = [t for t in stripped.split() if t.isdigit()]

        tokens = []
        for t in raw_tokens:
            if len(t) == 6 or len(t) == 9 or len(t) == 2 or (10 <= len(t) <= 14):
                tokens.append(t)
            elif len(t) == 15:
                tokens.extend([t[:6], t[6:]])
            elif len(t) == 17 or len(t) == 18 or len(t) >= 21:
                tokens.extend([t[:6], t[6:15], t[15:]])
            elif len(t) == 7 and t.startswith('0'):
                tokens.append(t[1:])
            else:
                tokens.append(t)

        results: Dict[str, Optional[str]] = {
            "cheque_number": None,
            "micr_code": None,
            "transaction_code": None,
        }

        # Strategy 1: sequential 4-tuple or 3-tuple
        if len(tokens) >= 3:
            if len(tokens[0]) == 6 and len(tokens[1]) == 9:
                results["cheque_number"] = tokens[0]
                results["micr_code"] = tokens[1]
                if len(tokens) >= 4 and len(tokens[3]) == 2:
                    results["transaction_code"] = tokens[3]
                return results

        # Strategy 2: find by length
        for t in tokens:
            if not results["cheque_number"] and len(t) == 6:
                results["cheque_number"] = t
            elif not results["micr_code"] and len(t) == 9:
                results["micr_code"] = t
            elif not results["transaction_code"] and len(t) == 2:
                results["transaction_code"] = t

        # Strategy 3: regex fallback
        if not results["cheque_number"]:
            m = re.search(r'(?<!\d)(\d{6})(?!\d)', cleaned)
            if m:
                results["cheque_number"] = m.group(1)
        if not results["micr_code"]:
            m = re.search(r'(?<!\d)(\d{9})(?!\d)', cleaned)
            if m:
                results["micr_code"] = m.group(1)

        return results

    # ------------------------------------------------------------------ #
    # Date policy validation                                               #
    # ------------------------------------------------------------------ #

    STALE_DAYS = 180      # 6 months
    FUTURE_MAX_DAYS = 7   # post-dating tolerance

    @classmethod
    def validate_date_policy(cls, date_str: Optional[str]) -> Dict:
        """
        Check whether a normalized date string (DD/MM/YYYY) violates
        CTS-2010 cheque validity policy:
          - Stale: more than 6 months old
          - Future: post-dated by more than 7 days

        Returns a dict with:
          is_stale, is_future_dated, days_from_today, parsed_date, message
        """
        default = {
            "is_stale": False,
            "is_future_dated": False,
            "days_from_today": None,
            "parsed_date": None,
            "message": "Date not available for policy check",
            "fraud_penalty": 0.0,
        }

        if not date_str:
            return default

        try:
            parsed = datetime.strptime(date_str, "%d/%m/%Y").date()
        except ValueError:
            default["message"] = f"Could not parse date '{date_str}' for policy check"
            return default

        today = date.today()
        days_diff = (today - parsed).days  # positive = in the past, negative = future

        result = {
            "is_stale": False,
            "is_future_dated": False,
            "days_from_today": days_diff,
            "parsed_date": date_str,
            "message": "Date is within valid range",
            "fraud_penalty": 0.0,
        }

        if days_diff > cls.STALE_DAYS:
            result["is_stale"] = True
            result["fraud_penalty"] = 25.0
            months_old = round(days_diff / 30.44, 1)
            result["message"] = (
                f"STALE CHEQUE: Dated {date_str} — {months_old} months old "
                f"(limit: 6 months / {cls.STALE_DAYS} days)"
            )
        elif days_diff < -cls.FUTURE_MAX_DAYS:
            result["is_future_dated"] = True
            result["fraud_penalty"] = 20.0
            result["message"] = (
                f"FUTURE-DATED CHEQUE: Dated {date_str} — post-dated by "
                f"{abs(days_diff)} days (tolerance: {cls.FUTURE_MAX_DAYS} days)"
            )

        return result

    # ------------------------------------------------------------------ #
    # Ensemble voter                                                        #
    # ------------------------------------------------------------------ #

    @classmethod
    def ensemble_vote(cls, candidates: List[str], field_type: str) -> Optional[str]:
        """
        Given multiple raw OCR candidates for the same field (e.g. from
        pass-1 zone, pass-2 crop, full-text fallback), run each through
        the appropriate normalizer and return the most common valid result.
        Tie-breaks in favor of the first candidate (highest-priority source).
        """
        results = []
        for candidate in candidates:
            if not candidate:
                continue
            if field_type == "date":
                norm = cls.normalize_date(candidate)
            elif field_type == "amount_figures":
                norm_d = cls.normalize_amount_figures(candidate)
                norm = str(norm_d) if norm_d is not None else None
            else:
                norm = candidate.strip() or None

            if norm:
                results.append(norm)

        if not results:
            return None

        # Majority vote
        from collections import Counter
        counts = Counter(results)
        most_common, _ = counts.most_common(1)[0]
        return most_common
