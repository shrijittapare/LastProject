"""
Condition 2: Centralized Model Baseline (Privacy-Violating Upper Bound).

Simulates pooling all bank signatures into a single centralized server.
Establishes the empirical upper bound for comparison against Federated Learning.
"""

from pathlib import Path
from typing import Dict, List
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, ConcatDataset

from ..config import (
    BANK_SILOS,
    CHECKPOINT_DIR,
    DEFAULT_LR,
    get_device,
)
from ..models.signet import SigNetBackbone
from ..models.loss import ContrastiveLoss
from ..data.dataset_downloader import DatasetManager
from ..data.pair_generator import create_silo_dataloaders
from ..federated.client import train_local_epoch, evaluate_model


def run_centralized_benchmark(
    epochs: int = 15,
    lr: float = DEFAULT_LR,
    batch_size: int = 32,
) -> Dict[str, float]:
    """
    Train a single unified model on the pooled datasets of all bank silos.
    """
    device = get_device()
    print("\n==================================================================")
    print("Executing Benchmark Condition 2: Centralized Model (Upper Bound)")
    print("==================================================================")

    dm = DatasetManager()
    dm.ensure_all_silos(num_signers_per_silo=40)

    train_datasets = []
    val_datasets = []
    test_datasets = []

    for _, info in BANK_SILOS.items():
        silo_dir = dm.get_silo_path(info["dataset_key"])
        train_l, val_l, test_l = create_silo_dataloaders(silo_dir, batch_size=batch_size)
        train_datasets.append(train_l.dataset)
        val_datasets.append(val_l.dataset)
        test_datasets.append(test_l.dataset)

    pooled_train = DataLoader(ConcatDataset(train_datasets), batch_size=batch_size, shuffle=True)
    pooled_val = DataLoader(ConcatDataset(val_datasets), batch_size=batch_size, shuffle=False)
    pooled_test = DataLoader(ConcatDataset(test_datasets), batch_size=batch_size, shuffle=False)

    print(f"Pooled Training Set: {len(pooled_train.dataset)} pairs across all 3 scripts")

    model = SigNetBackbone().to(device)
    criterion = ContrastiveLoss().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    best_eer = 1.0
    best_state = None

    for ep in range(1, epochs + 1):
        loss = train_local_epoch(model, pooled_train, optimizer, criterion, device)
        val_metrics = evaluate_model(model, pooled_val, criterion, device)

        if val_metrics["eer"] < best_eer:
            best_eer = val_metrics["eer"]
            best_state = model.state_dict()

        print(f"Epoch {ep:02d}/{epochs:02d} | Pooled Loss: {loss:.4f} | Val EER: {val_metrics['eer']*100:.2f}% | AUC: {val_metrics['auc']:.4f}")

    if best_state is not None:
        model.load_state_dict(best_state)

    ckpt_path = CHECKPOINT_DIR / "centralized_baseline.pt"
    torch.save({"model_state_dict": model.state_dict(), "best_eer": best_eer}, ckpt_path)

    test_metrics = evaluate_model(model, pooled_test, criterion, device)
    print(f"\n[Centralized Upper Bound Test Performance]")
    print(f"EER: {test_metrics['eer']*100:.2f}% | AUC: {test_metrics['auc']:.4f} | Loss: {test_metrics['loss']:.4f}")
    return test_metrics


if __name__ == "__main__":
    run_centralized_benchmark()
