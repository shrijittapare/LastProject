import re
import difflib
from typing import Dict, Optional, Tuple, List

class AmountValidator:
    """
    NLP and Rule-based parser for converting both Indian (Lakh, Crore)
    and International (Million, Billion) legal amount words into numbers,
    with fuzzy OCR correction, concatenated word handling, paise decimals,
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

    # Standard dictionary of canonical number keywords
    CANONICAL_NUMBERS = {
        **UNITS,
        **TENS,
        **SCALES
    }

    # Stop words to ignore during amount words parsing
    STOP_WORDS = {
        'rupees', 'rupee', 'rs', 'inr', 'dollars', 'dollar', 'usd',
        'only', 'and', 'the', 'sum', 'of', 'exact', 'pay', 'bearing',
        'towards', 'for', 'amount', 'val', 'value', 'a/c', 'ac'
    }

    # Common OCR misspelling mappings
    COMMON_OCR_TYPOS = {
        'thousend': 'thousand', 'thousnd': 'thousand', 'thosand': 'thousand',
        'thou': 'thousand', 'thous': 'thousand', 'thsnd': 'thousand',
        'hunderd': 'hundred', 'hundered': 'hundred', 'hundrd': 'hundred', 'hndrd': 'hundred',
        'lacs': 'lakh', 'lac': 'lakh', 'lakhs': 'lakh', 'laks': 'lakh', 'lahk': 'lakh',
        'larh': 'lakh', 'larhs': 'lakh',
        'crores': 'crore', 'cror': 'crore', 'krore': 'crore', 'kror': 'crore',
        'twenty': 'twenty', 'twnty': 'twenty', 'twetny': 'twenty',
        'thirty': 'thirty', 'thrty': 'thirty', 'thirtee': 'thirty',
        'forty': 'forty', 'fourty': 'forty', 'frty': 'forty',
        'fifty': 'fifty', 'fivty': 'fifty', 'ffty': 'fifty',
        'sixty': 'sixty', 'sxty': 'sixty',
        'seventy': 'seventy', 'sevnty': 'seventy',
        'eighty': 'eighty', 'eighty': 'eighty', 'eighy': 'eighty',
        'ninety': 'ninety', 'ninty': 'ninety', 'nintey': 'ninety',
        'fifteen': 'fifteen', 'fivteen': 'fifteen',
        'eighteen': 'eighteen', 'eihteen': 'eighteen',
        'nineteen': 'nineteen', 'nineten': 'nineteen',
        'fourteen': 'fourteen', 'forteen': 'fourteen',
        'twelve': 'twelve', 'twelv': 'twelve',
        'eleven': 'eleven', 'elevn': 'eleven',
        'three': 'three', 'tree': 'three', 'thri': 'three',
        'four': 'four', 'for': 'four',
        'five': 'five', 'fiv': 'five',
        'eight': 'eight', 'eigt': 'eight',
        'ruppes': 'rupees', 'rupess': 'rupees', 'rupes': 'rupees'
    }

    @classmethod
    def _fuzzy_correct_token(cls, token: str) -> Optional[str]:
        """
        Fuzzy match an OCR-scanned token to a known numerical word using Levenshtein similarity.
        """
        token = token.lower().strip()
        if not token:
            return None

        # Exact match
        if token in cls.CANONICAL_NUMBERS or token in cls.STOP_WORDS or token in ['paise', 'paisa', 'cents']:
            return token

        # Known manual typo mapping
        if token in cls.COMMON_OCR_TYPOS:
            return cls.COMMON_OCR_TYPOS[token]

        # Fuzzy match against canonical numbers
        matches = difflib.get_close_matches(token, cls.CANONICAL_NUMBERS.keys(), n=1, cutoff=0.78)
        if matches:
            return matches[0]

        # Fuzzy match against stop words
        stop_matches = difflib.get_close_matches(token, cls.STOP_WORDS, n=1, cutoff=0.82)
        if stop_matches:
            return stop_matches[0]

        return None

    @classmethod
    def _split_concatenated_tokens(cls, text: str) -> List[str]:
        """
        Handle OCR errors where words are concatenated together without spaces
        e.g. "fiftythousand" -> ["fifty", "thousand"], "twolakh" -> ["two", "lakh"]
        """
        # Split on whitespace and punctuation first
        raw_tokens = re.findall(r'[a-zA-Z]+', text.lower())
        expanded_tokens = []

        all_known = sorted(list(cls.CANONICAL_NUMBERS.keys()) + list(cls.STOP_WORDS) + ['paise', 'paisa'], key=len, reverse=True)

        for token in raw_tokens:
            if token in cls.CANONICAL_NUMBERS or token in cls.STOP_WORDS:
                expanded_tokens.append(token)
                continue

            # Check if token starts with a known word
            matched = False
            for k1 in all_known:
                if token.startswith(k1) and len(token) > len(k1):
                    remainder = token[len(k1):]
                    for k2 in all_known:
                        if remainder == k2 or remainder in cls.COMMON_OCR_TYPOS:
                            expanded_tokens.append(k1)
                            expanded_tokens.append(cls.COMMON_OCR_TYPOS.get(remainder, remainder))
                            matched = True
                            break
                    if matched:
                        break

            if not matched:
                expanded_tokens.append(token)

        return expanded_tokens

    DISCLAIMER_PHRASES = [
        'valid upto', 'valid for', 'valio', 'valioupto', 'non-home', 'non home',
        'non-cash', 'non cash', 'transaction only', 'branch for', 'branoh',
        'payable at par', 'multi-city', 'multicity', 'please sign above'
    ]

    @classmethod
    def words_to_number(cls, text: str) -> Optional[float]:
        """
        Convert words (e.g. 'Five Lakh Twenty Thousand Five Hundred and Fifty')
        into numerical value (520550.0).
        Supports Indian and Western numbering systems, fuzzy OCR typos, and paise decimals.
        """
        if not text:
            return None

        lower_raw = text.lower()
        # Reject printed bank disclaimers (e.g. "VALID UPTO 10 LACS AT NON-HOME BRANCH...")
        if any(dp in lower_raw for dp in cls.DISCLAIMER_PHRASES):
            return None

        # Normalize hyphens between number words (e.g. "Ninety-Five" → "Ninety Five")
        # Real cheques frequently use hyphenated compound numbers
        text_normalized = re.sub(r'(?<=[a-zA-Z])-(?=[a-zA-Z])', ' ', text)

        # Clean string and expand concatenated tokens
        raw_tokens = cls._split_concatenated_tokens(text_normalized)
        if not raw_tokens:
            return None

        # Apply fuzzy typo correction
        tokens = []
        unknown_count = 0
        for t in raw_tokens:
            corrected = cls._fuzzy_correct_token(t)
            if corrected:
                tokens.append(corrected)
            else:
                tokens.append(t)
                unknown_count += 1

        # If too many unrecognized tokens, reject (avoid extracting random text as amount)
        if len(tokens) > 0 and (unknown_count / len(tokens)) > 0.35:
            return None

        current_value = 0
        total_value = 0
        has_valid_num = False

        # Check for paise section in the tokens
        main_tokens = []
        paise_tokens = []

        if 'paise' in tokens or 'paisa' in tokens or 'cents' in tokens:
            paise_idx = -1
            for i, t in enumerate(tokens):
                if t in ['paise', 'paisa', 'cents']:
                    paise_idx = i
                    break

            if paise_idx != -1:
                # Trace backwards from paise_idx to collect paise numbers (units / tens)
                p_start = paise_idx
                for j in range(paise_idx - 1, -1, -1):
                    tok = tokens[j]
                    if tok in cls.STOP_WORDS:
                        continue
                    if tok in cls.UNITS or tok in cls.TENS:
                        p_start = j
                    else:
                        break
                main_tokens = tokens[:p_start]
                paise_tokens = tokens[p_start:paise_idx]
            else:
                main_tokens = tokens
        else:
            main_tokens = tokens

        # Parse main rupee amount
        for token in main_tokens:
            if token in cls.STOP_WORDS or token is None:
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

        # Parse paise amount if present
        paise_val = 0.0
        if paise_tokens:
            p_curr = 0
            for pt in paise_tokens:
                if pt in cls.STOP_WORDS or pt is None:
                    continue
                if pt in cls.UNITS:
                    p_curr += cls.UNITS[pt]
                elif pt in cls.TENS:
                    p_curr += cls.TENS[pt]
            if p_curr > 0:
                paise_val = round(p_curr / 100.0, 2)

        final_amount = float(total_value) + paise_val
        return final_amount if (has_valid_num or paise_val > 0) else None

    @classmethod
    def parse_courtesy_amount(cls, amount_str: str) -> Optional[float]:
        """
        Extract and parse numerical courtesy amount (e.g. '₹ 5,20,550.00' -> 520550.0).
        Handles OCR comma / dot / stroke artifacts.
        """
        if not amount_str:
            return None

        # Remove currency symbols and formatting artifacts
        cleaned = re.sub(r'[₹$€£\s]', '', str(amount_str))
        # Remove trailing '/-', '/=', '.-', etc.
        cleaned = re.sub(r'[/\\=\-]+$', '', cleaned)
        cleaned = re.sub(r'\.-$', '', cleaned)

        # Remove commas
        cleaned_no_commas = cleaned.replace(',', '')

        # Match float or integer number
        match = re.search(r'\d+(?:\.\d{1,2})?', cleaned_no_commas)
        if match:
            try:
                val = float(match.group())
                return val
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
            result["fraud_penalty"] = 35.0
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
        result["discrepancy"] = round(discrepancy, 2)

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
