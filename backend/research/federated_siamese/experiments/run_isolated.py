"""
Condition 1: Isolated Silos Baseline (No Federated Learning).

Simulates banks training strictly in isolation on their local data without collaboration.
Establishes the performance floor under privacy constraints.
"""

from pathlib import Path
from typing import Dict
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from ..config import (
    BANK_SILOS,
    CHECKPOINT_DIR,
    REPORTS_DIR,
    DEFAULT_LR,
    get_device,
)
from ..models.signet import SigNetBackbone
from ..models.loss import ContrastiveLoss
from ..data.dataset_downloader import DatasetManager
from ..data.pair_generator import create_silo_dataloaders
from ..federated.client import train_local_epoch, evaluate_model


def run_isolated_benchmark(
    epochs: int = 15,
    lr: float = DEFAULT_LR,
    batch_size: int = 32,
) -> Dict[str, Dict]:
    """
    Train an isolated model for each bank silo independently.
    """
    device = get_device()
    print("\n==================================================================")
    print("Executing Benchmark Condition 1: Isolated Bank Silos (No FL)")
    print("==================================================================")

    dm = DatasetManager()
    dm.ensure_all_silos(num_signers_per_silo=40)

    results = {}
    models = {}

    for silo_id, info in BANK_SILOS.items():
        print(f"\n--- Training Isolated Model for {info['name']} ---")
        silo_dir = dm.get_silo_path(info["dataset_key"])
        train_l, val_l, test_l = create_silo_dataloaders(silo_dir, batch_size=batch_size)

        model = SigNetBackbone().to(device)
        criterion = ContrastiveLoss().to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)

        best_eer = 1.0
        best_state = None

        for ep in range(1, epochs + 1):
            loss = train_local_epoch(model, train_l, optimizer, criterion, device)
            val_metrics = evaluate_model(model, val_l, criterion, device)
            if val_metrics["eer"] < best_eer:
                best_eer = val_metrics["eer"]
                best_state = model.state_dict()

            print(f"Epoch {ep:02d}/{epochs:02d} | Train Loss: {loss:.4f} | Val EER: {val_metrics['eer']*100:.2f}% | AUC: {val_metrics['auc']:.4f}")

        if best_state is not None:
            model.load_state_dict(best_state)

        # Save checkpoint
        ckpt_path = CHECKPOINT_DIR / f"isolated_{silo_id}.pt"
        torch.save({"model_state_dict": model.state_dict(), "best_eer": best_eer}, ckpt_path)

        # Evaluate on local test set
        test_metrics = evaluate_model(model, test_l, criterion, device)
        results[silo_id] = test_metrics
        models[silo_id] = model
        print(f"-> Test Performance on {info['name']}: EER={test_metrics['eer']*100:.2f}%, AUC={test_metrics['auc']:.4f}")

    return results


if __name__ == "__main__":
    run_isolated_benchmark()
