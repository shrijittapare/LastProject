"""
Signature Augmentation Pipeline for Siamese Offline Training.

Simulates natural intra-personal variability:
- Minor affine rotation & slant
- Pen thickness variations (dilation/erosion)
- Elastic stroke distortion
- Additive Gaussian paper/sensor noise
"""

import cv2
import numpy as np
import random
from typing import Optional


class SignatureAugmenter:
    """
    Offline signature image augmentations.
    Operates on grayscale normalized (or uint8) signature images.
    """

    def __init__(
        self,
        rotation_range: float = 6.0,
        shear_range: float = 0.08,
        scale_range: tuple = (0.95, 1.05),
        p_morphology: float = 0.35,
        p_noise: float = 0.30,
    ):
        self.rotation_range = rotation_range
        self.shear_range = shear_range
        self.scale_range = scale_range
        self.p_morphology = p_morphology
        self.p_noise = p_noise

    def __call__(self, img: np.ndarray) -> np.ndarray:
        """
        Apply random augmentations to a signature image (H, W).
        """
        augmented = img.copy()

        # 1. Random Affine (Rotation + Scale + Shear)
        h, w = augmented.shape[:2]
        angle = random.uniform(-self.rotation_range, self.rotation_range)
        scale = random.uniform(self.scale_range[0], self.scale_range[1])
        
        center = (w / 2.0, h / 2.0)
        M_rot = cv2.getRotationMatrix2D(center, angle, scale)

        # Add shear
        shear_x = random.uniform(-self.shear_range, self.shear_range)
        M_rot[0, 1] += shear_x

        # Assume background is white (255) for cheque paper
        augmented = cv2.warpAffine(
            augmented,
            M_rot,
            (w, h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=255,
        )

        # 2. Morphological Pen Variations (Dilation for thicker pen, Erosion for thin pen)
        if random.random() < self.p_morphology:
            kernel_size = random.choice([2, 3])
            kernel = np.ones((kernel_size, kernel_size), np.uint8)
            # In signatures, dark ink is foreground (low value). Inverting for morphology:
            inv = 255 - augmented
            if random.choice(["dilate", "erode"]) == "dilate":
                inv = cv2.dilate(inv, kernel, iterations=1)
            else:
                inv = cv2.erode(inv, kernel, iterations=1)
            augmented = 255 - inv

        # 3. Additive Scanner / Paper Noise
        if random.random() < self.p_noise:
            noise = np.random.normal(0, 4.0, (h, w)).astype(np.float32)
            noisy = augmented.astype(np.float32) + noise
            augmented = np.clip(noisy, 0, 255).astype(np.uint8)

        return augmented
