import json
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Optional, Tuple

# Load template registry once at module level
_TEMPLATE_PATH = Path(__file__).parent / "bank_templates.json"
with open(_TEMPLATE_PATH, "r", encoding="utf-8") as _f:
    _TEMPLATES: Dict = json.load(_f)

# Build fast lookup maps
_BANK_NAME_TO_KEY: Dict[str, str] = {}
_IFSC_PREFIX_TO_KEY: Dict[str, str] = {}
_MICR_CODE_TO_KEY: Dict[str, str] = {}

for _key, _tpl in _TEMPLATES.items():
    if _key.startswith("_"):
        continue
    for _name in _tpl.get("bank_names", []):
        _BANK_NAME_TO_KEY[_name.lower()] = _key
    if _tpl.get("ifsc_prefix"):
        _IFSC_PREFIX_TO_KEY[_tpl["ifsc_prefix"].upper()] = _key
    if _tpl.get("micr_bank_code"):
        _MICR_CODE_TO_KEY[_tpl["micr_bank_code"]] = _key


class TemplateAnchorService:
    """
    Spatial Template Anchoring — Layer 1 of the fraud detection pipeline.

    Identifies the bank from OCR pass-1 metadata (bank name, IFSC prefix,
    or MICR bank code) and returns bank-specific ROI crop coordinates
    calibrated from visual analysis of CTS-2010 cheque samples.

    If no template matches, gracefully falls back to the generic '_fallback' zones
    so the rest of the pipeline is unaffected.
    """

    FIELD_NAMES = [
        "bank_header", "date", "payee", "amount_words",
        "amount_figures", "account_number", "signature", "micr"
    ]

    # Fields that use handwritten OCR enhancement
    HANDWRITTEN_FIELDS = {"payee", "amount_words", "date", "signature"}
    # Fields that use MICR-specific enhancement
    MICR_FIELDS = {"micr"}
    # Fields that use high-contrast enhancement
    CONTRAST_FIELDS = {"amount_figures"}

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def identify_template_key(
        self,
        bank_name: Optional[str] = None,
        ifsc_code: Optional[str] = None,
        micr_code: Optional[str] = None,
    ) -> str:
        """
        Resolve the best-matching bank template key from available signals.
        Priority: bank_name → IFSC prefix → MICR bank code → _fallback
        Returns the template key string (e.g. 'sbi', 'axis', '_fallback').
        """
        # 1. Bank name match (case-insensitive substring)
        if bank_name:
            bn_lower = bank_name.lower().strip()
            for known_name, key in _BANK_NAME_TO_KEY.items():
                if known_name in bn_lower or bn_lower in known_name:
                    return key

        # 2. IFSC prefix (first 4 chars)
        if ifsc_code and len(ifsc_code) >= 4:
            prefix = ifsc_code[:4].upper()
            if prefix in _IFSC_PREFIX_TO_KEY:
                return _IFSC_PREFIX_TO_KEY[prefix]

        # 3. MICR 9-digit code → bank code is chars 3-6
        if micr_code and len(micr_code) == 9:
            bank_code = micr_code[3:6]
            if bank_code in _MICR_CODE_TO_KEY:
                return _MICR_CODE_TO_KEY[bank_code]

        return "_fallback"

    def get_template(self, template_key: str) -> Dict:
        """Return the full template dict for a given key."""
        return _TEMPLATES.get(template_key, _TEMPLATES["_fallback"])

    def get_roi_zones(
        self, template_key: str, img_h: int, img_w: int
    ) -> Dict[str, Dict[str, int]]:
        """
        Convert normalized [0,1] zone fractions to absolute pixel coordinates
        for a given image size. Returns dict of field → {y1, y2, x1, x2} in pixels.
        """
        zones = self.get_template(template_key).get("zones", {})
        pixel_zones: Dict[str, Dict[str, int]] = {}
        for field, z in zones.items():
            pixel_zones[field] = {
                "y1": int(z["y1"] * img_h),
                "y2": int(z["y2"] * img_h),
                "x1": int(z["x1"] * img_w),
                "x2": int(z["x2"] * img_w),
            }
        return pixel_zones

    def get_roi_zones_normalized(self, template_key: str) -> Dict[str, Dict[str, float]]:
        """
        Return normalized (0.0–1.0) zone fractions — used by the frontend
        SVG overlay to position field rectangles without knowing image dimensions.
        """
        return self.get_template(template_key).get("zones", {})

    def crop_field(
        self, image: np.ndarray, template_key: str, field: str
    ) -> Optional[np.ndarray]:
        """
        Crop and return the ROI for a specific field from the cheque image.
        Returns None if field not in template or image is too small.
        """
        h, w = image.shape[:2]
        zones = self.get_roi_zones(template_key, h, w)
        z = zones.get(field)
        if z is None:
            return None

        y1, y2, x1, x2 = z["y1"], z["y2"], z["x1"], z["x2"]
        # Safety clamp
        y1, y2 = max(0, y1), min(h, y2)
        x1, x2 = max(0, x1), min(w, x2)

        if y2 <= y1 or x2 <= x1:
            return None

        return image[y1:y2, x1:x2]

    def get_ocr_enhance_type(self, field: str) -> str:
        """
        Return the recommended OCR enhancement mode for a given field name,
        compatible with OCRService._run_crop_ocr(enhance_type=...).
        """
        if field in self.MICR_FIELDS:
            return "micr"
        if field in self.HANDWRITTEN_FIELDS:
            return "handwritten"
        if field in self.CONTRAST_FIELDS:
            return "contrast"
        return "normal"

    def get_all_field_crops(
        self, image: np.ndarray, template_key: str
    ) -> Dict[str, Tuple[Optional[np.ndarray], str]]:
        """
        Return all field crops for a given image + template.
        Result: { field_name: (crop_ndarray_or_None, enhance_type) }
        """
        result = {}
        for field in self.FIELD_NAMES:
            crop = self.crop_field(image, template_key, field)
            enhance = self.get_ocr_enhance_type(field)
            result[field] = (crop, enhance)
        return result

    def get_overlay_metadata(
        self, template_key: str, field_confidences: Optional[Dict[str, float]] = None
    ) -> Dict:
        """
        Build the overlay metadata dict sent to the frontend for SVG rendering.
        Returns normalized zones + per-field confidence + bank color.
        """
        template = self.get_template(template_key)
        zones_norm = self.get_roi_zones_normalized(template_key)
        confidences = field_confidences or {}

        fields_meta = {}
        for field, zone in zones_norm.items():
            conf = confidences.get(field, None)
            color = self._confidence_color(conf)
            fields_meta[field] = {
                "zone": zone,
                "confidence": conf,
                "color": color,
                "label": field.replace("_", " ").title(),
            }

        return {
            "template_key": template_key,
            "bank_label": template.get("label", "Unknown Bank"),
            "bank_color": template.get("color", "#6b7280"),
            "fields": fields_meta,
        }

    # ------------------------------------------------------------------ #
    # Private helpers                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _confidence_color(confidence: Optional[float]) -> str:
        """Map confidence score to a hex color for the SVG overlay."""
        if confidence is None:
            return "#6b7280"   # gray — not extracted
        if confidence >= 0.80:
            return "#16a34a"   # green — high confidence
        if confidence >= 0.50:
            return "#d97706"   # amber — medium confidence
        return "#dc2626"       # red — low confidence / mismatch
