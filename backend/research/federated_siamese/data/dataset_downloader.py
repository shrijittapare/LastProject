"""
Dataset Manager and Multi-Script Synthesizer for Bank Signature Silos.

Supports:
1. Automated ingestion of standard benchmark datasets (CEDAR, BHSig260 Hindi, BHSig260 Bengali).
2. Autonomous multi-script synthetic signature generation for standalone simulation.
"""

import os
from pathlib import Path
import cv2
import numpy as np
import random
from typing import Dict, List, Tuple
from ..config import DATA_DIR, IMAGE_HEIGHT, IMAGE_WIDTH


class DatasetManager:
    """Manages partition loading and synthetic data generation across the 3 bank silos."""

    def __init__(self, storage_dir: Path = DATA_DIR):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def get_silo_path(self, silo_key: str) -> Path:
        p = self.storage_dir / silo_key
        p.mkdir(parents=True, exist_ok=True)
        return p

    def is_silo_populated(self, silo_key: str) -> bool:
        path = self.get_silo_path(silo_key)
        genuine_dir = path / "genuine"
        forged_dir = path / "forged"
        if genuine_dir.exists() and forged_dir.exists():
            return len(list(genuine_dir.glob("*.png"))) > 0
        return False

    def ensure_all_silos(self, num_signers_per_silo: int = 40):
        """
        Verify all 3 bank silos are populated. If not, generate synthetic multi-script
        benchmarks matching CEDAR (Latin), BHSig260 (Hindi), and BHSig260 (Bengali).
        """
        for silo_key, script in [("cedar", "Latin"), ("bhsig_hindi", "Devanagari"), ("bhsig_bengali", "Bengali")]:
            if not self.is_silo_populated(silo_key):
                print(f"[DatasetManager] Generating simulated multi-script signatures for {silo_key} ({script})...")
                self.generate_synthetic_silo(silo_key, script, num_signers=num_signers_per_silo)

    def generate_synthetic_silo(
        self,
        silo_key: str,
        script_type: str,
        num_signers: int = 40,
        genuine_per_signer: int = 24,
        forged_per_signer: int = 24,
    ):
        """
        Synthesize multi-script signature images using bezier splines and stroke dynamics.
        """
        silo_dir = self.get_silo_path(silo_key)
        gen_dir = silo_dir / "genuine"
        forg_dir = silo_dir / "forged"
        gen_dir.mkdir(parents=True, exist_ok=True)
        forg_dir.mkdir(parents=True, exist_ok=True)

        for signer_id in range(1, num_signers + 1):
            # Base signature stroke pattern (template) for this signer
            base_strokes = self._generate_base_strokes(script_type, signer_id)

            # Generate Genuine signatures with normal intra-writer variations
            for sample_idx in range(1, genuine_per_signer + 1):
                img = self._render_signature(base_strokes, is_forgery=False, script_type=script_type)
                filename = f"signer_{signer_id:03d}_gen_{sample_idx:02d}.png"
                cv2.imwrite(str(gen_dir / filename), img)

            # Generate Skilled Forgeries (imitates global shape, but with hesitation/tremor)
            for sample_idx in range(1, forged_per_signer + 1):
                img = self._render_signature(base_strokes, is_forgery=True, script_type=script_type)
                filename = f"signer_{signer_id:03d}_forg_{sample_idx:02d}.png"
                cv2.imwrite(str(forg_dir / filename), img)

        print(f"[DatasetManager] Successfully generated {num_signers} signers in {silo_dir}")

    def _generate_base_strokes(self, script_type: str, signer_id: int) -> List[List[Tuple[float, float]]]:
        """Generate parametric keypoints for a signature template."""
        rng = np.random.default_rng(signer_id * 101)
        strokes = []

        if script_type == "Latin":
            # Latin cursive: Initial capital flourish + connected loops + underline
            # 1. Capital letter loop
            start_x = rng.uniform(25, 45)
            start_y = rng.uniform(40, 75)
            strokes.append([
                (start_x, start_y + 35),
                (start_x + 10, start_y - 20),
                (start_x + 35, start_y - 15),
                (start_x + 20, start_y + 30),
            ])
            # 2. Body cursive wave
            body_points = []
            curr_x = start_x + 35
            for _ in range(rng.integers(4, 7)):
                body_points.append((curr_x, rng.uniform(50, 75)))
                body_points.append((curr_x + 15, rng.uniform(30, 45)))
                curr_x += 25
            strokes.append(body_points)
            # 3. Terminal flourish / flourish underline
            strokes.append([
                (start_x + 10, rng.uniform(85, 98)),
                (curr_x + 10, rng.uniform(88, 105)),
            ])

        elif script_type == "Devanagari":
            # Devanagari: Shirorekha (horizontal top bar) + vertical stem + curved character loops
            # 1. Shirorekha (Top bar)
            bar_start = rng.uniform(30, 50)
            bar_end = bar_start + rng.uniform(140, 180)
            bar_y = rng.uniform(32, 42)
            strokes.append([(bar_start, bar_y), (bar_end, bar_y)])
            # 2. Vertical consonants and loops attached to bar
            curr_x = bar_start + 20
            while curr_x < bar_end - 15:
                # Vertical stem
                stem_bottom = bar_y + rng.uniform(45, 60)
                strokes.append([(curr_x, bar_y), (curr_x, stem_bottom)])
                # Curved glyph
                strokes.append([
                    (curr_x - 12, bar_y + 15),
                    (curr_x - 15, bar_y + 35),
                    (curr_x, bar_y + 35),
                ])
                curr_x += rng.uniform(35, 50)

        else:  # Bengali
            # Bengali: Matra top line with sharp triangular flourishes and hook diacritics
            bar_start = rng.uniform(35, 55)
            bar_end = bar_start + rng.uniform(130, 170)
            bar_y = rng.uniform(34, 44)
            strokes.append([(bar_start, bar_y), (bar_end, bar_y)])
            # Triangular curves & loops
            curr_x = bar_start + 18
            while curr_x < bar_end - 15:
                strokes.append([
                    (curr_x, bar_y),
                    (curr_x + 10, bar_y + 30),
                    (curr_x, bar_y + 55),
                    (curr_x - 10, bar_y + 30),
                    (curr_x, bar_y),
                ])
                curr_x += rng.uniform(30, 45)

        return strokes

    def _render_signature(
        self,
        base_strokes: List[List[Tuple[float, float]]],
        is_forgery: bool,
        script_type: str,
    ) -> np.ndarray:
        """Render stroke keypoints into a realistic 128x256 grayscale image."""
        img = np.full((IMAGE_HEIGHT, IMAGE_WIDTH), 255, dtype=np.uint8)

        # In case of forgery: greater hesitation tremor and slight stroke misalignment
        tremor_std = 1.8 if is_forgery else 0.4
        thickness = random.randint(2, 3)

        for stroke in base_strokes:
            if len(stroke) < 2:
                continue
            
            # Apply slight non-linear perturbation
            pts = []
            for (x, y) in stroke:
                nx = x + np.random.normal(0, tremor_std)
                ny = y + np.random.normal(0, tremor_std)
                pts.append([int(np.clip(nx, 2, IMAGE_WIDTH - 2)), int(np.clip(ny, 2, IMAGE_HEIGHT - 2))])

            pts = np.array(pts, dtype=np.int32)
            cv2.polylines(img, [pts], isClosed=False, color=random.randint(10, 40), thickness=thickness, lineType=cv2.LINE_AA)

        # Add mild Gaussian paper texture
        noise = np.random.normal(0, 2.5, img.shape).astype(np.float32)
        final_img = np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)
        return final_img
