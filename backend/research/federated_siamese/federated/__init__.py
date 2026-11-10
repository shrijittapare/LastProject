"""Federated Learning components (Flower client, strategy, simulation)."""

from .client import BankSignatureClient, train_local_epoch, evaluate_model
from .strategy import FedProxStrategy
from .simulation import run_federated_simulation

__all__ = [
    "BankSignatureClient",
    "train_local_epoch",
    "evaluate_model",
    "FedProxStrategy",
    "run_federated_simulation",
]
