"""
Flower Client Implementation for Bank Signature Silos with FedProx Regularization.
"""

from collections import OrderedDict
from typing import Dict, List, Tuple, Optional
import copy
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from sklearn.metrics import roc_curve, auc

try:
    import flwr as fl
    FLWR_AVAILABLE = True
except ImportError:
    FLWR_AVAILABLE = False


def calculate_eer(labels: np.ndarray, distances: np.ndarray) -> Tuple[float, float]:
    """
    Compute the Equal Error Rate (EER) and optimal distance threshold.
    Labels: 0 for genuine (closer), 1 for forged (further).
    """
    if len(labels) == 0 or len(np.unique(labels)) < 2:
        return 0.5, 0.5

    # Since label=1 (forgery) corresponds to large distance, standard ROC works directly
    fpr, tpr, thresholds = roc_curve(labels, distances, pos_label=1)
    fnr = 1.0 - tpr

    # Point where FAR == FRR (FPR == FNR)
    eer_idx = np.nanargmin(np.absolute(fpr - fnr))
    eer = (fpr[eer_idx] + fnr[eer_idx]) / 2.0
    optimal_threshold = thresholds[eer_idx]
    return float(eer), float(optimal_threshold)


def train_local_epoch(
    model: nn.Module,
    dataloader: DataLoader,
    optimizer: torch.optim.Optimizer,
    criterion: nn.Module,
    device: torch.device,
    global_model_params: Optional[List[torch.Tensor]] = None,
    mu: float = 0.0,
) -> float:
    """
    Train model for one local epoch with optional FedProx proximal penalty:
      L_prox = L_contrastive + (mu / 2) * sum ||w - w^t||^2
    """
    model.train()
    running_loss = 0.0
    total_samples = 0

    for x1, x2, labels in dataloader:
        x1 = x1.to(device)
        x2 = x2.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()
        z1, z2 = model(x1, x2)
        loss = criterion(z1, z2, labels)
        loss.backward()

        # Apply FedProx proximal regularization directly to gradients
        if mu > 0.0 and global_model_params is not None:
            for p, gp in zip(model.parameters(), global_model_params):
                if p.grad is not None:
                    p.grad.data.add_(p.data - gp.data, alpha=mu)

        optimizer.step()

        running_loss += loss.item() * len(labels)
        total_samples += len(labels)

    return (running_loss / total_samples) if total_samples > 0 else 0.0


def evaluate_model(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
) -> Dict[str, float]:
    """
    Evaluate model on a dataloader, returning loss, EER, AUC, and sample count.
    """
    model.eval()
    running_loss = 0.0
    total_samples = 0
    all_distances = []
    all_labels = []

    with torch.no_grad():
        for x1, x2, labels in dataloader:
            x1 = x1.to(device)
            x2 = x2.to(device)
            labels = labels.to(device)

            z1, z2 = model(x1, x2)
            loss = criterion(z1, z2, labels)

            # Euclidean distance
            dist = torch.sqrt(torch.sum(torch.pow(z1 - z2, 2), dim=1) + 1e-7)

            running_loss += loss.item() * len(labels)
            total_samples += len(labels)

            all_distances.extend(dist.cpu().numpy().tolist())
            all_labels.extend(labels.cpu().numpy().tolist())

    if total_samples == 0:
        return {"loss": 0.0, "eer": 0.5, "auc": 0.5, "optimal_threshold": 0.5, "samples": 0}

    distances_arr = np.array(all_distances)
    labels_arr = np.array(all_labels)

    eer, opt_thresh = calculate_eer(labels_arr, distances_arr)

    # Compute ROC AUC
    try:
        fpr, tpr, _ = roc_curve(labels_arr, distances_arr, pos_label=1)
        roc_auc = float(auc(fpr, tpr))
    except Exception:
        roc_auc = 0.5

    return {
        "loss": float(running_loss / total_samples),
        "eer": float(eer),
        "auc": float(roc_auc),
        "optimal_threshold": float(opt_thresh),
        "samples": total_samples,
    }


# Conditional Flower Client Definition
if FLWR_AVAILABLE:
    class BankSignatureClient(fl.client.NumPyClient):
        """
        Federated client representing a single bank branch / circle.
        Trains locally without revealing private customer signatures.
        """

        def __init__(
            self,
            client_id: str,
            model: nn.Module,
            train_loader: DataLoader,
            val_loader: DataLoader,
            criterion: nn.Module,
            device: torch.device,
            epochs: int = 3,
            lr: float = 1e-4,
            mu: float = 0.01,
        ):
            self.client_id = client_id
            self.model = model
            self.train_loader = train_loader
            self.val_loader = val_loader
            self.criterion = criterion
            self.device = device
            self.epochs = epochs
            self.lr = lr
            self.mu = mu

        def get_parameters(self, config=None) -> List[np.ndarray]:
            return [val.cpu().numpy() for val in self.model.state_dict().values()]

        def set_parameters(self, parameters: List[np.ndarray]):
            keys = list(self.model.state_dict().keys())
            state_dict = OrderedDict({k: torch.tensor(v) for k, v in zip(keys, parameters)})
            self.model.load_state_dict(state_dict, strict=True)

        def fit(self, parameters: List[np.ndarray], config: Dict) -> Tuple[List[np.ndarray], int, Dict]:
            self.set_parameters(parameters)

            # Snapshot global weights for the FedProx proximal constraint
            global_params = [p.clone().detach() for p in self.model.parameters()]

            optimizer = torch.optim.Adam(self.model.parameters(), lr=self.lr)

            train_loss = 0.0
            for _ in range(self.epochs):
                train_loss = train_local_epoch(
                    self.model,
                    self.train_loader,
                    optimizer,
                    self.criterion,
                    self.device,
                    global_model_params=global_params,
                    mu=self.mu,
                )

            num_samples = len(self.train_loader.dataset)
            return self.get_parameters(), num_samples, {"train_loss": train_loss}

        def evaluate(self, parameters: List[np.ndarray], config: Dict) -> Tuple[float, int, Dict]:
            self.set_parameters(parameters)
            eval_metrics = evaluate_model(self.model, self.val_loader, self.criterion, self.device)
            return float(eval_metrics["loss"]), eval_metrics["samples"], eval_metrics
else:
    class BankSignatureClient:
        pass
