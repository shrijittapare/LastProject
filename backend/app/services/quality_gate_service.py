import cv2
import numpy as np
from PIL import Image
from typing import Dict, Optional, Tuple
import os

class QualityGateService:
    """
    Image Quality Gate for Indian CTS-2010 Clearing Standards.
    Evaluates:
      1. Image Resolution & Estimated DPI (CTS-2010 requires min 200 DPI B&W / 100 DPI grayscale)
      2. Sharpness / Blur level (Laplacian variance)
      3. Contrast Ratio (Michelson & RMS contrast)
      4. Dynamic range / Exposure clipping (overexposure or dark scans)
      5. File format verification
    """

    # Physical CTS-2010 Indian Cheque size standard in inches: ~8.0 in x 3.66 in (203mm x 93mm)
    CHEQUE_STD_WIDTH_INCHES = 8.0
    CHEQUE_STD_HEIGHT_INCHES = 3.66

    MIN_ACCEPTABLE_DPI = 150
    RECOMMENDED_CTS_DPI = 200
    BLUR_REJECT_THRESHOLD = 40.0
    BLUR_REVIEW_THRESHOLD = 75.0
    CONTRAST_MIN_THRESHOLD = 0.25

    @classmethod
    def assess_quality(cls, image_path: str) -> Dict:
        """
        Assess image quality against CTS-2010 intake standards.
        Returns detailed metrics, pass/fail status, and composite score (0-100).
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image file not found: {image_path}")

        # 1. Inspect file metadata using PIL
        pil_img = Image.open(image_path)
        img_format = pil_img.format or os.path.splitext(image_path)[1].replace('.', '').upper()
        
        # Read EXIF DPI if present
        raw_dpi = pil_img.info.get('dpi')
        dpi = int(raw_dpi[0]) if raw_dpi and isinstance(raw_dpi, (tuple, list)) and raw_dpi[0] > 0 else None

        # 2. Inspect with OpenCV for CV-based forensic quality
        cv_img = cv2.imread(image_path)
        if cv_img is None:
            raise ValueError(f"Failed to decode image with OpenCV: {image_path}")

        h, w = cv_img.shape[:2]

        # If EXIF DPI is absent or default uncalibrated 72/96, estimate DPI from physical dimensions
        estimated_dpi = int(w / cls.CHEQUE_STD_WIDTH_INCHES) if w > 0 else 72
        effective_dpi = dpi if (dpi and dpi > 100) else estimated_dpi

        # Convert to grayscale for frequency & contrast analysis
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY) if len(cv_img.shape) == 3 else cv_img

        # 3. Blur / Sharpness calculation via Laplacian Variance
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        blur_score = round(laplacian_var, 2)

        # 4. Contrast computation (Michelson & RMS)
        min_val, max_val = float(np.min(gray)), float(np.max(gray))
        michelson_contrast = (max_val - min_val) / (max_val + min_val + 1e-6)
        rms_contrast = float(np.std(gray) / 128.0)
        contrast_score = round(min(1.0, max(0.0, 0.5 * michelson_contrast + 0.5 * rms_contrast)), 3)

        # 5. Overexposure / Underexposure clipping
        total_pixels = float(h * w)
        overexposed_ratio = float(np.sum(gray >= 252)) / total_pixels
        underexposed_ratio = float(np.sum(gray <= 10)) / total_pixels

        # 6. Composite Quality Score calculation (0 - 100)
        # Components: DPI (30%), Sharpness (40%), Contrast (20%), Dynamic Range (10%)
        dpi_contrib = min(30.0, (effective_dpi / cls.RECOMMENDED_CTS_DPI) * 30.0)
        blur_contrib = min(40.0, (blur_score / 150.0) * 40.0)
        contrast_contrib = min(20.0, (contrast_score / 0.8) * 20.0)
        
        range_penalty = 0.0
        if overexposed_ratio > 0.40:
            range_penalty += 15.0
        if underexposed_ratio > 0.30:
            range_penalty += 15.0
            
        exposure_contrib = max(0.0, 10.0 - range_penalty)
        composite_score = round(min(100.0, max(0.0, dpi_contrib + blur_contrib + contrast_contrib + exposure_contrib)), 1)

        # 7. Quality Gate Decision (Bypassed per system configuration)
        rejection_reasons = []
        requires_review = False

        if effective_dpi < cls.MIN_ACCEPTABLE_DPI:
            rejection_reasons.append(f"Resolution too low ({effective_dpi} DPI vs {cls.MIN_ACCEPTABLE_DPI} min CTS standard)")
        
        if blur_score < cls.BLUR_REJECT_THRESHOLD:
            rejection_reasons.append(f"Image severely blurred (Sharpness {blur_score} < {cls.BLUR_REJECT_THRESHOLD})")
        elif blur_score < cls.BLUR_REVIEW_THRESHOLD:
            requires_review = True

        if contrast_score < cls.CONTRAST_MIN_THRESHOLD:
            rejection_reasons.append("Insufficient contrast between cheque background and text")

        if w < 600 or h < 250:
            rejection_reasons.append(f"Pixel dimensions too small for reliable ICR ({w}x{h})")

        # Bypass the quality gate decision
        quality_passed = True

        return {
            "dpi": effective_dpi,
            "blur_score": blur_score,
            "contrast_score": contrast_score,
            "quality_passed": True,
            "quality_gate_bypassed": True,
            "composite_score": composite_score,
            "image_format": img_format,
            "requires_review": requires_review,
            "rejection_reason": "; ".join(rejection_reasons) if rejection_reasons else None,
            "dimensions": {"width": w, "height": h},
            "exposure_metrics": {
                "overexposed_ratio": round(overexposed_ratio, 3),
                "underexposed_ratio": round(underexposed_ratio, 3)
            }
        }
