"""
Unit tests for Dataset Partitioning, Pair Balance, and Zero Signer Leakage.
"""

import unittest
from pathlib import Path
import numpy as np
import torch

from ..data.dataset_downloader import DatasetManager
from ..data.pair_generator import build_writer_disjoint_pairs, SignaturePairDataset
from ..config import DATA_DIR


class TestDatasetPartitioning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dm = DatasetManager()
        # Ensure a small silo for fast testing
        cls.dm.ensure_all_silos(num_signers_per_silo=15)
        cls.silo_dir = cls.dm.get_silo_path("cedar")

    def test_writer_disjoint_partitions(self):
        """Confirm that no signer in the training set appears in validation or test."""
        train_pairs = build_writer_disjoint_pairs(self.silo_dir, split="train")
        test_pairs = build_writer_disjoint_pairs(self.silo_dir, split="test")

        def extract_signers(pairs):
            signers = set()
            for p1, p2, _ in pairs:
                # File pattern: signer_XXX_...
                signers.add(p1.stem.split("_")[1])
                signers.add(p2.stem.split("_")[1])
            return signers

        train_signers = extract_signers(train_pairs)
        test_signers = extract_signers(test_pairs)

        overlap = train_signers.intersection(test_signers)
        self.assertEqual(len(overlap), 0, f"Found signer leakage across train and test: {overlap}")

    def test_pair_balance(self):
        """Verify positive (0.0) and negative (1.0) pairs are balanced."""
        train_pairs = build_writer_disjoint_pairs(self.silo_dir, split="train")
        labels = [lbl for _, _, lbl in train_pairs]

        pos_count = sum(1 for l in labels if l == 0.0)
        neg_count = sum(1 for l in labels if l == 1.0)

        # Allow small deviation if odd number
        self.assertAlmostEqual(pos_count, neg_count, delta=2)

    def test_dataset_tensor_shapes(self):
        """Verify SignaturePairDataset outputs normalized (1, 128, 256) float tensors."""
        train_pairs = build_writer_disjoint_pairs(self.silo_dir, split="train")
        ds = SignaturePairDataset(train_pairs[:5], augment=False)

        x1, x2, y = ds[0]
        self.assertEqual(x1.shape, (1, 128, 256))
        self.assertEqual(x2.shape, (1, 128, 256))
        self.assertIsInstance(y, torch.Tensor)
        self.assertTrue(0.0 <= x1.min() and x1.max() <= 1.0)


if __name__ == "__main__":
    unittest.main()
