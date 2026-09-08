"""
Enhanced Signature Verification Engine — Phase 1 & Phase 3 Integration.

Techniques:
  - Bank-template-aware signature ROI extraction
  - Horizontal printed guideline suppression
  - Tight ink bounding-box auto-crop
  - SSIM structural similarity
  - ORB keypoint matching (Hamming BFMatcher)
  - Hu Moments shape correlation
  - HOG + Cosine similarity (stroke direction distribution)
  - Skeletonization topology (branch & endpoint comparison)
  - Stroke-width variance (pen pressure consistency)
  - Base64 encoded crops + colorized difference heatmap for UI
  - Siamese CNN embedding (Phase 3, optional)
"""

import cv2
import numpy as np
import base64
from typing import Dict, Optional, Tuple, List
from pathlib import Path
from skimage.metrics import structural_similarity as ssim
from skimage.feature import hog
from skimage.morphology import skeletonize, thin
from scipy.spatial.distance import cosine as cosine_distance
from scipy.ndimage import label as scipy_label


class SignatureService:
    """
    Multi-modal signature verification engine.
    Extracts and compares signature ROIs using 6 complementary metrics,
    enriches output with base64 image crops and diff heatmap for the frontend.
    """

    METRIC_WEIGHTS = {
        "ssim":           0.15,
        "orb":            0.15,
        "hu_moments":     0.10,
        "hog_cosine":     0.25,
        "skeleton_topo":  0.20,
        "stroke_width":   0.15,
    }

    def __init__(self):
        self.orb = cv2.ORB_create(nfeatures=600)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        self._siamese_service = None  # Lazy-loaded in Phase 3

    # ------------------------------------------------------------------ #
    # ROI Extraction                                                        #
    # ------------------------------------------------------------------ #

    def extract_signature_roi_from_template(
        self,
        image: np.ndarray,
        template_key: Optional[str] = None,
        ocr_fields: Optional[Dict] = None,
    ) -> np.ndarray:
        """
        Primary ROI extraction. Uses bank-specific zone from TemplateAnchorService
        when a template_key is available, otherwise falls back to the heuristic crop.
        """
        if template_key and template_key not in ("generic", "_fallback", None):
            try:
                from .template_anchor_service import TemplateAnchorService
                svc = TemplateAnchorService()
                crop = svc.crop_field(image, template_key, "signature")
                if crop is not None and crop.size > 0:
                    return crop
            except Exception:
                pass  # Graceful fallback

        return self.extract_signature_roi(image)

    def extract_signature_roi(
        self,
        image: np.ndarray,
        bounding_box: Optional[List[int]] = None,
    ) -> np.ndarray:
        """
        Heuristic fallback: bottom-right quadrant above the MICR band.
        """
        height, width = image.shape[:2]

        if bounding_box and len(bounding_box) == 4:
            ymin, ymax, xmin, xmax = bounding_box
            ymin = max(0, min(height, ymin))
            ymax = max(0, min(height, ymax))
            xmin = max(0, min(width, xmin))
            xmax = max(0, min(width, xmax))
            if ymax > ymin and xmax > xmin:
                return image[ymin:ymax, xmin:xmax]

        # Already a signature crop (small image)
        if height < 250 and width < 500:
            return image

        # Default heuristic: bottom-right, above MICR
        ymin = int(height * 0.58)
        ymax = int(height * 0.85)
        xmin = int(width * 0.58)
        xmax = int(width * 0.95)
        return image[ymin:ymax, xmin:xmax]

    # ------------------------------------------------------------------ #
    # Preprocessing                                                         #
    # ------------------------------------------------------------------ #

    def remove_horizontal_guidelines(self, gray: np.ndarray) -> np.ndarray:
        """
        Suppress printed horizontal lines (e.g. "Please sign above this line")
        using morphological horizontal kernel erosion + inpainting.
        Operates on a grayscale image, returns cleaned grayscale.
        """
        # Build a wide horizontal structuring element
        h_kernel = cv2.getStructuringElement(
            cv2.MORPH_RECT, (max(30, gray.shape[1] // 5), 1)
        )
        # Detect horizontal lines by erosion then dilation
        detected_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, h_kernel, iterations=1)

        # Inpaint over detected line pixels
        line_mask = (detected_lines < 200).astype(np.uint8) * 255
        line_mask = cv2.dilate(line_mask, np.ones((2, 2), np.uint8), iterations=1)
        cleaned = cv2.inpaint(gray, line_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
        return cleaned

    def tight_ink_crop(self, binary: np.ndarray) -> np.ndarray:
        """
        Crop tightest bounding box around the actual ink strokes so that
        whitespace padding differences don't affect metric scores.
        """
        coords = cv2.findNonZero(binary)
        if coords is None:
            return binary
        x, y, w, h = cv2.boundingRect(coords)
        # Add small padding
        pad = 4
        y1 = max(0, y - pad)
        y2 = min(binary.shape[0], y + h + pad)
        x1 = max(0, x - pad)
        x2 = min(binary.shape[1], x + w + pad)
        return binary[y1:y2, x1:x2]

    def preprocess_signature(
        self,
        sig_img: np.ndarray,
        target_size: Tuple[int, int] = (256, 128),
        remove_guidelines: bool = True,
    ) -> np.ndarray:
        """
        Full preprocessing pipeline:
          1. Grayscale conversion
          2. Horizontal guideline removal
          3. Gaussian denoising
          4. Otsu binarization (ink on white)
          5. Morphological closing (connect broken strokes)
          6. Tight ink crop
          7. Resize to fixed target size
        """
        gray = cv2.cvtColor(sig_img, cv2.COLOR_BGR2GRAY) if len(sig_img.shape) == 3 else sig_img.copy()

        if remove_guidelines:
            gray = self.remove_horizontal_guidelines(gray)

        blurred = cv2.GaussianBlur(gray, (3, 3), 0)
        _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

        cropped = self.tight_ink_crop(cleaned)
        if cropped.size == 0:
            cropped = cleaned

        resized = cv2.resize(cropped, target_size, interpolation=cv2.INTER_AREA)
        return resized

    # ------------------------------------------------------------------ #
    # Scoring Metrics                                                       #
    # ------------------------------------------------------------------ #

    def compute_ssim_score(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """Structural Similarity Index between two preprocessed signature crops."""
        try:
            score, _ = ssim(img1, img2, full=True)
            return max(0.0, min(1.0, float(score)))
        except Exception:
            return 0.0

    def compute_orb_similarity(self, img1: np.ndarray, img2: np.ndarray) -> Tuple[float, int]:
        """ORB keypoint matching similarity using Hamming BFMatcher."""
        try:
            kp1, des1 = self.orb.detectAndCompute(img1, None)
            kp2, des2 = self.orb.detectAndCompute(img2, None)
            if des1 is None or des2 is None or len(des1) < 5 or len(des2) < 5:
                return 0.5, 0
            matches = self.matcher.match(des1, des2)
            if not matches:
                return 0.0, 0
            matches = sorted(matches, key=lambda x: x.distance)
            good = [m for m in matches if m.distance < 50.0]
            num_good = len(good)
            ratio = num_good / min(len(kp1), len(kp2)) if min(len(kp1), len(kp2)) > 0 else 0.0
            return max(0.0, min(1.0, float(ratio * 2.0))), num_good
        except Exception:
            return 0.0, 0

    def compute_hu_moments_similarity(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """Hu Moments shape similarity via matchShapes I2 metric."""
        try:
            c1, _ = cv2.findContours(img1, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            c2, _ = cv2.findContours(img2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not c1 or not c2:
                return 0.5
            dist = cv2.matchShapes(
                max(c1, key=cv2.contourArea),
                max(c2, key=cv2.contourArea),
                cv2.CONTOURS_MATCH_I2, 0.0
            )
            return max(0.0, min(1.0, 1.0 / (1.0 + dist)))
        except Exception:
            return 0.5

    def compute_hog_similarity(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """
        HOG (Histogram of Oriented Gradients) cosine similarity.
        Captures cursive stroke direction distributions — robust to slight
        scaling but sensitive to structural stroke differences.
        """
        try:
            feat1 = hog(
                img1, orientations=9, pixels_per_cell=(16, 16),
                cells_per_block=(2, 2), block_norm='L2-Hys'
            )
            feat2 = hog(
                img2, orientations=9, pixels_per_cell=(16, 16),
                cells_per_block=(2, 2), block_norm='L2-Hys'
            )
            if feat1.size == 0 or feat2.size == 0:
                return 0.0
            dist = cosine_distance(feat1, feat2)
            # cosine_distance is in [0, 2]; 0 = identical
            return max(0.0, min(1.0, 1.0 - (dist / 2.0)))
        except Exception:
            return 0.0

    def compute_skeleton_similarity(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """
        Skeletonization + topological feature comparison.
        Compares normalized branch-point count, endpoint count, and
        connected component count — captures stroke connectivity & complexity.
        """
        try:
            def _topo_features(binary_img: np.ndarray) -> np.ndarray:
                # Normalize to boolean for skeletonize
                skel = skeletonize(binary_img > 0).astype(np.uint8)

                # Hit-or-Miss structuring elements to detect branch points & endpoints
                # Branch point kernel: cross-shaped neighbor count > 2
                kernel_3x3 = np.ones((3, 3), np.uint8)
                neighbors = cv2.filter2D(skel.astype(np.float32), -1, kernel_3x3.astype(np.float32))
                branch_points = int(np.sum((skel > 0) & (neighbors >= 4)))
                endpoint_points = int(np.sum((skel > 0) & (neighbors == 2)))

                # Connected components
                _, n_comp = scipy_label(skel)
                # Stroke pixel density
                density = float(np.sum(skel)) / max(skel.size, 1)

                return np.array([branch_points, endpoint_points, n_comp, density], dtype=np.float64)

            f1 = _topo_features(img1)
            f2 = _topo_features(img2)

            # Normalize relative difference per feature
            diffs = np.abs(f1 - f2) / (np.maximum(f1, f2) + 1e-6)
            score = 1.0 - float(np.mean(np.minimum(diffs, 1.0)))
            return max(0.0, min(1.0, score))
        except Exception:
            return 0.5

    def compute_stroke_width_variance(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """
        Stroke width transform approximation via distance transform.
        Genuine signatures maintain characteristic pen-width variance;
        traced/forged signatures often show atypically uniform widths.
        Compares the variance profiles of both images and returns similarity.
        """
        try:
            def _width_variance(binary_img: np.ndarray) -> float:
                dist = cv2.distanceTransform(binary_img, cv2.DIST_L2, 5)
                stroke_pixels = dist[binary_img > 0]
                if stroke_pixels.size < 10:
                    return 0.0
                return float(np.var(stroke_pixels))

            var1 = _width_variance(img1)
            var2 = _width_variance(img2)

            # Similarity: 1 - normalized absolute difference
            max_v = max(var1, var2, 1e-6)
            return max(0.0, min(1.0, 1.0 - abs(var1 - var2) / max_v))
        except Exception:
            return 0.5

    # ------------------------------------------------------------------ #
    # Visualization Helpers                                                 #
    # ------------------------------------------------------------------ #

    def _to_base64(self, img: np.ndarray, encode_as: str = "png") -> str:
        """Encode a numpy image to a base64 data URI string."""
        try:
            success, buf = cv2.imencode(f".{encode_as}", img)
            if not success:
                return ""
            b64 = base64.b64encode(buf.tobytes()).decode("utf-8")
            return f"data:image/{encode_as};base64,{b64}"
        except Exception:
            return ""

    def _make_diff_heatmap(self, proc1: np.ndarray, proc2: np.ndarray) -> str:
        """
        Create a colorized absolute-difference heatmap between two preprocessed
        (binary, same-size) signature images and return as base64 data URI.
        """
        try:
            diff = cv2.absdiff(proc1, proc2).astype(np.float32)
            diff_norm = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
            heatmap = cv2.applyColorMap(diff_norm, cv2.COLORMAP_JET)
            # Blend with a white background for readability
            white_bg = np.full_like(heatmap, 255)
            alpha = (diff_norm / 255.0)[:, :, np.newaxis]
            blended = (heatmap * alpha + white_bg * (1 - alpha)).astype(np.uint8)
            return self._to_base64(blended)
        except Exception:
            return ""

    def _sig_to_display_b64(self, binary_proc: np.ndarray) -> str:
        """Convert a binary processed signature image to displayable base64 PNG."""
        try:
            # Invert for display (black ink on white)
            display = cv2.bitwise_not(binary_proc)
            display_bgr = cv2.cvtColor(display, cv2.COLOR_GRAY2BGR)
            return self._to_base64(display_bgr)
        except Exception:
            return ""

    # ------------------------------------------------------------------ #
    # Main Verification Entry Point                                         #
    # ------------------------------------------------------------------ #

    def verify_signatures(
        self,
        current_image_path_or_array,
        reference_image_path_or_array,
        current_bbox: Optional[List[int]] = None,
        template_key: Optional[str] = None,
        ocr_fields: Optional[Dict] = None,
    ) -> Dict:
        """
        Verify a cheque's signature against the customer's reference specimen.

        Parameters
        ----------
        current_image_path_or_array : str | np.ndarray
            Full cheque image (path or array). The signature ROI is extracted internally.
        reference_image_path_or_array : str | np.ndarray | None
            Reference specimen image (path or array). If None, performs presence check only.
        current_bbox : list[int], optional
            [ymin, ymax, xmin, xmax] override for signature ROI extraction.
        template_key : str, optional
            Bank template key (e.g. "sbi", "axis") for accurate ROI extraction.
        ocr_fields : dict, optional
            Extracted OCR fields, used as fallback for template resolution.

        Returns
        -------
        dict with keys:
            similarity_score, decision, message, confidence,
            ssim_score, orb_feature_score, hu_moments_score,
            hog_score, skeleton_score, stroke_width_score,
            matched_keypoints,
            extracted_sig_crop_b64, reference_sig_crop_b64, diff_heatmap_b64
        """
        # --- Load images ---
        curr_img = cv2.imread(current_image_path_or_array) if isinstance(current_image_path_or_array, str) else current_image_path_or_array
        ref_img  = cv2.imread(reference_image_path_or_array) if isinstance(reference_image_path_or_array, str) else reference_image_path_or_array

        if curr_img is None:
            return {
                "similarity_score": 0.0, "confidence": 0.0, "decision": "error",
                "message": "Failed to load current cheque image for signature verification"
            }

        # --- No reference: presence-only check ---
        if ref_img is None:
            curr_roi = self.extract_signature_roi_from_template(curr_img, template_key, ocr_fields)
            curr_proc = self.preprocess_signature(curr_roi)
            pixel_density = float(np.sum(curr_proc > 0)) / max(curr_proc.size, 1)
            has_sig = pixel_density > 0.02

            return {
                "has_signature":            bool(has_sig),
                "pixel_density":            round(pixel_density, 4),
                "similarity_score":         0.85 if has_sig else 0.1,
                "confidence":               0.70,
                "decision":                 "match" if has_sig else "missing_signature",
                "message":                  "Signature detected (no reference specimen on file)" if has_sig else "Signature missing or blank",
                "extracted_sig_crop_b64":   self._sig_to_display_b64(curr_proc),
                "reference_sig_crop_b64":   "",
                "diff_heatmap_b64":         "",
                "ssim_score": 0.0, "orb_feature_score": 0.0, "hu_moments_score": 0.0,
                "hog_score": 0.0, "skeleton_score": 0.0, "stroke_width_score": 0.0,
                "matched_keypoints": 0,
            }

        # --- Both images available ---
        curr_roi  = self.extract_signature_roi_from_template(curr_img, template_key, ocr_fields)
        curr_proc = self.preprocess_signature(curr_roi)
        ref_proc  = self.preprocess_signature(ref_img)

        # --- Compute all metrics ---
        ssim_score              = self.compute_ssim_score(curr_proc, ref_proc)
        orb_score, match_count  = self.compute_orb_similarity(curr_proc, ref_proc)
        hu_score                = self.compute_hu_moments_similarity(curr_proc, ref_proc)
        hog_score               = self.compute_hog_similarity(curr_proc, ref_proc)
        skeleton_score          = self.compute_skeleton_similarity(curr_proc, ref_proc)
        stroke_score            = self.compute_stroke_width_variance(curr_proc, ref_proc)

        # --- Optional Siamese CNN boost (Phase 3) ---
        siamese_score = None
        try:
            if self._siamese_service is None:
                from .siamese_service import SiameseService
                self._siamese_service = SiameseService()
            siamese_score = self._siamese_service.get_embedding_similarity(curr_proc, ref_proc)
        except Exception:
            pass  # Not available yet — graceful skip

        # --- Weighted aggregate ---
        w = self.METRIC_WEIGHTS
        aggregate = (
            w["ssim"]          * ssim_score    +
            w["orb"]           * orb_score     +
            w["hu_moments"]    * hu_score      +
            w["hog_cosine"]    * hog_score     +
            w["skeleton_topo"] * skeleton_score +
            w["stroke_width"]  * stroke_score
        )

        # If Siamese available, blend at 40% weight
        if siamese_score is not None:
            aggregate = 0.60 * aggregate + 0.40 * float(siamese_score)

        aggregate = round(float(aggregate), 4)

        # --- Decision thresholds ---
        if aggregate >= 0.68:
            decision = "match"
            message  = "Signature verified - matches reference specimen with high confidence"
        elif aggregate >= 0.42:
            decision = "suspicious"
            message  = "Signature discrepancy - partial match with reference specimen (manual review required)"
        else:
            decision = "mismatch"
            message  = "FORGERY WARNING - Signature does not match account holder specimen"

        # --- Build visualization artifacts ---
        extracted_b64  = self._sig_to_display_b64(curr_proc)
        reference_b64  = self._sig_to_display_b64(ref_proc)
        heatmap_b64    = self._make_diff_heatmap(curr_proc, ref_proc)

        return {
            "similarity_score":         aggregate,
            "ssim_score":               round(ssim_score,     4),
            "orb_feature_score":        round(orb_score,      4),
            "hu_moments_score":         round(hu_score,       4),
            "hog_score":                round(hog_score,      4),
            "skeleton_score":           round(skeleton_score, 4),
            "stroke_width_score":       round(stroke_score,   4),
            "siamese_score":            round(float(siamese_score), 4) if siamese_score is not None else None,
            "matched_keypoints":        match_count,
            "confidence":               0.92 if siamese_score is not None else 0.85,
            "decision":                 decision,
            "message":                  message,
            "extracted_sig_crop_b64":   extracted_b64,
            "reference_sig_crop_b64":   reference_b64,
            "diff_heatmap_b64":         heatmap_b64,
        }
