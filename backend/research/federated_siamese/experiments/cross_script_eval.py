"""
Cross-Script Generalization Benchmark.

Tests domain transferability of the Siamese embedding space:
Trains on Latin (CEDAR) + Devanagari (Hindi), and evaluates zero-shot on Bengali.
"""

from pathlib import Path
from typing import Dict
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, ConcatDataset

from ..config import BANK_SILOS, REPORTS_DIR, get_device
from ..models.signet import SigNetBackbone
from ..models.loss import ContrastiveLoss
from ..data.dataset_downloader import DatasetManager
from ..data.pair_generator import create_silo_dataloaders
from ..federated.client import train_local_epoch, evaluate_model


def evaluate_cross_script_transfer(epochs: int = 15, lr: float = 1e-4) -> Dict[str, float]:
    device = get_device()
    print("\n==================================================================")
    print("Evaluating Cross-Script Generalization (Latin + Hindi -> Bengali)")
    print("==================================================================")

    dm = DatasetManager()
    dm.ensure_all_silos(num_signers_per_silo=40)

    # Load Source Scripts: Bank 1 (Latin) + Bank 2 (Hindi)
    train_datasets = []
    val_datasets = []
    for silo_key in ["cedar", "bhsig_hindi"]:
        silo_dir = dm.get_silo_path(silo_key)
        tr, va, _ = create_silo_dataloaders(silo_dir, batch_size=32)
        train_datasets.append(tr.dataset)
        val_datasets.append(va.dataset)

    # Target Script: Bank 3 (Bengali) - Test only!
    bengali_dir = dm.get_silo_path("bhsig_bengali")
    _, _, bengali_test = create_silo_dataloaders(bengali_dir, batch_size=32)

    source_train = DataLoader(ConcatDataset(train_datasets), batch_size=32, shuffle=True)
    source_val = DataLoader(ConcatDataset(val_datasets), batch_size=32, shuffle=False)

    model = SigNetBackbone().to(device)
    criterion = ContrastiveLoss().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    for ep in range(1, epochs + 1):
        loss = train_local_epoch(model, source_train, optimizer, criterion, device)

    # Evaluate zero-shot on Bengali test set
    zero_shot_metrics = evaluate_model(model, bengali_test, criterion, device)
    print(f"\n[Zero-Shot Transfer onto Bengali Test Set]")
    print(f"EER: {zero_shot_metrics['eer']*100:.2f}% | AUC: {zero_shot_metrics['auc']:.4f}")

    return zero_shot_metrics


if __name__ == "__main__":
    evaluate_cross_script_transfer()
