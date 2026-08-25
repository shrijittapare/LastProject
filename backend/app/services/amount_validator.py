import re
from typing import Dict, Optional, Tuple

class AmountValidator:
    """
    NLP and Rule-based parser for converting both Indian (Lakh, Crore)
    and International (Million, Billion) legal amount words into numbers,
    and cross-validating with numerical courtesy amount figures.
    """

    UNITS = {
        'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4,
        'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
        'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
        'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
        'eighteen': 18, 'nineteen': 19
    }

    TENS = {
        'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50,
        'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90
    }

    SCALES = {
        'hundred': 100,
        'thousand': 1000,
        'lakh': 100000,
        'lac': 100000,
        'lakhs': 100000,
        'lacs': 100000,
        'million': 1000000,
        'crore': 10000000,
        'crores': 10000000,
        'billion': 1000000000
    }

    # Stop words to ignore during amount words parsing
    STOP_WORDS = {
        'rupees', 'rupee', 'rs', 'inr', 'dollars', 'dollar', 'usd',
        'only', 'and', 'the', 'sum', 'of', 'cents', 'paise', 'paisa',
        'exact', 'pay', 'bearing'
    }

    @classmethod
    def words_to_number(cls, text: str) -> Optional[float]:
        """
        Convert words (e.g. 'Five Lakh Twenty Thousand Five Hundred and Fifty')
        into numerical value (520550.0).
        Supports Indian and Western numbering systems.
        """
        if not text:
            return None

        # Clean string
        cleaned = re.sub(r'[^a-zA-Z\s]', ' ', text.lower())
        tokens = cleaned.split()

        current_value = 0
        total_value = 0
        has_valid_num = False

        for token in tokens:
            if token in cls.STOP_WORDS:
                continue

            if token in cls.UNITS:
                current_value += cls.UNITS[token]
                has_valid_num = True
            elif token in cls.TENS:
                current_value += cls.TENS[token]
                has_valid_num = True
            elif token == 'hundred':
                current_value = (current_value if current_value != 0 else 1) * 100
                has_valid_num = True
            elif token in cls.SCALES:
                scale = cls.SCALES[token]
                current_value = (current_value if current_value != 0 else 1) * scale
                total_value += current_value
                current_value = 0
                has_valid_num = True

        total_value += current_value
        return float(total_value) if has_valid_num else None

    @classmethod
    def parse_courtesy_amount(cls, amount_str: str) -> Optional[float]:
        """
        Extract and parse numerical courtesy amount (e.g. '₹ 5,20,550.00' -> 520550.0).
        """
        if not amount_str:
            return None

        # Remove currency symbols and formatting artifacts
        cleaned = re.sub(r'[₹$€£\s,]', '', str(amount_str))
        # Remove trailing '/-' or '/='
        cleaned = re.sub(r'[/\\=-]+$', '', cleaned)

        # Match float or integer number
        match = re.search(r'\d+(?:\.\d{1,2})?', cleaned)
        if match:
            try:
                return float(match.group())
            except ValueError:
                return None
        return None

    @classmethod
    def validate_amount_consistency(
        cls,
        amount_figures: Optional[str or float],
        amount_words: Optional[str]
    ) -> Dict:
        """
        Cross-verify numerical amount against words amount.
        Returns validation status, parsed values, discrepancy ratio, and fraud score penalty.
        """
        figure_val = (
            float(amount_figures) if isinstance(amount_figures, (int, float))
            else cls.parse_courtesy_amount(amount_figures)
        )
        words_val = cls.words_to_number(amount_words)

        result = {
            "amount_figures_raw": amount_figures,
            "amount_words_raw": amount_words,
            "amount_figures_parsed": figure_val,
            "amount_words_parsed": words_val,
            "is_matched": False,
            "discrepancy": 0.0,
            "status": "valid",
            "fraud_penalty": 0.0,
            "message": "Amount verification passed"
        }

        # If both are missing
        if figure_val is None and words_val is None:
            result["status"] = "missing_both"
            result["fraud_penalty"] = 15.0
            result["message"] = "Neither numerical amount nor amount in words could be detected"
            return result

        # If one is missing
        if figure_val is None:
            result["status"] = "missing_figures"
            result["fraud_penalty"] = 10.0
            result["message"] = "Numerical amount could not be extracted"
            return result

        if words_val is None:
            result["status"] = "missing_words"
            result["fraud_penalty"] = 10.0
            result["message"] = "Amount in words could not be extracted"
            return result

        # Check for exact or rounded match (within 0.01 tolerance)
        discrepancy = abs(figure_val - words_val)
        result["discrepancy"] = discrepancy

        if discrepancy < 0.01:
            result["is_matched"] = True
            result["status"] = "matched"
            result["fraud_penalty"] = 0.0
            result["message"] = f"Amount in words (₹{words_val:,.2f}) matches numerical amount (₹{figure_val:,.2f})"
        else:
            # Significant mismatch indicates alteration/tampering
            result["is_matched"] = False
            result["status"] = "mismatch"
            # High penalty for mismatch (critical fraud indicator)
            result["fraud_penalty"] = 40.0
            result["message"] = (
                f"AMOUNT MISMATCH DETECTED: Figures say ₹{figure_val:,.2f} "
                f"but words say ₹{words_val:,.2f} (Discrepancy: ₹{discrepancy:,.2f})"
            )

        return result
