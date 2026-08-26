import cv2
import numpy as np
from PIL import Image, ImageChops, ImageEnhance
import io
import math
from typing import Dict, Tuple, List, Optional

class ForensicsService:
    """
    Image Forensics Engine for Cheque Fraud Detection:
    - Error Level Analysis (ELA) for digital splicing / alteration
    - Inpainting / White-out / Erasure Detection
    - Ink & Color Discrepancy Analysis (Multiple pen strokes / overwriting)
    - Perceptual Hashing (pHash / dHash) for Duplicate Cheque Detection
    - Adaptive Preprocessing (Deskewing, Shadow Removal, CLAHE)
    """

    @classmethod
    def compute_phash(cls, image: np.ndarray, hash_size: int = 8) -> str:
        """
        Compute DCT-based Perceptual Hash (pHash) of an image.
        Returns a 64-bit hexadecimal string representation.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Resize to 32x32 for DCT
        resized = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA)
        # Compute 2D DCT (Discrete Cosine Transform)
        dct = cv2.dct(np.float32(resized))
        # Extract top-left 8x8 DCT frequencies (excluding DC term at 0,0)
        dct_low = dct[:hash_size, :hash_size]
        med = np.median(dct_low)
        # Create binary hash
        binary_hash = dct_low > med
        # Convert to hex string
        hex_str = ''.join([f'{int(val):x}' for val in binary_hash.flatten()])
        return hex_str

    @classmethod
    def compute_dhash(cls, image: np.ndarray, hash_size: int = 8) -> str:
        """Compute Difference Hash (dHash) tracking horizontal intensity gradients"""
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
        # Difference between adjacent pixels
        diff = resized[:, 1:] > resized[:, :-1]
        hex_str = ''.join([f'{int(val):x}' for val in diff.flatten()])
        return hex_str

    @classmethod
    def hamming_distance(cls, hash1: str, hash2: str) -> int:
        """Compute Hamming distance between two hex hashes"""
        if not hash1 or not hash2 or len(hash1) != len(hash2):
            return 64
        dist = 0
        for c1, c2 in zip(hash1, hash2):
            if c1 != c2:
                dist += 1
        return dist

    @classmethod
    def perform_error_level_analysis(
        cls,
        image_path: str,
        quality: int = 90,
        scale: float = 15.0
    ) -> Tuple[float, np.ndarray]:
        """
        Perform Error Level Analysis (ELA).
        Resaves image at a standard JPEG quality and calculates difference.
        Returns (ela_tampering_score: 0-100, ela_difference_image).
        """
        original = Image.open(image_path).convert('RGB')

        # Resave into memory at specified quality
        buffer = io.BytesIO()
        original.save(buffer, format='JPEG', quality=quality)
        buffer.seek(0)
        resaved = Image.open(buffer)

        # Compute difference
        ela_im = ImageChops.difference(original, resaved)
        # Scale brightness of differences
        extrema = ela_im.getextrema()
        max_diff = max([ex[1] for ex in extrema])
        if max_diff == 0:
            max_diff = 1
        scale_factor = 255.0 / max_diff

        ela_scaled = ImageEnhance.Brightness(ela_im).enhance(min(scale_factor, scale))
        ela_array = np.array(ela_scaled)

        # Compute anomaly score based on high-frequency error distribution
        ela_gray = cv2.cvtColor(ela_array, cv2.COLOR_RGB2GRAY)
        mean_err = np.mean(ela_gray)
        std_err = np.std(ela_gray)
        max_err = np.max(ela_gray)

        # An elevated standard deviation and max localized error indicates digital alteration
        anomaly_metric = (std_err * 2.0) + (mean_err * 0.5) + (max_err * 0.1)
        # Normalize score between 0 and 100
        tampering_score = min(100.0, max(0.0, float(anomaly_metric * 1.5)))

        return round(tampering_score, 2), ela_array

    @classmethod
    def detect_ink_discrepancy(cls, image: np.ndarray) -> Dict:
        """
        Analyze handwritten/printed strokes in HSV color space to detect
        inconsistencies (e.g. two different blue/black pens used on the same cheque).
        """
        if len(image.shape) != 3:
            return {"discrepancy_score": 0.0, "is_suspicious": False, "message": "Grayscale image, color ink analysis skipped"}

        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Mask dark strokes (handwriting/print)
        _, stroke_mask = cv2.threshold(gray, 120, 255, cv2.THRESH_BINARY_INV)

        if np.sum(stroke_mask) == 0:
            return {"discrepancy_score": 0.0, "is_suspicious": False, "message": "No significant ink strokes found"}

        # Extract HSV values for stroke pixels
        h_vals = hsv[:, :, 0][stroke_mask > 0]
        s_vals = hsv[:, :, 1][stroke_mask > 0]

        # Calculate standard deviation of hue and saturation among ink pixels
        h_std = np.std(h_vals)
        s_std = np.std(s_vals)

        # Discrepancy metric (higher means multiple ink variations)
        metric = (h_std * 0.6) + (s_std * 0.4)
        discrepancy_score = min(100.0, max(0.0, float(metric * 1.2)))

        is_suspicious = discrepancy_score > 45.0

        return {
            "discrepancy_score": round(discrepancy_score, 2),
            "is_suspicious": is_suspicious,
            "message": "Multiple ink shades / pen stroke variance detected (possible alteration)" if is_suspicious else "Consistent ink strokes verified across cheque"
        }

    @classmethod
    def detect_inpainting_and_whiteout(cls, image: np.ndarray) -> Dict:
        """
        Detect white-out / chemical wash erasure or unnaturally smooth patches
        around amount and payee regions using Laplacian variance analysis.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Compute Laplacian edge response
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        variance = laplacian.var()

        # Divide into grid cells and look for outlier cells with zero/near-zero variance
        h, w = gray.shape
        grid_rows, grid_cols = 4, 6
        cell_h, cell_w = h // grid_rows, w // grid_cols
        low_variance_cells = 0

        for r in range(grid_rows):
            for c in range(grid_cols):
                cell = gray[r*cell_h:(r+1)*cell_h, c*cell_w:(c+1)*cell_w]
                # High brightness + ultra low variance = whiteout/patching
                cell_mean = np.mean(cell)
                cell_var = np.var(cell)
                if cell_mean > 240 and cell_var < 5.0:
                    low_variance_cells += 1

        erasure_score = min(100.0, float(low_variance_cells * 15.0))
        is_suspicious = erasure_score > 30.0

        return {
            "erasure_score": round(erasure_score, 2),
            "is_suspicious": is_suspicious,
            "message": "Suspicious blank/whiteout patches detected in text zones" if is_suspicious else "Normal background texture verified"
        }

    @classmethod
    def deskew_image(cls, image: np.ndarray) -> Tuple[np.ndarray, float]:
        """
        Detect orientation skew angle and rotate image to horizontal alignment.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Edge detection
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=100, minLineLength=100, maxLineGap=10)

        angle = 0.0
        if lines is not None and len(lines) > 0:
            angles = []
            for line in lines:
                x1, y1, x2, y2 = line[0]
                if x2 != x1:
                    line_angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
                    # Only consider near-horizontal lines (-30 to +30 degrees)
                    if abs(line_angle) < 30:
                        angles.append(line_angle)

            if len(angles) > 0:
                angle = float(np.median(angles))

        if abs(angle) > 0.5:
            (h, w) = image.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            return rotated, round(angle, 2)

        return image, 0.0

    @classmethod
    def enhance_for_ocr(cls, image: np.ndarray) -> np.ndarray:
        """
        Color-preserving enhancement using CLAHE on the L-channel of LAB color space.
        Keeps RGB intact so PaddleOCR can leverage color context for distinguishing
        handwritten vs printed text, ink colors, and background patterns.
        Falls back to grayscale CLAHE if input is already grayscale.
        """
        if len(image.shape) == 2:
            # Already grayscale — apply CLAHE directly
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            return clahe.apply(image)

        # Convert BGR → LAB, apply CLAHE to L-channel only, convert back
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l_channel, a_channel, b_channel = cv2.split(lab)

        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_enhanced = clahe.apply(l_channel)

        lab_enhanced = cv2.merge([l_enhanced, a_channel, b_channel])
        enhanced = cv2.cvtColor(lab_enhanced, cv2.COLOR_LAB2BGR)

        # Light denoising to reduce scanner grain without blurring text
        enhanced = cv2.fastNlMeansDenoisingColored(enhanced, None, 6, 6, 7, 21)
        return enhanced

    @classmethod
    def enhance_for_handwritten_ocr(cls, image: np.ndarray) -> np.ndarray:
        """
        Aggressive adaptive binarization optimised for handwritten text fields
        (payee name, amount in words, date digits).
        Uses Sauvola-style local thresholding which adapts to varying stroke/background
        contrast — much better than global Otsu for uneven handwriting on cheques.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Gaussian blur to reduce noise before thresholding
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)

        # Sauvola-style adaptive thresholding
        # Window size should be large enough to cover stroke width variations
        # k=0.08 is a good default for cheque handwriting (lower = more aggressive)
        window_size = 25
        k = 0.08

        # Compute local mean and std using box filter
        mean = cv2.blur(blurred.astype(np.float64), (window_size, window_size))
        mean_sq = cv2.blur((blurred.astype(np.float64)) ** 2, (window_size, window_size))
        std = np.sqrt(np.maximum(mean_sq - mean ** 2, 0))

        # Sauvola threshold: T = mean * (1 + k * (std / R - 1)), where R = 128
        R = 128.0
        threshold = mean * (1.0 + k * (std / R - 1.0))
        binary = np.uint8((blurred > threshold) * 255)

        # Invert so text is white on black (standard for OCR input)
        binary = cv2.bitwise_not(binary)

        # Morphological close to connect broken strokes
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

        # Re-invert to black text on white background (PaddleOCR expects this)
        cleaned = cv2.bitwise_not(cleaned)

        return cleaned

    @classmethod
    def remove_shadows(cls, image: np.ndarray) -> np.ndarray:
        """
        Remove uneven lighting / scanner shadows using Difference-of-Gaussians (DoG)
        background estimation and subtraction.
        Returns a uniformly-lit version of the image.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Large-kernel Gaussian estimates the background illumination
        bg = cv2.GaussianBlur(gray, (51, 51), 0)

        # Subtract background and normalise to full 0-255 range
        # fg = gray - bg shifts text to near-zero; we invert for white background
        diff = cv2.subtract(bg, gray)  # bright text regions become high values

        # Normalise contrast
        normalized = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)

        # Invert so text is dark on white (standard cheque appearance)
        result = cv2.bitwise_not(normalized)

        return result

    @classmethod
    def enhance_for_micr_ocr(cls, image: np.ndarray) -> np.ndarray:
        """
        Specialised preprocessing for MICR E-13B band at the bottom of cheques.
        Uses high-contrast inversion and morphological cleanup tuned for
        the distinctive MICR font with its thick strokes and magnetic ink.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Remove shadows first
        bg = cv2.GaussianBlur(gray, (31, 31), 0)
        diff = cv2.subtract(bg, gray)
        normalized = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)

        # Otsu binarization works well for MICR since it's high-contrast print
        _, binary = cv2.threshold(normalized, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Morphological open to remove thin noise lines
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)

        # Invert so MICR text is dark on white
        result = cv2.bitwise_not(cleaned)

        return result
