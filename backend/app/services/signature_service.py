import cv2
import numpy as np
from typing import Dict, Optional, Tuple, List
import base64
from pathlib import Path
from skimage.metrics import structural_similarity as ssim

class SignatureService:
    """
    Signature verification and feature extraction engine.
    Extracts signature regions and computes multi-modal similarity scores
    (SSIM, ORB descriptor matching, Hu moments shape correlation, stroke density).
    """

    def __init__(self):
        # Initialize ORB feature detector
        self.orb = cv2.ORB_create(nfeatures=500)
        # BFMatcher with Hamming distance for binary descriptors
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

    def extract_signature_roi(
        self,
        image: np.ndarray,
        bounding_box: Optional[List[int]] = None
    ) -> np.ndarray:
        """
        Extract the signature ROI. If bounding_box is provided [ymin, ymax, xmin, xmax],
        use it; otherwise estimate standard signature area (bottom-right quadrant, above MICR band).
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

        # If image is already a signature crop (small dimensions < 250px height or < 500px width), return directly
        if height < 250 and width < 500:
            return image

        # Default heuristic for full cheque image: Bottom-right quadrant (y: 58%-85%, x: 58%-95%)
        # Leaves the bottom 15% for MICR band
        ymin = int(height * 0.58)
        ymax = int(height * 0.85)
        xmin = int(width * 0.58)
        xmax = int(width * 0.95)

        return image[ymin:ymax, xmin:xmax]

    def preprocess_signature(self, sig_img: np.ndarray, target_size=(256, 128)) -> np.ndarray:
        """
        Convert to grayscale, remove background noise with Otsu thresholding,
        and resize to standardized dimensions.
        """
        if len(sig_img.shape) == 3:
            gray = cv2.cvtColor(sig_img, cv2.COLOR_BGR2GRAY)
        else:
            gray = sig_img.copy()

        # Gaussian blur to remove grain
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)

        # Otsu thresholding for clean black-on-white strokes
        _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Morphological close to connect broken strokes
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

        # Resize to fixed standard target size
        resized = cv2.resize(cleaned, target_size, interpolation=cv2.INTER_AREA)
        return resized

    def compute_ssim_score(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """Compute Structural Similarity Index (SSIM) between two signature crops"""
        try:
            score, _ = ssim(img1, img2, full=True)
            return max(0.0, min(1.0, float(score)))
        except Exception:
            return 0.0

    def compute_orb_similarity(self, img1: np.ndarray, img2: np.ndarray) -> Tuple[float, int]:
        """Compute ORB keypoint matching similarity between two signatures"""
        try:
            kp1, des1 = self.orb.detectAndCompute(img1, None)
            kp2, des2 = self.orb.detectAndCompute(img2, None)

            if des1 is None or des2 is None or len(des1) < 5 or len(des2) < 5:
                return 0.5, 0

            matches = self.matcher.match(des1, des2)
            if not matches:
                return 0.0, 0

            # Sort matches by distance
            matches = sorted(matches, key=lambda x: x.distance)
            good_matches = [m for m in matches if m.distance < 50.0]

            # Similarity ratio based on matches
            num_good = len(good_matches)
            total_kps = min(len(kp1), len(kp2))
            ratio = num_good / total_kps if total_kps > 0 else 0.0
            return max(0.0, min(1.0, float(ratio * 2.0))), num_good
        except Exception:
            return 0.0, 0

    def compute_hu_moments_similarity(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """Compute Hu Moments shape similarity (log scale matchShapes)"""
        try:
            contours1, _ = cv2.findContours(img1, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            contours2, _ = cv2.findContours(img2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if not contours1 or not contours2:
                return 0.5

            # Find largest contour in each
            c1 = max(contours1, key=cv2.contourArea)
            c2 = max(contours2, key=cv2.contourArea)

            # Match shapes using I2 metric (closer to 0 is more similar)
            dist = cv2.matchShapes(c1, c2, cv2.CONTOURS_MATCH_I2, 0.0)
            # Transform distance to 0..1 similarity score
            sim = 1.0 / (1.0 + dist)
            return max(0.0, min(1.0, float(sim)))
        except Exception:
            return 0.5

    def verify_signatures(
        self,
        current_image_path_or_array,
        reference_image_path_or_array,
        current_bbox: Optional[List[int]] = None
    ) -> Dict:
        """
        Verify signature from cheque image against a reference specimen signature.
        """
        # Load current cheque image
        if isinstance(current_image_path_or_array, str):
            curr_img = cv2.imread(current_image_path_or_array)
        else:
            curr_img = current_image_path_or_array

        # Load reference specimen image
        if isinstance(reference_image_path_or_array, str):
            ref_img = cv2.imread(reference_image_path_or_array)
        else:
            ref_img = reference_image_path_or_array

        if curr_img is None:
            return {
                "similarity_score": 0.0,
                "confidence": 0.0,
                "decision": "error",
                "message": "Failed to load current cheque image for signature verification"
            }

        # If no reference specimen is provided, perform presence & quality check
        if ref_img is None:
            curr_roi = self.extract_signature_roi(curr_img, current_bbox)
            curr_proc = self.preprocess_signature(curr_roi)
            pixel_density = np.sum(curr_proc > 0) / (curr_proc.shape[0] * curr_proc.shape[1])
            has_signature = pixel_density > 0.02

            return {
                "has_signature": bool(has_signature),
                "pixel_density": float(round(pixel_density, 4)),
                "similarity_score": 0.85 if has_signature else 0.1,
                "confidence": 0.70,
                "decision": "match" if has_signature else "missing_signature",
                "message": "Signature detected on cheque (no reference specimen on file to compare against)" if has_signature else "Signature appears to be missing or blank"
            }

        # Both images available: Extract ROIs & Preprocess
        curr_roi = self.extract_signature_roi(curr_img, current_bbox)
        curr_proc = self.preprocess_signature(curr_roi)
        ref_proc = self.preprocess_signature(ref_img)

        # Compute metric scores
        ssim_score = self.compute_ssim_score(curr_proc, ref_proc)
        orb_score, match_count = self.compute_orb_similarity(curr_proc, ref_proc)
        hu_score = self.compute_hu_moments_similarity(curr_proc, ref_proc)

        # Weighted aggregate score
        # SSIM: 40%, ORB features: 40%, Hu moments: 20%
        aggregate_score = (0.40 * ssim_score) + (0.40 * orb_score) + (0.20 * hu_score)
        aggregate_score = round(float(aggregate_score), 4)

        if aggregate_score >= 0.70:
            decision = "match"
            message = "Signature verified: matches reference specimen with high confidence"
        elif aggregate_score >= 0.45:
            decision = "suspicious"
            message = "Signature discrepancy: partial match with reference specimen (requires manual review)"
        else:
            decision = "mismatch"
            message = "FORGERY WARNING: Signature does not match account holder specimen signature"

        return {
            "similarity_score": aggregate_score,
            "ssim_score": round(ssim_score, 4),
            "orb_feature_score": round(orb_score, 4),
            "hu_moments_score": round(hu_score, 4),
            "matched_keypoints": match_count,
            "confidence": 0.90,
            "decision": decision,
            "message": message
        }
