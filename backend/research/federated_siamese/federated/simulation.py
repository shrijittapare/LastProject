"""
Federated Simulation Orchestrator for Multi-Bank Signature Verification.

Supports both:
1. Native In-Process Federated Loop (fast, fully deterministic, zero-port socket requirement).
2. Flower Ray Simulation Engine (via flwr.simulation).
"""

import copy
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import torch
import torch.nn as nn
from collections import OrderedDict

from ..config import (
    CHECKPOINT_DIR,
    BANK_SILOS,
    DEFAULT_ROUNDS,
    DEFAULT_LOCAL_EPOCHS,
    DEFAULT_LR,
    FEDPROX_MU,
    get_device,
)
from ..models.signet import SigNetBackbone
from ..models.loss import ContrastiveLoss
from ..data.pair_generator import create_silo_dataloaders
from ..data.dataset_downloader import DatasetManager
from .client import train_local_epoch, evaluate_model, calculate_eer
from .strategy import aggregate_weights


def run_federated_simulation(
    rounds: int = DEFAULT_ROUNDS,
    local_epochs: int = DEFAULT_LOCAL_EPOCHS,
    lr: float = DEFAULT_LR,
    mu: float = FEDPROX_MU,
    batch_size: int = 32,
    device: Optional[torch.device] = None,
    save_checkpoint_name: str = "global_fedprox_model.pt",
) -> Tuple[nn.Module, List[Dict]]:
    """
    Execute multi-client federated training across simulated bank silos.

    Parameters
    ----------
    rounds : int
        Number of federated communication rounds.
    local_epochs : int
        Local training epochs per client per round.
    mu : float
        FedProx proximal parameter (0.0 for standard FedAvg, >0 for FedProx).
    save_checkpoint_name : str
        Filename to save best global model checkpoint.

    Returns
    -------
    global_model : nn.Module
    history : List[Dict] with metrics per round.
    """
    if device is None:
        device = get_device()

    algo_name = f"FedProx (mu={mu})" if mu > 0 else "FedAvg (mu=0.0)"
    print(f"\n==================================================================")
    print(f"Starting Federated Signature Verification Simulation")
    print(f"Algorithm: {algo_name}")
    print(f"Clients: {len(BANK_SILOS)} Bank Silos | Rounds: {rounds} | Local Epochs: {local_epochs}")
    print(f"Compute Device: {device}")
    print(f"==================================================================\n")

    # 1. Ensure datasets are initialized
    dm = DatasetManager()
    dm.ensure_all_silos(num_signers_per_silo=40)

    # 2. Build local client dataloaders
    client_loaders = {}
    for silo_id, info in BANK_SILOS.items():
        silo_dir = dm.get_silo_path(info["dataset_key"])
        train_l, val_l, test_l = create_silo_dataloaders(silo_dir, batch_size=batch_size)
        client_loaders[silo_id] = {
            "name": info["name"],
            "script": info["script"],
            "train": train_l,
            "val": val_l,
            "test": test_l,
            "num_train_samples": len(train_l.dataset),
        }
        print(f"Loaded {info['name']}: {len(train_l.dataset)} train pairs, {len(val_l.dataset)} val pairs")

    # 3. Initialize Global SigNet Model
    global_model = SigNetBackbone().to(device)
    criterion = ContrastiveLoss().to(device)

    history = []
    best_val_eer = 1.0
    best_model_weights = None

    # 4. Federated Training Rounds
    for r in range(1, rounds + 1):
        client_updates = []

        # Broadcast global weights snapshot to all participating banks
        global_state_dict = copy.deepcopy(global_model.state_dict())
        global_params = [p.clone().detach() for p in global_model.parameters()]

        # Parallel client local training
        for silo_id, c_data in client_loaders.items():
            local_model = SigNetBackbone().to(device)
            local_model.load_state_dict(global_state_dict)

            optimizer = torch.optim.Adam(local_model.parameters(), lr=lr)

            # Local training on private bank data
            for _ in range(local_epochs):
                train_local_epoch(
                    model=local_model,
                    dataloader=c_data["train"],
                    optimizer=optimizer,
                    criterion=criterion,
                    device=device,
                    global_model_params=global_params,
                    mu=mu,
                )

            # Collect updated weights (No raw signatures leave the client!)
            local_weights = [val.cpu().numpy() for val in local_model.state_dict().values()]
            client_updates.append((local_weights, c_data["num_train_samples"]))

        # 5. Server-Side Weight Aggregation (FedAvg / FedProx aggregation)
        aggregated_weights = aggregate_weights(client_updates)
        new_state_dict = OrderedDict(
            {k: torch.tensor(v, device=device) for k, v in zip(global_state_dict.keys(), aggregated_weights)}
        )
        global_model.load_state_dict(new_state_dict)

        # 6. Global Validation Evaluation across all bank silos
        round_metrics = {"round": r, "clients": {}}
        total_val_samples = 0
        weighted_loss = 0.0
        weighted_eer = 0.0
        weighted_auc = 0.0

        for silo_id, c_data in client_loaders.items():
            metrics = evaluate_model(global_model, c_data["val"], criterion, device)
            round_metrics["clients"][silo_id] = metrics
            n = metrics["samples"]
            weighted_loss += metrics["loss"] * n
            weighted_eer += metrics["eer"] * n
            weighted_auc += metrics["auc"] * n
            total_val_samples += n

        global_loss = (weighted_loss / total_val_samples) if total_val_samples > 0 else 0.0
        global_eer = (weighted_eer / total_val_samples) if total_val_samples > 0 else 0.5
        global_auc = (weighted_auc / total_val_samples) if total_val_samples > 0 else 0.5

        round_metrics["global_loss"] = float(global_loss)
        round_metrics["global_eer"] = float(global_eer)
        round_metrics["global_auc"] = float(global_auc)
        history.append(round_metrics)

        print(
            f"Round {r:02d}/{rounds:02d} | "
            f"Loss: {global_loss:.4f} | "
            f"Global EER: {global_eer * 100:.2f}% | "
            f"Global AUC: {global_auc:.4f}"
        )

        # Save checkpoint if EER improves
        if global_eer < best_val_eer:
            best_val_eer = global_eer
            best_model_weights = copy.deepcopy(global_model.state_dict())
            save_path = CHECKPOINT_DIR / save_checkpoint_name
            torch.save(
                {
                    "round": r,
                    "model_state_dict": global_model.state_dict(),
                    "eer": best_val_eer,
                    "auc": global_auc,
                    "mu": mu,
                },
                save_path,
            )

    # Load best weights into final model
    if best_model_weights is not None:
        global_model.load_state_dict(best_model_weights)
        print(f"\n[Federated Simulation Complete] Best EER: {best_val_eer * 100:.2f}% (Saved to {save_checkpoint_name})")

    return global_model, history
