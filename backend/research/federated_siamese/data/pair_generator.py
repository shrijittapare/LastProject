"""
Writer-Independent Signature Pair Generator.

Constructs balanced genuine-genuine (label=0) and genuine-forged (label=1) pairs
with strictly disjoint signer partitions (zero signer leakage across splits).
"""

import os
from pathlib import Path
import random
import cv2
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from typing import List, Tuple, Dict, Optional
from .augmentations import SignatureAugmenter
from ..config import IMAGE_HEIGHT, IMAGE_WIDTH, SEED


class SignaturePairDataset(Dataset):
    """
    PyTorch Dataset returning pairs of signatures and binary match labels.
    Label 0.0 -> Genuine / Match (Positive)
    Label 1.0 -> Forgery / Mismatch (Negative)
    """

    def __init__(
        self,
        pairs: List[Tuple[Path, Path, float]],
        augment: bool = False,
    ):
        self.pairs = pairs
        self.augment = augment
        self.augmenter = SignatureAugmenter() if augment else None

    def __len__(self) -> int:
        return len(self.pairs)

    def _load_image(self, path: Path) -> np.ndarray:
        img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if img is None:
            # Fallback if image failed to load
            img = np.full((IMAGE_HEIGHT, IMAGE_WIDTH), 255, dtype=np.uint8)
        else:
            if img.shape != (IMAGE_HEIGHT, IMAGE_WIDTH):
                img = cv2.resize(img, (IMAGE_WIDTH, IMAGE_HEIGHT), interpolation=cv2.INTER_AREA)

        if self.augment and self.augmenter:
            img = self.augmenter(img)

        # Normalize to [0.0, 1.0]
        norm = img.astype(np.float32) / 255.0
        # Expand channel dimension: (1, H, W)
        return np.expand_dims(norm, axis=0)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        path1, path2, label = self.pairs[idx]
        img1 = self._load_image(path1)
        img2 = self._load_image(path2)

        return (
            torch.from_numpy(img1).float(),
            torch.from_numpy(img2).float(),
            torch.tensor(label, dtype=torch.float32),
        )


def build_writer_disjoint_pairs(
    silo_dir: Path,
    split: str = "train",
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = SEED,
    max_positive_pairs_per_signer: int = 6,
) -> List[Tuple[Path, Path, float]]:
    """
    Partition signers into disjoint sets and construct balanced positive & negative pairs.
    """
    gen_dir = silo_dir / "genuine"
    forg_dir = silo_dir / "forged"

    if not gen_dir.exists() or not forg_dir.exists():
        return []

    # Map signer_id -> List of image paths
    gen_by_signer: Dict[str, List[Path]] = {}
    for p in gen_dir.glob("*.png"):
        # Expecting naming pattern: signer_XXX_...
        parts = p.stem.split("_")
        if len(parts) >= 2:
            signer_id = parts[1]
            gen_by_signer.setdefault(signer_id, []).append(p)

    forg_by_signer: Dict[str, List[Path]] = {}
    for p in forg_dir.glob("*.png"):
        parts = p.stem.split("_")
        if len(parts) >= 2:
            signer_id = parts[1]
            forg_by_signer.setdefault(signer_id, []).append(p)

    all_signers = sorted(list(gen_by_signer.keys()))
    rng = random.Random(seed)
    rng.shuffle(all_signers)

    n_total = len(all_signers)
    n_train = max(1, int(n_total * train_ratio))
    n_val = max(1, int(n_total * val_ratio))

    if split == "train":
        active_signers = all_signers[:n_train]
    elif split == "val":
        active_signers = all_signers[n_train : n_train + n_val]
    else:  # test
        active_signers = all_signers[n_train + n_val :]

    pairs: List[Tuple[Path, Path, float]] = []

    # 1. Genuine-Genuine pairs (label = 0.0)
    for s_id in active_signers:
        samples = gen_by_signer[s_id]
        if len(samples) < 2:
            continue
        signer_pos = []
        for i in range(len(samples)):
            for j in range(i + 1, min(i + 3, len(samples))):
                signer_pos.append((samples[i], samples[j], 0.0))
        if len(signer_pos) > max_positive_pairs_per_signer:
            signer_pos = rng.sample(signer_pos, max_positive_pairs_per_signer)
        pairs.extend(signer_pos)

    # 2. Genuine-Forged pairs (label = 1.0)
    num_positive = len(pairs)
    negative_pairs: List[Tuple[Path, Path, float]] = []

    for s_id in active_signers:
        gen_samples = gen_by_signer[s_id]
        forg_samples = forg_by_signer.get(s_id, [])

        # Skilled forgeries for this signer
        for g in gen_samples:
            if forg_samples:
                for f in rng.sample(forg_samples, min(2, len(forg_samples))):
                    negative_pairs.append((g, f, 1.0))

            # Random forgery (genuine signature from a different signer)
            other_signers = [o for o in active_signers if o != s_id]
            if other_signers:
                for _ in range(2):
                    other_id = rng.choice(other_signers)
                    other_g = rng.choice(gen_by_signer[other_id])
                    negative_pairs.append((g, other_g, 1.0))

    # Match negative pairs count exactly to positive pairs count
    if len(negative_pairs) >= num_positive:
        rng.shuffle(negative_pairs)
        negative_pairs = negative_pairs[:num_positive]
    elif len(negative_pairs) > 0 and len(negative_pairs) < num_positive:
        # Resample to match exactly
        extras = rng.choices(negative_pairs, k=num_positive - len(negative_pairs))
        negative_pairs.extend(extras)

    all_pairs = pairs + negative_pairs
    rng.shuffle(all_pairs)
    return all_pairs


def create_silo_dataloaders(
    silo_dir: Path,
    batch_size: int = 32,
    seed: int = SEED,
) -> Tuple[DataLoader, DataLoader, DataLoader]:
    """Create train, validation, and test dataloaders for a specific bank silo."""
    train_pairs = build_writer_disjoint_pairs(silo_dir, split="train", seed=seed)
    val_pairs = build_writer_disjoint_pairs(silo_dir, split="val", seed=seed)
    test_pairs = build_writer_disjoint_pairs(silo_dir, split="test", seed=seed)

    train_ds = SignaturePairDataset(train_pairs, augment=True)
    val_ds = SignaturePairDataset(val_pairs, augment=False)
    test_ds = SignaturePairDataset(test_pairs, augment=False)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=False)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False)

    return train_loader, val_loader, test_loader
