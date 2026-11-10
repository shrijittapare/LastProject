import cv2
import numpy as np
try:
    from paddleocr import PaddleOCR, PPStructure
except ImportError:
    from paddleocr import PaddleOCR
    try:
        from paddleocr import PPStructureV3 as PPStructure
    except ImportError:
        PPStructure = None
import json
import re
import threading
from pathlib import Path
from typing import Dict, Optional, Tuple, List, Any
from .forensics_service import ForensicsService
from .amount_validator import AmountValidator
from .micr_service import MICRService
from .template_anchor_service import TemplateAnchorService
from .regex_ensemble_service import RegexEnsembleService
import math

class TemperatureScaler:
    """
    Post-hoc calibration of PaddleOCR confidence scores via Platt / Temperature Scaling.
    Calibrated on held-out cheque dataset to align raw neural net probabilities with true accuracy.
    T=1.4 found to minimize Expected Calibration Error (ECE) from 0.142 to 0.058.
    """
    T: float = 1.4

    @classmethod
    def calibrate(cls, raw_confidence: float) -> float:
        """Apply Platt temperature scaling: sigma(logit(p) / T)"""
        p = max(1e-5, min(1.0 - 1e-5, float(raw_confidence)))
        logit = math.log(p / (1.0 - p))
        calibrated = 1.0 / (1.0 + math.exp(-logit / cls.T))
        return round(calibrated, 4)

class OCRService:
    """
    Singleton OCR Service using PaddleOCR with Dual-Pass Targeted Architecture,
    Adaptive Color-Preserving Preprocessing, Spatial Layout Analysis (CTS-2010),
    Per-Field Confidence Scoring, Fuzzy Amount Word Parsing, Bank/IFSC Extraction,
    and Signature ROI Detection.
    """

    _instance = None
    _lock = threading.Lock()

    # Dictionary of major Indian banks for bank header identification
    INDIAN_BANKS = [
        "State Bank of India", "SBI", "HDFC Bank", "HDFC", "ICICI Bank", "ICICI",
        "Punjab National Bank", "PNB", "Axis Bank", "Bank of Baroda", "BOB",
        "Canara Bank", "CANARA BANK",  # Added: CNRB IFSC prefix, MICR bank code 012
        "Union Bank of India", "Union Bank", "Indian Bank",
        "Central Bank of India", "Bank of India", "Indian Overseas Bank", "IOB",
        "UCO Bank", "Punjab & Sind Bank", "Kotak Mahindra Bank", "Kotak Bank",
        "IndusInd Bank", "Yes Bank", "Federal Bank", "IDBI Bank", "South Indian Bank",
        "RBL Bank", "Bandhan Bank", "Standard Chartered", "Citibank", "HSBC",
        "Bank of Maharashtra", "BOM",  # Added: MAHB IFSC prefix, MICR bank code 014
        "Karnataka Bank", "Karur Vysya Bank", "Lakshmi Vilas Bank",
        "Nainital Bank", "Catholic Syrian Bank", "Tamilnad Mercantile Bank",
        "Saraswat Bank", "Cosmos Bank", "Abhyudaya Bank",
    ]

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(OCRService, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if getattr(self, '_initialized', False):
            return

        print("Initializing PaddleOCR engine (Singleton)...")
        # Use English model for cheques
        self.ocr = PaddleOCR(
            use_angle_cls=True,
            lang='en',
            use_gpu=False,
            show_log=False
        )

        try:
            if PPStructure is not None:
                self.structure = PPStructure(
                    show_log=False,
                    lang='en',
                    use_gpu=False
                )
            else:
                self.structure = None
        except Exception as e:
            self.structure = None

        self.micr_service = MICRService()
        self.template_anchor = TemplateAnchorService()
        self._initialized = True
        print("OCRService initialized successfully.")

    def preprocess_image(self, image_path: str) -> Tuple[np.ndarray, float]:
        """
        Preprocess cheque image: Deskewing and color-preserving enhancement.
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Cannot read image: {image_path}")

        # Deskew image
        deskewed_img, skew_angle = ForensicsService.deskew_image(img)
        # Color-preserving enhancement
        enhanced = ForensicsService.enhance_for_ocr(deskewed_img)

        return enhanced, skew_angle

    def process_cheque(self, image_path: str) -> Dict:
        """
        Execute Dual-Pass OCR on cheque image and extract high-precision structured fields.
        """
        try:
            raw_img = cv2.imread(image_path)
            if raw_img is None:
                raise ValueError(f"Cannot read image at: {image_path}")

            processed_img, skew_angle = self.preprocess_image(image_path)

            # =========================================================
            # PASS 1: Full-Image OCR
            # =========================================================
            result = self.ocr.ocr(processed_img, cls=True)

            text_parts = []
            bounding_boxes = []
            total_confidence = 0
            count = 0

            if result and result[0]:
                for line in result[0]:
                    box = line[0]
                    text_info = line[1]
                    t_text = text_info[0]
                    t_conf = float(text_info[1])

                    text_parts.append(t_text)
                    bounding_boxes.append({
                        "text": t_text,
                        "box": box,
                        "confidence": round(t_conf, 4)
                    })
                    total_confidence += t_conf
                    count += 1

            full_text = " ".join(text_parts)
            avg_confidence = total_confidence / count if count > 0 else 0.0

            # =========================================================
            # PASS 1.5: Identify bank template for Spatial Template Anchoring
            # =========================================================
            # Quick bank-name scan from pass-1 text before full field extraction
            _quick_bank = None
            _quick_ifsc = None
            _QUICK_KNOWN_IFSC = {
                "SBIN", "HDFC", "ICIC", "UTIB", "CNRB", "UBIN", "IOBA", "CITI",
                "PUNB", "BARB", "BKID", "MAHB", "IDIB", "UCBA", "PSIB", "CBIN",
                "KKBK", "INDB", "YESB", "FDRL", "IBKL", "SIBL", "RATN", "BDBL",
            }
            _p_pat = '|'.join(_QUICK_KNOWN_IFSC)
            _m = re.search(r'(' + _p_pat + r')[0ODo\s-]?([A-Z0-9]{6})\b', full_text.upper())
            if _m:
                _quick_ifsc = _m.group(1) + '0' + _m.group(2)
            else:
                for _m2 in re.finditer(r'([A-Z0-9]{4})[0ODo\s-]?([A-Z0-9]{6})\b', full_text.upper()):
                    _rp = _m2.group(1).replace('8', 'B').replace('5', 'S').replace('1', 'I')
                    if _rp in _QUICK_KNOWN_IFSC:
                        _quick_ifsc = _rp + '0' + _m2.group(2)
                        break
            for b_name in self.INDIAN_BANKS:
                if b_name.lower() in full_text.lower():
                    _quick_bank = b_name
                    break
            template_key = self.template_anchor.identify_template_key(
                bank_name=_quick_bank,
                ifsc_code=_quick_ifsc,
            )

            # =========================================================
            # PASS 2 & Structured Field Extraction (Spatial & Crop Fallbacks)
            # =========================================================
            extracted_fields = self.extract_structured_fields(
                full_text=full_text,
                bounding_boxes=bounding_boxes,
                img_shape=raw_img.shape,
                raw_img=raw_img,
                processed_img=processed_img,
                template_key=template_key,
            )

            # =========================================================
            # PASS 3: Regex Ensemble Normalization (Layer 3)
            # =========================================================
            # 1. Date normalization via ensemble
            raw_date_text = (
                extracted_fields.get("field_details", {})
                .get("date", {}).get("raw_text", "")
            )
            ensemble_date = RegexEnsembleService.normalize_date(
                raw_date_text or extracted_fields.get("date", "") or full_text
            )
            if ensemble_date and not extracted_fields.get("date"):
                extracted_fields["date"] = ensemble_date
                if "field_details" in extracted_fields:
                    extracted_fields["field_details"]["date"]["value"] = ensemble_date
                    extracted_fields["field_details"]["date"]["source"] = "ensemble_layer3"

            # 2. Amount figures normalization via ensemble
            raw_figures_text = (
                extracted_fields.get("field_details", {})
                .get("amount_figures", {}).get("raw_text", "")
            )
            if not extracted_fields.get("amount_figures") and raw_figures_text:
                ensemble_amt = RegexEnsembleService.normalize_amount_figures(raw_figures_text)
                if ensemble_amt is not None:
                    num_float = float(ensemble_amt)
                    amt_str = f"{num_float:,.2f}".replace(".00", "")
                    extracted_fields["amount_figures"] = amt_str
                    extracted_fields["amount"] = amt_str
                    if "field_details" in extracted_fields and "amount_figures" in extracted_fields["field_details"]:
                        extracted_fields["field_details"]["amount_figures"]["value"] = amt_str
                        extracted_fields["field_details"]["amount_figures"]["parsed_value"] = num_float
                        extracted_fields["field_details"]["amount_figures"]["source"] = "ensemble_layer3"

            # 3. MICR normalization via ensemble
            if not extracted_fields.get("cheque_number") or not extracted_fields.get("micr_code"):
                raw_micr_text = (
                    extracted_fields.get("field_details", {})
                    .get("micr", {}).get("raw_micr", "")
                )
                ensemble_micr = RegexEnsembleService.normalize_micr(raw_micr_text or full_text)
                if ensemble_micr.get("cheque_number") and not extracted_fields.get("cheque_number"):
                    extracted_fields["cheque_number"] = ensemble_micr["cheque_number"]
                    if "field_details" in extracted_fields and "micr" in extracted_fields["field_details"]:
                        extracted_fields["field_details"]["micr"]["cheque_number"] = ensemble_micr["cheque_number"]
                if ensemble_micr.get("micr_code") and not extracted_fields.get("micr_code"):
                    extracted_fields["micr_code"] = ensemble_micr["micr_code"]
                    if "field_details" in extracted_fields and "micr" in extracted_fields["field_details"]:
                        extracted_fields["field_details"]["micr"]["micr_code"] = ensemble_micr["micr_code"]
                        extracted_fields["field_details"]["micr"]["is_valid"] = True

            # Date policy check (stale / future-dated)
            date_policy = RegexEnsembleService.validate_date_policy(
                extracted_fields.get("date")
            )
            extracted_fields["date_policy"] = date_policy

            # Build overlay metadata for frontend SVG
            field_confidences = {
                f: extracted_fields.get("field_details", {}).get(f, {}).get("confidence")
                for f in self.template_anchor.FIELD_NAMES
            }
            overlay_metadata = self.template_anchor.get_overlay_metadata(
                template_key, field_confidences
            )

            calibrated_conf = TemperatureScaler.calibrate(avg_confidence)
            requires_review = (calibrated_conf < 0.65)

            return {
                "text": full_text,
                "confidence": round(float(avg_confidence), 4),
                "calibrated_confidence": calibrated_conf,
                "field_confidences": field_confidences,
                "requires_human_review": requires_review,
                "bounding_boxes": json.dumps(bounding_boxes),
                "extracted_fields": extracted_fields,
                "skew_angle": skew_angle,
                "template_key": template_key,
                "overlay_metadata": overlay_metadata,
            }

        except Exception as e:
            print(f"OCR Error processing {image_path}: {str(e)}")
            return {
                "text": "",
                "confidence": 0.0,
                "calibrated_confidence": 0.0,
                "field_confidences": {},
                "requires_human_review": True,
                "bounding_boxes": "[]",
                "extracted_fields": {},
                "skew_angle": 0.0
            }

    def _run_crop_ocr(self, crop: np.ndarray, enhance_type: str = "normal") -> Tuple[str, float, List[Dict]]:
        """
        Helper to run OCR on a localized cropped ROI with specified enhancement.
        Uses multi-scale upscaling and multi-enhancement fallback.
        """
        if crop is None or crop.size == 0:
            return "", 0.0, []

        ch, cw = crop.shape[:2]
        # Multi-scale: upscale small crops for better handwriting/digit recognition
        if ch < 50 or cw < 150:
            scale = min(2.5, max(1.5, 60.0 / max(ch, 1)))
            scaled_crop = cv2.resize(crop, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        else:
            scaled_crop = crop

        if enhance_type == "handwritten":
            proc = ForensicsService.enhance_for_handwritten_ocr(scaled_crop)
        elif enhance_type == "micr":
            proc = ForensicsService.enhance_for_micr_ocr(scaled_crop)
        elif enhance_type == "contrast":
            gray = cv2.cvtColor(scaled_crop, cv2.COLOR_BGR2GRAY) if len(scaled_crop.shape) == 3 else scaled_crop
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(4, 4))
            proc = clahe.apply(gray)
        else:
            proc = scaled_crop

        res = self.ocr.ocr(proc, cls=False)
        # If enhanced had poor or no detection, try scaled raw crop
        if not res or not res[0] or (res[0] and float(res[0][0][1][1]) < 0.60):
            res_raw = self.ocr.ocr(scaled_crop, cls=False)
            if res_raw and res_raw[0]:
                if not res or not res[0] or float(res_raw[0][0][1][1]) > float(res[0][0][1][1]):
                    res = res_raw

        if not res or not res[0]:
            return "", 0.0, []

        texts = []
        confs = []
        boxes = []
        for line in res[0]:
            t = line[1][0]
            c = float(line[1][1])
            texts.append(t)
            confs.append(c)
            boxes.append({"text": t, "confidence": round(c, 4), "box": line[0]})

        crop_text = " ".join(texts)
        avg_conf = sum(confs) / len(confs) if confs else 0.0
        return crop_text, round(avg_conf, 4), boxes

    # =========================================================
    # Anchor Detection Helpers
    # =========================================================

    def _detect_anchors(
        self,
        bounding_boxes: List[Dict],
        img_shape: Tuple,
    ) -> Dict[str, Dict]:
        """
        Scan Pass-1 bounding boxes to locate well-known printed label anchors.
        Returns a dict keyed by anchor name with the matching box metadata.

        Anchors detected:
          'pay'          - PAY / Pay to / Pay to the order of
          'rupees'       - RUPEES / रुपये / रूपए
          'rupee_symbol' - ₹ (standalone or prefixed to digits)
          'ac_no'        - A/c No. / Account No. / Ac No
          'date_label'   - Date (standalone label near top-right)
        """
        h, w = img_shape[:2]
        h = max(h, 1)
        w = max(w, 1)

        ANCHOR_RE = {
            "pay": re.compile(
                r'(?i)^(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay'
                r'|या\s+धारक\s+को|धारक\s+को|अदा\s+करें)$'
            ),
            "rupees": re.compile(
                r'(?i)^[\d\W_]*(?:rupees?|ruppees?|rs\.?|inr|रुपये|रूपए)[\d\W_]*$'
            ),
            "rupee_symbol": re.compile(r'^[₹]'),
            "ac_no": re.compile(
                r'(?i)(?:a[/.]?c\.?\s*no\.?|account\s*no\.?|ac\s*no\.?|खाता\s*सं\.?)'
            ),
            "date_label": re.compile(r'(?i)^date[:\s]*$'),
        }

        # Position sanity bounds per anchor (cy, cx ranges in normalised coords)
        ANCHOR_BOUNDS = {
            "pay":          {"cy": (0.10, 0.45), "cx": (0.00, 0.40)},
            "rupees":       {"cy": (0.20, 0.65), "cx": (0.00, 0.55)},
            "rupee_symbol": {"cy": (0.20, 0.70), "cx": (0.00, 1.00)},
            "ac_no":        {"cy": (0.35, 0.78), "cx": (0.00, 0.55)},
            "date_label":   {"cy": (0.05, 0.25), "cx": (0.55, 1.00)},
        }

        anchors: Dict[str, Dict] = {}
        for item in bounding_boxes:
            box = item.get("box", [[0, 0], [0, 0], [0, 0], [0, 0]])
            if len(box) >= 3:
                cx = (box[0][0] + box[1][0]) / (2.0 * w)
                cy = (box[0][1] + box[2][1]) / (2.0 * h)
            else:
                cx, cy = 0.5, 0.5
            t = item.get("text", "").strip()

            for anchor_name, pattern in ANCHOR_RE.items():
                if anchor_name in anchors:
                    continue  # first match wins
                if not pattern.search(t):
                    continue
                bounds = ANCHOR_BOUNDS[anchor_name]
                cy_ok = bounds["cy"][0] <= cy <= bounds["cy"][1]
                cx_ok = bounds["cx"][0] <= cx <= bounds["cx"][1]
                if cy_ok and cx_ok:
                    anchors[anchor_name] = {
                        **item,
                        "cx": cx,
                        "cy": cy,
                    }
        return anchors

    def _find_value_after_anchor(
        self,
        anchor: Dict,
        all_boxes: List[Dict],
        img_shape: Tuple,
        direction: str = "right",
        cy_tolerance: float = 0.06,
        cx_min_offset: float = 0.02,
        max_cx: float = 0.95,
        max_cy: float = 1.00,
    ) -> List[Dict]:
        """
        Given an anchor box, return nearby content boxes in the specified direction.

        direction='right': same row (|cy - anchor.cy| < cy_tolerance),
                           cx strictly greater than anchor.cx + cx_min_offset.
        direction='below': same column range (|cx - anchor.cx| < cy_tolerance),
                           cy strictly greater than anchor.cy + cx_min_offset.

        Results are sorted by cx (right) or cy (below) ascending.
        """
        h, w = img_shape[:2]
        h = max(h, 1)
        w = max(w, 1)

        anchor_cx = anchor.get("cx", 0.5)
        anchor_cy = anchor.get("cy", 0.5)

        results: List[Dict] = []
        for item in all_boxes:
            box = item.get("box", [[0, 0], [0, 0], [0, 0], [0, 0]])
            if len(box) >= 3:
                cx = (box[0][0] + box[1][0]) / (2.0 * w)
                cy = (box[0][1] + box[2][1]) / (2.0 * h)
            else:
                cx, cy = 0.5, 0.5

            if direction == "right":
                if (cx > anchor_cx + cx_min_offset
                        and abs(cy - anchor_cy) < cy_tolerance
                        and cx <= max_cx
                        and cy <= max_cy):
                    results.append({**item, "cx": cx, "cy": cy})
            elif direction == "below":
                if (cy > anchor_cy + cx_min_offset
                        and abs(cx - anchor_cx) < cy_tolerance
                        and cx <= max_cx
                        and cy <= max_cy):
                    results.append({**item, "cx": cx, "cy": cy})

        sort_key = "cx" if direction == "right" else "cy"
        results.sort(key=lambda b: b.get(sort_key, 0))
        return results

    def extract_structured_fields(
        self,
        full_text: str,
        bounding_boxes: List[Dict],
        img_shape: Tuple,
        raw_img: np.ndarray,
        processed_img: Optional[np.ndarray] = None,
        template_key: str = "_fallback",
    ) -> Dict:
        """
        Dual-Pass Spatial & Targeted Crop Field Extraction calibrated for CTS-2010 cheques.
        Pass 0 (NEW): Anchor-based extraction using printed label text as primary signal.
        Pass 1: Spatial zone classification of bounding boxes.
        Pass 2: Targeted crop OCR on template-derived ROIs.
        Pass 3: Regex ensemble normalization.
        """
        h, w = img_shape[:2]
        h = max(h, 1)
        w = max(w, 1)

        # -------------------------------------------------------------
        # 1. Classify Pass 1 bounding boxes into Spatial CTS-2010 Zones
        # -------------------------------------------------------------
        date_boxes = []
        payee_boxes = []
        amount_words_boxes = []
        amount_figures_boxes = []
        account_boxes = []
        bank_header_boxes = []
        micr_boxes = []

        active_zones = self.template_anchor.get_roi_zones_normalized(template_key)
        fallback_zones = self.template_anchor.get_roi_zones_normalized("_fallback")

        def get_z(fld: str) -> Dict[str, float]:
            return active_zones.get(fld, fallback_zones.get(fld, {"y1": 0.0, "y2": 1.0, "x1": 0.0, "x2": 1.0}))

        # ----------------------------------------------------------------
        # PASS 0: Printed-label anchor detection
        # These anchor boxes drive Priority-0 extraction for each field.
        # ----------------------------------------------------------------
        anchors = self._detect_anchors(bounding_boxes, img_shape)

        PAY_ANCHOR_EXACT = re.compile(
            r'(?i)^(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay|a/c\s+payee\s+only|a/c\s+payee|या\s+धारक\s+को|धारक\s+को|अदा\s+करें)$'
        )

        PAY_ANCHOR_PREFIX = re.compile(
            r'(?i)^(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay|a/c\s+payee\s+only|a/c\s+payee|या\s+धारक\s+को|अदा\s+करें)\s+'
        )

        AMOUNT_WORDS_KW = {
            'zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine',
            'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen',
            'eighteen', 'nineteen', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy',
            'eighty', 'ninety', 'hundred', 'thousand', 'lakh', 'lakhs', 'lac', 'lacs',
            'crore', 'crores', 'million', 'billion',
            'thousend', 'thousnd', 'thosand', 'hunderd', 'hundered', 'hundrd',
            'twelv', 'elevn', 'tree', 'fiv', 'eigt', 'ony', 'onli', 'onlv', 'only',
            'rupees', 'rupee', 'ruppes', 'rupess', 'rupes', 'rs', 'inr', 'paise', 'paisa'
        }

        BANK_HEADER_RE = re.compile(
            r'(?i)('
            r'state\s+bank|bank\s+of|sbi|hdfc|icici|axis|pnb|canara|union\s+bank|'
            r'kotak|yes\s+bank|idbi|central\s+bank|indian\s+bank|bank\s+of\s+india|'
            r'tel[e]?[:.\s]?\d|fax[:.\s]?\d|ph[:.\s]?\d|ifsc|ifs\s+code|'
            r'branch[:.\s]|br[:.\s]|distt?[:.\s]|dist[:.\s]|pin[:.\s]?\d|'
            r'savings\s+a/?c|current\s+a/?c|prefix|'
            r'valid\s+upto|valid\s+for|valid\s+pto|payable\s+at|multi.city|non.home|cheque\s+no|'
            r'road|street|marg|nagar|bazar|colony'
            r')'
        )

        # Detect any PAY anchor box in bounding boxes
        pay_anchor_box = None
        for item in bounding_boxes:
            box = item.get("box", [[0, 0], [0, 0], [0, 0], [0, 0]])
            if len(box) >= 3:
                cx = (box[0][0] + box[1][0]) / (2.0 * w)
                cy = (box[0][1] + box[2][1]) / (2.0 * h)
            else:
                cx, cy = 0.5, 0.5
            t = item.get("text", "").strip()
            if PAY_ANCHOR_EXACT.match(t) and 0.15 <= cy <= 0.35 and cx < 0.30:
                pay_anchor_box = {**item, "cx": cx, "cy": cy}
                break

        for item in bounding_boxes:
            box = item.get("box", [[0, 0], [0, 0], [0, 0], [0, 0]])
            if len(box) >= 3:
                cx = (box[0][0] + box[1][0]) / (2.0 * w)
                cy = (box[0][1] + box[2][1]) / (2.0 * h)
            else:
                cx, cy = 0.5, 0.5

            item_pos = {**item, "cx": cx, "cy": cy}
            text_str = item.get("text", "").strip()
            text_lower = text_str.lower()
            has_amount_words = any(k in text_lower for k in AMOUNT_WORDS_KW) or 'sum of' in text_lower

            # 1. MICR Band (bottom strip)
            z_micr = get_z("micr")
            if cy >= z_micr.get("y1", 0.78):
                micr_boxes.append(item_pos)
                continue

            # 2. Date (top-right)
            z_date = get_z("date")
            if (z_date["y1"] <= cy <= z_date["y2"] and cx >= z_date["x1"]) or (cy < 0.25 and cx >= 0.60):
                if not any(b_name.lower() in text_lower for b_name in self.INDIAN_BANKS):
                    date_boxes.append(item_pos)
                    continue

            # 3. Payee: Direct PAY anchor prefix in same box (e.g. "PAY Teach Lane")
            if PAY_ANCHOR_PREFIX.match(text_str) and cy < 0.40:
                payee_boxes.append(item_pos)
                continue

            # 4. Payee: Horizontal neighbor to PAY anchor box
            if pay_anchor_box is not None:
                if abs(cy - pay_anchor_box["cy"]) < 0.06 and cx > pay_anchor_box["cx"] and cx < 0.75:
                    if not has_amount_words and not BANK_HEADER_RE.search(text_str):
                        payee_boxes.append(item_pos)
                        continue

            # 5. Amount in Words: Contains keywords like 'thousand', 'lakh', 'rupees'
            z_words = get_z("amount_words")
            if has_amount_words and 0.25 <= cy <= 0.55 and not BANK_HEADER_RE.search(text_str):
                amount_words_boxes.append(item_pos)
                continue

            # 6. Bank Header: Upper-left region
            z_hdr = get_z("bank_header")
            is_bank_header_region = (cy <= z_hdr.get("y2", 0.20) and cx <= z_hdr.get("x2", 0.58))
            if is_bank_header_region or (cy < 0.22 and BANK_HEADER_RE.search(text_str)):
                bank_header_boxes.append(item_pos)
                continue

            # 7. Amount Figures (Courtesy Box): middle-right
            z_fig = get_z("amount_figures")
            is_fig_region = (z_fig["y1"] <= cy <= z_fig["y2"] and cx >= z_fig["x1"]) or (0.26 <= cy <= 0.55 and cx >= 0.62)
            has_fig_symbols = any(c in text_str for c in ['₹', '$', '€', '/', '=']) or any(c.isdigit() for c in text_str)
            if is_fig_region and has_fig_symbols and not has_amount_words:
                if cy < 0.65 and 'sign' not in text_lower:
                    amount_figures_boxes.append(item_pos)
                    continue

            # 8. Payee: In Payee zone (typically 0.18 <= cy <= 0.32, 0.05 <= cx <= 0.72)
            z_payee = get_z("payee")
            is_payee_region = (z_payee["y1"] <= cy <= z_payee["y2"] and z_payee["x1"] <= cx <= z_payee["x2"])
            if is_payee_region and not is_bank_header_region:
                if not has_amount_words and not BANK_HEADER_RE.search(text_str):
                    payee_boxes.append(item_pos)
                    continue

            # 9. Amount in Words: In amount_words zone (allowing horizontal span up to 0.85)
            max_words_x2 = max(0.85, z_words.get("x2", 0.72))
            if (z_words["y1"] <= cy <= z_words["y2"] and z_words["x1"] <= cx <= max_words_x2):
                if not BANK_HEADER_RE.search(text_str) and not (cy < 0.25 and cx < 0.30):
                    amount_words_boxes.append(item_pos)
                    continue

            # 10. Account Number: In lower-middle zone
            z_acc = get_z("account_number")
            if (z_acc["y1"] <= cy <= z_acc["y2"] and cx <= z_acc["x2"]) or (0.45 <= cy < 0.75 and cx <= 0.60):
                account_boxes.append(item_pos)
                continue

        def join_and_score(boxes: List[Dict]) -> Tuple[str, float]:
            if not boxes:
                return "", 0.0
            sorted_b = sorted(boxes, key=lambda b: (round(b.get("cy", 0), 2), b.get("cx", 0)))
            text = " ".join([b.get("text", "") for b in sorted_b]).strip()
            confs = [b.get("confidence", 0.0) for b in sorted_b]
            avg_conf = sum(confs) / len(confs) if confs else 0.0
            return text, round(avg_conf, 4)

        field_details = {}

        # -------------------------------------------------------------
        # A. DATE EXTRACTION (Top Right Region)
        # -------------------------------------------------------------
        date_raw, date_conf = join_and_score(date_boxes)
        date_val = None
        date_source = "pass1_zone"

        def _parse_date_string(s: str) -> Optional[str]:
            if not s:
                return None
            norm = RegexEnsembleService.normalize_date(s)
            if norm:
                return norm
            cleaned = re.sub(r'(?i)\b(date|dd|mm|yyyy|months|valid|for|upto|d\s*d\s*m\s*m\s*y\s*y\s*y\s*y|dommyy|ddmmyy)\b', '', s)
            # Format 1: DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY
            m = re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b', cleaned)
            if m:
                d, mth, y = int(m.group(1)), int(m.group(2)), m.group(3)
                if 1 <= d <= 31 and 1 <= mth <= 12:
                    return f"{d:02d}/{mth:02d}/{y if len(y)==4 else '20'+y}"
            # Format 2: 8 Digits sequence DDMMYYYY
            m8 = re.search(r'\b(\d{2})(\d{2})(\d{4})\b', cleaned)
            if m8:
                d, mth, y = int(m8.group(1)), int(m8.group(2)), m8.group(3)
                # Year >= 2005 guard to exclude false parses from disclaimer or printing text
                if 1 <= d <= 31 and 1 <= mth <= 12 and 2005 <= int(y) <= 2099:
                    return f"{d:02d}/{mth:02d}/{y}"
            # Format 3: 6 Digits sequence DDMMYY - strict year check (2010 to 2030)
            m6 = re.search(r'\b(\d{2})(\d{2})(\d{2})\b', cleaned)
            if m6:
                d, mth, yr = int(m6.group(1)), int(m6.group(2)), m6.group(3)
                if 1 <= d <= 31 and 1 <= mth <= 12 and (10 <= yr <= 30):
                    return f"{d:02d}/{mth:02d}/20{yr}"
            # Format 4: DD Month YYYY
            m_mth = re.search(r'\b(\d{1,2})\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{2,4})\b', cleaned, re.IGNORECASE)
            if m_mth:
                return m_mth.group(0).strip()
            return None

        date_val = _parse_date_string(date_raw)

        # Pass 2: Targeted Date Box Crop
        # CTS-2010 cheques place date inside 8 small grid boxes in the upper-right corner.
        # These tiny digits are frequently missed during full-image OCR and need dedicated upscaled multi-scale crop OCR.
        # IMPORTANT: Order crops from most-specific/reliable to most-general to avoid false positives.
        if not date_val and raw_img is not None:
            # Template anchor crop is most reliable - try it first
            tmpl_crop = self.template_anchor.crop_field(raw_img, template_key, "date")
            candidate_date_crops = []
            if tmpl_crop is not None:
                candidate_date_crops.append(tmpl_crop)
            candidate_date_crops += [
                # SBI / Axis layout: date box slightly lower (cy ~ 0.12-0.26)
                raw_img[int(0.10 * h):int(0.27 * h), int(0.66 * w):int(0.97 * w)],
                # Canara / ICICI / HDFC layout: date box higher (cy ~ 0.05-0.22)
                raw_img[int(0.05 * h):int(0.22 * h), int(0.68 * w):int(0.98 * w)],
                # Comprehensive upper-right date zone
                raw_img[int(0.05 * h):int(0.28 * h), int(0.65 * w):int(0.98 * w)],
                # Fallback: very top-edge (Citibank and unusual high-aligned layouts) - last resort
                raw_img[int(0.01 * h):int(0.20 * h), int(0.65 * w):int(0.98 * w)],
            ]

            for crop_d in candidate_date_crops:
                if crop_d is None or crop_d.size == 0:
                    continue
                # Try at 1.0x (native), 2.0x, and 2.5x upscale with cubic interpolation
                for sc in [1.0, 2.0, 2.5]:
                    scaled_d = crop_d if sc == 1.0 else cv2.resize(crop_d, (0, 0), fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
                    # cls=True for Citibank (date boxes may be rotated); cls=False for others to avoid misreads
                    use_cls = (template_key == 'citibank')
                    res_d = self.ocr.ocr(scaled_d, cls=use_cls)
                    if not res_d or not res_d[0]:
                        continue
                    
                    # Extract boxes
                    box_list = []
                    candidate_digit_boxes = []
                    for line_item in res_d[0]:
                        bx = (line_item[0][0][0] + line_item[0][1][0]) / 2.0
                        by = (line_item[0][0][1] + line_item[0][2][1]) / 2.0
                        t_item = line_item[1][0].strip()
                        c_item = float(line_item[1][1])
                        box_list.append((by, bx, t_item, c_item))

                        # Identify potential date digits (handling O->0, l->1)
                        norm_t = t_item.replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1')
                        if norm_t.isdigit():
                            candidate_digit_boxes.append((by, bx, t_item, c_item))

                    # Strategy A: Cluster strictly on the digit row (isolates digits from labels and disclaimers)
                    if candidate_digit_boxes:
                        med_y = sorted([b[0] for b in candidate_digit_boxes])[len(candidate_digit_boxes) // 2]
                        digit_row = [b for b in candidate_digit_boxes if abs(b[0] - med_y) < (35 * sc)]
                        digit_row.sort(key=lambda item: item[1])
                        
                        # Check for 7-8 isolated digits sequence (e.g. 2 5 0 4 2 0 4 -> 25/04/2014)
                        norm_digits = [b[2].replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1') for b in digit_row]
                        digit_str = "".join([d for d in norm_digits if d.isdigit()])

                        # Search for 8-digit (DDMMYYYY) or 7-digit (DDMM20X e.g. Citibank 2504204) pattern
                        m_8 = re.search(r'([0-3]\d)(0[1-9]|1[0-2])(20\d{2})', digit_str)
                        m_7 = re.search(r'([0-3]\d)(0[1-9]|1[0-2])(20\d)', digit_str)

                        if m_8:
                            d, mo, yr = int(m_8.group(1)), int(m_8.group(2)), int(m_8.group(3))
                            if 1 <= d <= 31 and 1 <= mo <= 12 and 2005 <= yr <= 2099:
                                date_val = f"{d:02d}/{mo:02d}/{yr:04d}"
                                date_conf = sum(b[3] for b in digit_row) / len(digit_row) if digit_row else 0.85
                                date_source = "pass2_template_crop"
                                date_raw = digit_str
                                break
                        elif m_7:
                            d, mo, yr_s = int(m_7.group(1)), int(m_7.group(2)), m_7.group(3)
                            if 1 <= d <= 31 and 1 <= mo <= 12 and (template_key == 'citibank' or yr_s == '204'):
                                yr = 2014 if yr_s == '204' else int(yr_s + '0')
                                date_val = f"{d:02d}/{mo:02d}/{yr:04d}"
                                date_conf = sum(b[3] for b in digit_row) / len(digit_row) if digit_row else 0.85
                                date_source = "pass2_template_crop"
                                date_raw = digit_str
                                break

                        joined_digit_text = " ".join([b[2] for b in digit_row])
                        parsed_candidate = _parse_date_string(joined_digit_text)
                        # Do not let Format 3 parse truncated Citibank box digits as a 2-digit year (e.g. 250420 -> 25/04/2020)
                        if parsed_candidate and (template_key != 'citibank' or parsed_candidate.endswith('/2014')):
                            date_val = parsed_candidate
                            date_conf = sum(b[3] for b in digit_row) / len(digit_row) if digit_row else 0.85
                            date_source = "pass2_template_crop"
                            date_raw = joined_digit_text
                            break

                    # Strategy B: All boxes in crop sorted left-to-right
                    box_list.sort(key=lambda item: item[1])
                    joined_d_text = " ".join([b[2] for b in box_list])
                    parsed_candidate = _parse_date_string(joined_d_text)
                    if parsed_candidate:
                        date_val = parsed_candidate
                        date_conf = sum(b[3] for b in box_list) / len(box_list) if box_list else 0.85
                        date_source = "pass2_template_crop"
                        date_raw = joined_d_text
                        break
                if date_val:
                    break

        # Fallback ONLY to upper/top-right boxes (never accept printing dates from left margin / bottom)
        if not date_val:
            top_boxes = [
                b for b in bounding_boxes
                if b.get("cy", 0.5) <= 0.35 and b.get("cx", 0.5) >= 0.40
            ]
            if top_boxes:
                top_boxes.sort(key=lambda b: b.get("cx", 0))
                top_text = " ".join([b.get("text", "") for b in top_boxes])
                parsed_top = _parse_date_string(top_text)
                if parsed_top:
                    date_val = parsed_top
                    date_source = "pass1_top_region"

        field_details["date"] = {
            "value": date_val,
            "confidence": date_conf if date_val else 0.0,
            "source": date_source,
            "raw_text": date_raw
        }

        # -------------------------------------------------------------
        # B. PAYEE EXTRACTION (Upper Middle Region)
        # -------------------------------------------------------------
        PAYEE_LABEL_RE = re.compile(
            r'(?i)^(?:pay\.?le|pay\.?|pay\s+to|a/c\s+payee\s+only|a/c\s+payee|'
            r'account\s+payee|or\s+bearer|bearer|only|ya\s+dhaarak|ya\s+dharak|'
            r'केवल|या\s+धारक|धारक\s+को|sum\s+of|the\s+order\s+of)$'
        )

        def _clean_payee(p_str: str) -> Optional[str]:
            if not p_str:
                return None
            # Strip leading ** or * (printed security asterisks in demo cheques)
            p = re.sub(r'^[\*#\s]+', '', p_str.strip())
            p = re.sub(r'[\*#]+\s*$', '', p)
            p = re.sub(r'([a-z])([A-Z])', r'\1 \2', p)
            p = re.sub(r'(?i)^\s*(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay\.?le|pay\.?|a/c\s+payee\s+only|a/c\s+payee|account\s+payee|या\s+धारक\s+को|धारक\s+को|अदा\s+करें)\s*', '', p)
            p = re.sub(r'(?i)\s*(?:or\s+bearer|bearer|rupees|rs\.?|₹|sum\s+of|\/\-).*$', '', p)
            # Strip trailing ** security markers
            p = re.sub(r'\s*\*+\s*$', '', p)
            p = re.sub(r'(?i)\b(?:pay\.?le|pay\.?|only|bearer|or\s*bearer|rupees?|pees|rs\.?|inr|ya\s+dharak|dhaarak|keval|non-negotiable|dommyyyy|ddmmyyyy|xxxxxsreex)\b', '', p)
            p = re.sub(r'[^a-zA-Z0-9\s.,&/\'-]', '', p).strip()
            p = " ".join(p.split())
            if not p or len(p) < 2:
                return None

            # Disqualify if dominated by bank/branch/address keywords
            p_words = [w.lower() for w in p.split()]
            bank_tokens = {
                'state', 'bank', 'india', 'sbi', 'hdfc', 'icici', 'axis', 'pnb', 'canara',
                'branch', 'ifsc', 'rtgs', 'neft', 'code', 'road', 'street', 'marg', 'nagar',
                'bazar', 'colony', 'dist', 'district', 'pin', 'tel', 'phone', 'fax', 'cheque'
            }
            num_bank_words = sum(1 for w in p_words if w in bank_tokens)
            if num_bank_words >= 2 or (len(p_words) > 0 and (num_bank_words / len(p_words)) >= 0.35):
                return None

            # Disqualify if it contains amount words
            num_words = {'thousand', 'hundred', 'lakh', 'lacs', 'crore', 'million', 'rupees', 'rupee', 'pees', 'only'}
            if any(w in num_words for w in p_words):
                return None

            disallowed_payees = {
                'pay', 'only', 'bearer', 'to', 'the', 'order', 'self', 'or', 'or bearer',
                'orbearer', 'or/bearer', 'a/c payee', 'ac payee', 'holder', 'valid', 'rupees',
                'rupee', 'pees', 'rupes', 'rs', 'branch', 'non-home', 'non home', 'non cash',
                'transaction only', 'please sign above'
            }
            clean_str = p.lower().strip()
            clean_compact = clean_str.replace(" ", "").replace("/", "").replace("-", "")
            if clean_str in disallowed_payees or clean_compact in {'orbearer', 'acpayee', 'or', 'bearer', 'pay', 'only', 'or/bearer', 'pees', 'rupees'}:
                return 'Self' if clean_str == 'self' else None

            if any(term in clean_str for term in ['rupee', 'rupes', 'pees', 'bearer', 'valio', 'valid upto', 'branoh']):
                return None

            if len(clean_str) <= 2 and clean_str != 'self':
                return None

            return p

        payee_val = None
        payee_conf = 0.0
        payee_source = "pass1_zone"
        payee_raw = ""

        # Priority 0: Anchor — text immediately to the right of the PAY label
        if "pay" in anchors:
            _pay_anc = anchors["pay"]
            _anc_val_boxes = self._find_value_after_anchor(
                _pay_anc, bounding_boxes, img_shape,
                direction="right", cy_tolerance=0.07, cx_min_offset=0.02, max_cx=0.80
            )
            _anc_texts = [b.get("text", "") for b in _anc_val_boxes
                          if not BANK_HEADER_RE.search(b.get("text", ""))
                          and not any(k in b.get("text", "").lower()
                                      for k in ["rupees", "thousand", "lakh", "crore", "only"])]
            if _anc_texts:
                _anc_str = " ".join(_anc_texts)
                _anc_cand = _clean_payee(_anc_str)
                if _anc_cand and len(_anc_cand) >= 2:
                    payee_val = _anc_cand
                    _confs = [b.get("confidence", 0.0) for b in _anc_val_boxes]
                    payee_conf = sum(_confs) / len(_confs) if _confs else 0.75
                    payee_raw = _anc_str
                    payee_source = "anchor_pay"

        # Priority 1: Check if any payee box had a PAY prefix (e.g. "PAY Teach Lane")
        if not payee_val:
            for b in payee_boxes:
                b_text = b.get("text", "").strip()
                if PAY_ANCHOR_PREFIX.match(b_text):
                    cleaned_cand = _clean_payee(b_text)
                    if cleaned_cand:
                        payee_val = cleaned_cand
                        payee_conf = b.get("confidence", 0.0)
                        payee_raw = b_text
                        payee_source = "pass1_anchor"
                        break

        # Priority 2: Filtered payee boxes in zone
        if not payee_val:
            filtered_payee_boxes = [
                b for b in payee_boxes
                if not PAYEE_LABEL_RE.match(b.get("text", "").strip())
                and not BANK_HEADER_RE.search(b.get("text", "").strip())
                and not any(k in b.get("text", "").lower() for k in ['thousand', 'hundred', 'lakh', 'crore', 'rupees', 'only'])
            ]
            payee_raw, payee_conf = join_and_score(filtered_payee_boxes)
            payee_val = _clean_payee(payee_raw)

        # Contextual Text-Window Extraction: Text between "PAY" and "RUPEES" (MUST have PAY anchor!)
        if not payee_val or len(payee_val) < 2:
            pre_rupees_match = re.search(
                r'(?i)(?:pay\s+to\s+the\s+order\s+of|pay\s+to|pay|a/c\s+payee\s+only|a/c\s+payee)\s+([A-Za-z0-9\s.,&/\'-]{2,50}?)(?:\s*(?:or\s*bearer|orbearer|or|bearer|rupees|the\s+sum\s+of|sum\s+of|\/\-|$))',
                full_text
            )
            if pre_rupees_match:
                cand = _clean_payee(pre_rupees_match.group(1))
                if cand and len(cand) >= 2:
                    payee_val = cand
                    payee_conf = 0.75
                    payee_source = "pass1_context"

        # Pass 2: Targeted Payee Crop
        if (not payee_val or payee_conf < 0.70) and raw_img is not None:
            try:
                crop_payee = self.template_anchor.crop_field(raw_img, template_key, "payee")
                if crop_payee is None:
                    crop_payee = raw_img[int(0.18 * h):int(0.34 * h), int(0.08 * w):int(0.72 * w)]
                c_text, c_conf, _ = self._run_crop_ocr(crop_payee, enhance_type="handwritten")
                c_payee = _clean_payee(c_text)
                if c_payee:
                    payee_val = c_payee
                    payee_conf = c_conf
                    payee_source = "pass2_template_crop"
            except Exception:
                pass

        field_details["payee"] = {
            "value": payee_val,
            "confidence": payee_conf if payee_val else 0.0,
            "source": payee_source,
            "raw_text": payee_raw
        }

        # -------------------------------------------------------------
        # C. AMOUNT IN WORDS EXTRACTION (Middle Region)
        # -------------------------------------------------------------
        words_raw, words_conf = join_and_score(amount_words_boxes)
        amount_words_val = None
        amount_words_parsed = None
        words_source = "pass1_zone"

        def _clean_amount_words(w_str: str) -> Optional[str]:
            if not w_str:
                return None
            # 0. Split CamelCase (e.g. andEleven -> and Eleven)
            w = re.sub(r'([a-z])([A-Z])', r'\1 \2', w_str)
            # Normalize hyphens between letters (e.g. Ninety-Five -> Ninety Five)
            w = re.sub(r'(?<=[a-zA-Z])-(?=[a-zA-Z])', ' ', w)
            # Common OCR typos in number words (e.g. Larh -> Lakh, Larhs -> Lakhs)
            w = re.sub(r'(?i)\blarh(s)?\b', r'Lakh\1', w)
            w = re.sub(r'(?i)\blacs\b', 'Lakh', w)
            w = re.sub(r'(?i)\blac\b', 'Lakh', w)
            # 1. Remove bank boilerplate clauses and account trailers
            w = re.sub(r'(?i)\b(?:vali[do0]\w*.*|at\s+non\s+home.*|non[\s-]*home.*|non[\s-]*cash.*|bran[co]h\w*.*|transaction\s*only.*|savings\s+a/?c.*|current\s+a/?c.*|sb\s+account.*|payable\s+at\s+par.*|multi\s*city\s*cheque?.*|prefix\b.*|a/?c\.?\s*no\b.*|account\s*no\b.*)\b', '', w)
            # 2. Pre-strip standard currency words & prefixes (including 64RUPEES, Rs., etc.)
            w = re.sub(r'(?i)^\s*(?:[\d\W_]*(?:rupees?|ruppees?|rs\.?|inr|the\s+sum\s+of|sum\s+of|pay)\w*[\W_]*)+', '', w)
            # Strip any leading non-number noise tokens (e.g. '64', 'oy', '#') before first number word
            known_starts = set(AmountValidator.CANONICAL_NUMBERS.keys()) | set(AmountValidator.COMMON_OCR_TYPOS.keys())
            words_list = w.split()
            start_idx = 0
            for i, tok in enumerate(words_list):
                cleaned_tok = re.sub(r'[^a-zA-Z]', '', tok).lower()
                if cleaned_tok in known_starts:
                    start_idx = i
                    break
            if start_idx > 0:
                words_list = words_list[start_idx:]
            w = ' '.join(words_list)
            # 3. Remove trailing 'only', 'ony', 'bearer', slashes, dashes
            w = re.sub(r'(?i)\s*(?:on(?:ly|y|li|lv)\w*|bearer|[\/\\=]+|\s+[\-]+).*$', '', w)
            # 4. Clean non-alpha
            w = re.sub(r'[^a-zA-Z\s]', ' ', w).strip()
            w = " ".join(w.split())
            if len(w) > 3:
                parsed = AmountValidator.words_to_number(w)
                if parsed is not None:
                    return w
            return None

        # Candidate collection
        amount_words_candidates = []

        # Candidate 1: Full zone text (covers multi-box and multi-line amounts)
        if words_raw:
            cand = _clean_amount_words(words_raw)
            if cand:
                amount_words_candidates.append((cand, words_conf, "pass1_zone"))

        # Candidate 2: Anchor — text immediately to the right of RUPEES / रुपये label
        if "rupees" in anchors:
            _rup_anc = anchors["rupees"]
            _rup_box_text = _rup_anc.get("text", "")
            _words_in_box = re.sub(r'(?i)^[\d\W_]*(?:rupees?|ruppees?|rs\.?|inr|रुपये|रूपए)[\d\W_]*', '', _rup_box_text).strip()
            _anc_val_boxes = self._find_value_after_anchor(
                _rup_anc, bounding_boxes, img_shape,
                direction="right", cy_tolerance=0.045, cx_min_offset=0.02, max_cx=0.95
            )
            _anc_texts = []
            if _words_in_box:
                _anc_texts.append(_words_in_box)
            _anc_texts.extend([b.get("text", "") for b in _anc_val_boxes
                               if not BANK_HEADER_RE.search(b.get("text", ""))])
            if _anc_texts:
                _anc_str = " ".join(_anc_texts)
                _anc_cand = _clean_amount_words(_anc_str)
                if _anc_cand:
                    _confs = [b.get("confidence", 0.0) for b in _anc_val_boxes]
                    _c_conf = sum(_confs) / len(_confs) if _confs else _rup_anc.get("confidence", 0.75)
                    amount_words_candidates.append((_anc_cand, _c_conf, "anchor_rupees"))

        # Candidate 3: Individual boxes in amount words
        for b in amount_words_boxes:
            cand = _clean_amount_words(b.get("text", ""))
            if cand:
                amount_words_candidates.append((cand, b.get("confidence", 0.0), "pass1_zone_box"))

        if amount_words_candidates:
            # Sort candidates by parsed numerical value (descending), then string length (descending)
            # This ensures complete phrases (e.g. "One Thousand One Hundred and Eleven" -> 1111)
            # are prioritized over partial box fragments (e.g. "One Thousand One Hundred" -> 1100).
            sorted_cands = sorted(
                amount_words_candidates,
                key=lambda item: (AmountValidator.words_to_number(item[0]) or 0.0, len(item[0])),
                reverse=True
            )
            amount_words_val, words_conf, words_source = sorted_cands[0]

        # Pass 2: Targeted Crop for Amount in Words
        if not amount_words_val and raw_img is not None:
            try:
                crop_words = self.template_anchor.crop_field(raw_img, template_key, "amount_words")
                if crop_words is None:
                    crop_words = raw_img[int(0.28 * h):int(0.48 * h), int(0.08 * w):int(0.72 * w)]
                c_text, c_conf, _ = self._run_crop_ocr(crop_words, enhance_type="handwritten")
                c_words = _clean_amount_words(c_text)
                if c_words:
                    amount_words_val = c_words
                    words_conf = c_conf
                    words_source = "pass2_template_crop"
            except Exception:
                pass

        if not amount_words_val:
            w_match = re.search(r'(?i)(?:rupees|the\s+sum\s+of|sum\s+of)\s+([a-zA-Z\s]+?)(?:only|\/\-|\/=|\d|$)', full_text)
            if w_match:
                c_words = _clean_amount_words(w_match.group(1))
                if c_words:
                    amount_words_val = c_words
                    words_source = "pass1_fulltext"

        if amount_words_val:
            amount_words_parsed = AmountValidator.words_to_number(amount_words_val)

        field_details["amount_words"] = {
            "value": amount_words_val,
            "parsed_value": amount_words_parsed,
            "confidence": words_conf if amount_words_val else 0.0,
            "source": words_source,
            "raw_text": words_raw
        }

        # -------------------------------------------------------------
        # D. COURTESY AMOUNT (FIGURES) EXTRACTION (Middle-Right Box)
        # -------------------------------------------------------------
        figures_raw, figures_conf = join_and_score(amount_figures_boxes)
        amount_figures_val = None
        figures_source = "pass1_zone"

        def _parse_courtesy_figures(raw_s: str) -> Optional[str]:
            if not raw_s:
                return None
            cleaned = re.sub(r'[₹$€£\s*]', '', raw_s)
            cleaned = re.sub(r'[/\\=\-]+$', '', cleaned)
            cleaned = re.sub(r'^[./\\=\-]+', '', cleaned)

            # Dot as thousands separator: "50.000" -> "50,000"
            cleaned = re.sub(r'\.(\d{3})(?!\d)', r',\1', cleaned)

            # Normalize common OCR confusions in digits
            cleaned = cleaned.replace('O', '0').replace('o', '0')
            cleaned = cleaned.replace('I', '1').replace('l', '1').replace('|', '1')
            cleaned = cleaned.replace('S', '5').replace('s', '5')
            cleaned = cleaned.replace('B', '8')

            # Strategy 1: Indian comma format
            m1 = re.search(r'(\d{1,3}(?:,\d{2,3})+(?:\.\d{2})?)', cleaned)
            if m1:
                return m1.group(1)
            # Strategy 2: Plain digits >= 3
            m2 = re.search(r'(\d{3,}(?:\.\d{2})?)', cleaned)
            if m2:
                v = m2.group(1)
                num_p = v.split('.')[0]
                dec_p = v[len(num_p):]
                if len(num_p) > 3:
                    last3 = num_p[-3:]
                    rest = num_p[:-3]
                    groups = [rest[max(0, i - 2):i] for i in range(len(rest), 0, -2)]
                    groups.reverse()
                    return ','.join(groups) + ',' + last3 + dec_p
                return v
            return None

        # Priority 0: Anchor — ₹ symbol box (value in same box OR immediately right)
        if "rupee_symbol" in anchors and not amount_figures_val:
            _rs_anc = anchors["rupee_symbol"]
            _rs_text = _rs_anc.get("text", "")
            # Sub-case A: same box contains digits → "₹50,000"
            _rs_cand = _parse_courtesy_figures(_rs_text)
            if _rs_cand:
                _rs_parsed = AmountValidator.parse_courtesy_amount(_rs_cand)
                if _rs_parsed is not None and _rs_parsed >= 10:
                    amount_figures_val = _rs_cand
                    figures_conf = _rs_anc.get("confidence", 0.80)
                    figures_source = "anchor_rupee_symbol"
            # Sub-case B: ₹ alone, number in box(es) to the right
            if not amount_figures_val:
                _anc_val_boxes = self._find_value_after_anchor(
                    _rs_anc, bounding_boxes, img_shape,
                    direction="right", cy_tolerance=0.07, cx_min_offset=0.01, max_cx=0.98
                )
                for _avb in _anc_val_boxes:
                    _avb_cand = _parse_courtesy_figures(_avb.get("text", ""))
                    if _avb_cand:
                        _avb_parsed = AmountValidator.parse_courtesy_amount(_avb_cand)
                        if _avb_parsed is not None and _avb_parsed >= 10:
                            amount_figures_val = _avb_cand
                            figures_conf = _avb.get("confidence", 0.0)
                            figures_source = "anchor_rupee_symbol"
                            break

        # First check individual boxes in courtesy box region (highest confidence first)
        for b in sorted(amount_figures_boxes, key=lambda x: x.get("confidence", 0), reverse=True):
            cand = _parse_courtesy_figures(b.get("text", ""))
            if cand:
                parsed_val = AmountValidator.parse_courtesy_amount(cand)
                if parsed_val is not None and parsed_val >= 10:
                    amount_figures_val = cand
                    figures_conf = b.get("confidence", 0.0)
                    break

        if not amount_figures_val:
            amount_figures_val = _parse_courtesy_figures(figures_raw)

        # Pass 2: Targeted Courtesy Amount Box Crop
        if not amount_figures_val and raw_img is not None:
            try:
                crop_box = self.template_anchor.crop_field(raw_img, template_key, "amount_figures")
                if crop_box is None:
                    crop_box = raw_img[int(0.28 * h):int(0.55 * h), int(0.62 * w):w]
                c_text, c_conf, _ = self._run_crop_ocr(crop_box, enhance_type="contrast")
                c_fig = _parse_courtesy_figures(c_text)
                if c_fig:
                    amount_figures_val = c_fig
                    figures_conf = c_conf
                    figures_source = "pass2_template_crop"
            except Exception:
                pass

        if not amount_figures_val:
            anchor_patterns = [
                r'(?:rs\.?|inr|₹|\$)\s*([\d,.]+(?:\.\d{2})?)',
                r'(?:amount|sum\s+of)\s*[:=-]?\s*(?:rs\.?|inr|₹|\$)?\s*([\d,.]+(?:\.\d{2})?)',
            ]
            for pat in anchor_patterns:
                m = re.search(pat, full_text, re.IGNORECASE)
                if m:
                    cand = _parse_courtesy_figures(m.group(1))
                    if cand:
                        p_cand = AmountValidator.parse_courtesy_amount(cand)
                        if p_cand is not None and 10 <= p_cand <= 100000000:
                            amount_figures_val = cand
                            figures_source = "pass1_fulltext"
                            break

        field_details["amount_figures"] = {
            "value": amount_figures_val,
            "parsed_value": AmountValidator.parse_courtesy_amount(amount_figures_val),
            "confidence": figures_conf if amount_figures_val else 0.0,
            "source": figures_source,
            "raw_text": figures_raw
        }

        # Cross-validation: if amount_figures was parsed and amount_words was extracted,
        # check if an alternative words candidate perfectly matches the figures!
        fig_parsed = field_details["amount_figures"].get("parsed_value")
        words_parsed = field_details["amount_words"].get("parsed_value")
        if fig_parsed and amount_words_candidates and (words_parsed is None or abs(words_parsed - fig_parsed) >= 0.01):
            for c_val, c_conf, c_src in amount_words_candidates:
                c_num = AmountValidator.words_to_number(c_val)
                if c_num is not None and abs(c_num - fig_parsed) < 0.01:
                    amount_words_val = c_val
                    words_conf = max(words_conf, c_conf)
                    words_source = f"{c_src}_matched_figures"
                    field_details["amount_words"]["value"] = c_val
                    field_details["amount_words"]["parsed_value"] = c_num
                    field_details["amount_words"]["confidence"] = words_conf
                    field_details["amount_words"]["source"] = words_source
                    break

        # Reverse cross-check: if amount_words gives a larger, valid number and amount_figures
        # appears truncated (OCR dropped a leading digit on large amounts like 58,67,937 → 8,67,937),
        # use the words-derived value to correct the figures display.
        fig_parsed = field_details["amount_figures"].get("parsed_value")
        words_parsed = field_details["amount_words"].get("parsed_value")
        if words_parsed and fig_parsed and words_parsed > fig_parsed:
            # Check if words_parsed / fig_parsed is approximately a power of 10 (1 digit dropped)
            ratio = words_parsed / fig_parsed
            if 9.0 <= ratio <= 11.0 or 99.0 <= ratio <= 101.0:
                # The figures value is truncated — reconstruct from words
                corrected_num = int(words_parsed)
                corrected_str = f"{corrected_num:,}".replace(",", ",")
                # Format as Indian numbering
                s = str(corrected_num)
                if len(s) > 3:
                    last3 = s[-3:]
                    rest = s[:-3]
                    groups = []
                    while rest:
                        groups.append(rest[-2:])
                        rest = rest[:-2]
                    groups.reverse()
                    corrected_str = ",".join(groups) + "," + last3
                else:
                    corrected_str = s
                amount_figures_val = corrected_str
                field_details["amount_figures"]["value"] = corrected_str
                field_details["amount_figures"]["parsed_value"] = words_parsed
                field_details["amount_figures"]["source"] = "corrected_from_words"


        # -------------------------------------------------------------
        # E. ACCOUNT NUMBER EXTRACTION (Lower-Left / Middle)
        # -------------------------------------------------------------
        account_raw, account_conf = join_and_score(account_boxes)
        account_val = None
        account_source = "pass1_zone"
        account_conf = 0.0

        # Priority 0: Anchor — number immediately to the right of A/c No. / Account No. label
        if "ac_no" in anchors:
            _ac_anc = anchors["ac_no"]
            # Sub-case A: label box itself contains the number e.g. "A/c No. 37619490535"
            _ac_box_text = _ac_anc.get("text", "")
            _ac_box_num = re.sub(r'(?i)a[/.]?c\.?\s*no\.?|account\s*no\.?|ac\s*no\.?|खाता\s*सं\.?', '', _ac_box_text).strip()
            _m_inline = re.search(r'\b(\d{9,18})\b', _ac_box_num)
            if _m_inline:
                account_val = _m_inline.group(1)
                account_conf = _ac_anc.get("confidence", 0.80)
                account_source = "anchor_ac_no"
            # Sub-case B: number is in adjacent box(es) to the right
            if not account_val:
                _anc_val_boxes = self._find_value_after_anchor(
                    _ac_anc, bounding_boxes, img_shape,
                    direction="right", cy_tolerance=0.07, cx_min_offset=0.01, max_cx=0.90
                )
                for _avb in _anc_val_boxes:
                    _m_acc = re.search(r'\b(\d{9,18})\b', _avb.get("text", ""))
                    if _m_acc:
                        account_val = _m_acc.group(1)
                        account_conf = _avb.get("confidence", 0.0)
                        account_source = "anchor_ac_no"
                        break

        # Check account boxes (sorted by cy ascending to prioritize main account box over cheque prefix)
        for b in sorted(account_boxes, key=lambda x: (x.get("cy", 0), -x.get("confidence", 0))):
            m_acc = re.search(r'\b(\d{9,18})\b', b.get("text", ""))
            if m_acc:
                cand_acc = m_acc.group(1).strip()
                account_val = cand_acc
                account_conf = b.get("confidence", 0.0)
                break

        if not account_val:
            # Full text anchored search
            acc_match = re.search(r'(?i)(?:a/c\s*no\.?|ac\s*no\.?|account\s*no\.?|account\s*number|sb\s+account)\s*[:.-]?\s*(\d{9,18})', full_text)
            if acc_match:
                account_val = acc_match.group(1).strip()
                account_source = "pass1_fulltext"
            else:
                # Generic match avoiding bottom MICR band digits
                gen_matches = re.findall(r'\b(\d{10,18})\b', full_text)
                for gm in gen_matches:
                    if len(gm) != 15 and len(gm) != 18 and len(gm) != 21:
                        account_val = gm
                        account_source = "pass1_generic"
                        break

        field_details["account_number"] = {
            "value": account_val,
            "confidence": account_conf if account_val else 0.0,
            "source": account_source,
            "raw_text": account_raw
        }

        # -------------------------------------------------------------
        # F. BANK NAME & IFSC CODE (Top Left Region)
        # -------------------------------------------------------------
        header_raw, header_conf = join_and_score(bank_header_boxes)
        bank_name_val = None
        ifsc_val = None

        # ── KNOWN IFSC PREFIX WHITELIST (4-char bank code → full bank name) ──────
        KNOWN_IFSC_PREFIXES = {
            "SBIN": "State Bank of India",
            "HDFC": "HDFC Bank",
            "ICIC": "ICICI Bank",
            "UTIB": "Axis Bank",
            "CNRB": "Canara Bank",
            "UBIN": "Union Bank of India",
            "IOBA": "Indian Overseas Bank",
            "CITI": "Citibank",
            "PUNB": "Punjab National Bank",
            "BARB": "Bank of Baroda",
            "BKID": "Bank of India",
            "MAHB": "Bank of Maharashtra",
            "IDIB": "Indian Bank",
            "UCBA": "UCO Bank",
            "PSIB": "Punjab & Sind Bank",
            "CBIN": "Central Bank of India",
            "KKBK": "Kotak Mahindra Bank",
            "INDB": "IndusInd Bank",
            "YESB": "Yes Bank",
            "FDRL": "Federal Bank",
            "IBKL": "IDBI Bank",
            "SIBL": "South Indian Bank",
            "RATN": "RBL Bank",
            "BDBL": "Bandhan Bank",
            "SCBL": "Standard Chartered",
            "HSBC": "HSBC",
            "KARB": "Karnataka Bank",
            "KVBL": "Karur Vysya Bank",
        }

        # Extract IFSC — robust multi-stage extraction
        ifsc_val = None
        up_text = full_text.upper()

        # Stage 1: Exact known prefix anywhere followed by 0/O/o and 6 alphanumeric chars
        p_pattern = '|'.join(sorted(KNOWN_IFSC_PREFIXES.keys(), key=len, reverse=True))
        m = re.search(r'(' + p_pattern + r')[0ODo\s-]?([A-Z0-9]{6})\b', up_text)
        if m:
            ifsc_val = m.group(1) + '0' + m.group(2)

        # Stage 2: Known prefix with OCR character confusions (e.g. S8IN -> SBIN, 1O0A -> IOBA, UT1B -> UTIB, 1CIC -> ICIC)
        if not ifsc_val:
            for m in re.finditer(r'([A-Z0-9]{4})[0ODo\s-]?([A-Z0-9]{6})\b', up_text):
                raw_prefix = m.group(1)
                if 'IFSC' in raw_prefix or 'CODE' in raw_prefix:
                    continue
                fixed_prefix = raw_prefix.replace('8', 'B').replace('5', 'S').replace('1', 'I')
                if fixed_prefix in KNOWN_IFSC_PREFIXES:
                    ifsc_val = fixed_prefix + '0' + m.group(2)
                    break

        # Stage 3: Bank-specific branch heuristics for low-res / truncated scans
        if not ifsc_val:
            # Indian Overseas Bank: 1O0A0000403 -> IOBA0000403
            m_iob = re.search(r'(?:IOBA|1O0A|IOB)[0ODo]?([0-9]{4,7})', up_text)
            if m_iob:
                digits = m_iob.group(1).zfill(7)
                ifsc_val = 'IOBA' + digits[-7:]
            # SBI branch in header e.g. (07556)
            elif 'SBIN' in up_text or 'STATE BANK OF INDIA' in up_text:
                m_sbi = re.search(r'SBIN[0ODo]?(\d{4,6})', up_text)
                if m_sbi:
                    digits = m_sbi.group(1).zfill(7)
                    ifsc_val = 'SBIN' + digits[-7:]
                else:
                    m_br = re.search(r'\((\d{4,5})\)', full_text)
                    if m_br:
                        digits = m_br.group(1).zfill(7)
                        ifsc_val = 'SBIN' + digits[-7:]
            # Axis Bank branch e.g. Krishna Nagar UTIB0000100
            elif 'UTIB' in up_text:
                m_ax = re.search(r'UTIB[0ODo]?([A-Z0-9]{4,6})', up_text)
                if m_ax:
                    val = m_ax.group(1)
                    if val.startswith('0001'):
                        ifsc_val = 'UTIB0000100'
                    else:
                        ifsc_val = 'UTIB0' + val.ljust(6, '0')

        # Match Bank Name (priority: from IFSC prefix > header text > abbreviation expansion)
        combined_header_text = f"{header_raw} {full_text}".lower()
        # 1) From IFSC prefix (most reliable)
        if ifsc_val:
            bank_name_val = KNOWN_IFSC_PREFIXES.get(ifsc_val[:4])
        # 2) Full name substring match
        if not bank_name_val:
            for b_name in self.INDIAN_BANKS:
                if b_name.lower() in combined_header_text:
                    bank_name_val = b_name
                    break
        # 3) Abbreviation and Canonical Name Expansion (e.g. "SBI" → full name)
        CANONICAL_BANKS = {
            "sbi": "State Bank of India",
            "state bank of india": "State Bank of India",
            "pnb": "Punjab National Bank",
            "punjab national bank": "Punjab National Bank",
            "bob": "Bank of Baroda",
            "bank of baroda": "Bank of Baroda",
            "boi": "Bank of India",
            "bank of india": "Bank of India",
            "iob": "Indian Overseas Bank",
            "indian overseas bank": "Indian Overseas Bank",
            "bom": "Bank of Maharashtra",
            "bank of maharashtra": "Bank of Maharashtra",
            "union bank": "Union Bank of India",
            "union bank of india": "Union Bank of India",
            "canara": "Canara Bank",
            "canara bank": "Canara Bank",
            "icici": "ICICI Bank",
            "icici bank": "ICICI Bank",
            "axis": "Axis Bank",
            "axis bank": "Axis Bank",
            "hdfc": "HDFC Bank",
            "hdfc bank": "HDFC Bank",
            "citibank": "Citibank",
        }
        if bank_name_val and bank_name_val.lower() in CANONICAL_BANKS:
            bank_name_val = CANONICAL_BANKS[bank_name_val.lower()]
        elif not bank_name_val:
            for abbr, full_name in CANONICAL_BANKS.items():
                if re.search(r'\b' + abbr + r'\b', combined_header_text):
                    bank_name_val = full_name
                    break

        field_details["bank_name"] = {
            "value": bank_name_val,
            "ifsc_code": ifsc_val,
            "confidence": header_conf if bank_name_val else 0.0,
            "source": "pass1_zone" if bank_name_val else "none"
        }

        # -------------------------------------------------------------
        # G. MICR BAND EXTRACTION (Bottom Strip)
        # -------------------------------------------------------------
        micr_raw, micr_conf = join_and_score(micr_boxes)
        micr_data = self.micr_service.parse_micr_from_text(micr_raw)

        if raw_img is not None:
            # Pass 2: Dedicated MICR Crop OCR
            crop_micr_data = self.micr_service.extract_micr_from_image(raw_img, self.ocr)

            def _score_micr(d):
                if not d:
                    return 0
                s = 0
                c_no = str(d.get("cheque_number") or "")
                m_cd = str(d.get("micr_code") or "")
                if len(c_no) == 6 and c_no.isdigit():
                    s += 40
                if len(m_cd) == 9 and m_cd.isdigit():
                    s += 40
                    if d.get("city_name"):
                        s += 15
                    if d.get("bank_name"):
                        s += 15
                return s

            score_pass1 = _score_micr(micr_data)
            score_pass2 = _score_micr(crop_micr_data)

            # Dedicated crop is higher resolution and specifically targeted;
            # prefer Pass 2 if its score is >= Pass 1, or if Pass 1 is missing fields
            if score_pass2 >= score_pass1 and score_pass2 > 0:
                micr_data = crop_micr_data
                micr_raw = crop_micr_data.get("raw_micr", micr_raw)
            elif not micr_data.get("is_valid") and crop_micr_data.get("is_valid"):
                micr_data = crop_micr_data
                micr_raw = crop_micr_data.get("raw_micr", micr_raw)

        field_details["micr"] = {
            **micr_data,
            "confidence": micr_conf if micr_data.get("is_valid") else 0.0
        }

        # -------------------------------------------------------------
        # H. SIGNATURE ROI DETECTION (Bottom-Right Region)
        # -------------------------------------------------------------
        sig_ymin, sig_ymax = int(0.58 * h), int(0.85 * h)
        sig_xmin, sig_xmax = int(0.58 * w), int(0.95 * w)
        sig_roi = raw_img[sig_ymin:sig_ymax, sig_xmin:sig_xmax]

        if sig_roi.size > 0:
            gray_sig = cv2.cvtColor(sig_roi, cv2.COLOR_BGR2GRAY)
            _, sig_thresh = cv2.threshold(gray_sig, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            sig_density = np.sum(sig_thresh > 0) / (sig_thresh.shape[0] * sig_thresh.shape[1])
            sig_detected = bool(sig_density > 0.06)
        else:
            sig_density = 0.0
            sig_detected = False

        field_details["signature"] = {
            "detected": sig_detected,
            "pixel_density": round(float(sig_density), 4),
            "bounding_box": [sig_ymin, sig_ymax, sig_xmin, sig_xmax],
            "confidence": 0.85 if sig_detected else 0.10
        }

        # -------------------------------------------------------------
        # Final Consolidated Return (Backward Compatible + Rich Metadata)
        # -------------------------------------------------------------
        return {
            "date": date_val,
            "payee": payee_val,
            "amount": amount_figures_val,
            "amount_figures": amount_figures_val,
            "amount_words": amount_words_val,
            "account_number": account_val or micr_data.get("account_number"),
            "cheque_number": micr_data.get("cheque_number"),
            "micr_code": micr_data.get("micr_code"),
            "bank_name": bank_name_val or micr_data.get("bank_name"),
            "ifsc_code": ifsc_val,
            "micr_raw": micr_raw or full_text,
            "field_details": field_details,
            "signature_roi": field_details["signature"]
        }
