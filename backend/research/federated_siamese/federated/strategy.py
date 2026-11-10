"""
Federated Strategy & Aggregation for FedProx / FedAvg.

Aggregates model weights across bank clients and tracks global EER convergence.
"""

from typing import List, Tuple, Dict, Optional, Union
from collections import OrderedDict
import numpy as np
import torch
from pathlib import Path
from ..config import CHECKPOINT_DIR

try:
    import flwr as fl
    from flwr.common import Parameters, Scalar, FitRes, EvaluateRes, ndarrays_to_parameters, parameters_to_ndarrays
    from flwr.server.strategy import FedAvg
    FLWR_AVAILABLE = True
except ImportError:
    FLWR_AVAILABLE = False
    FedAvg = object


def aggregate_weights(results: List[Tuple[List[np.ndarray], int]]) -> List[np.ndarray]:
    """Compute standard weighted average of client parameters: sum(n_k * w_k) / sum(n_k)."""
    total_examples = sum([num_examples for _, num_examples in results])
    if total_examples == 0:
        return results[0][0]

    aggregated_weights = [np.zeros(param.shape, dtype=np.float64) for param in results[0][0]]

    for weights, num_examples in results:
        factor = num_examples / total_examples
        for i, param in enumerate(weights):
            aggregated_weights[i] += param * factor

    return aggregated_weights


if FLWR_AVAILABLE:
    class FedProxStrategy(FedAvg):
        """
        Federated Averaging / FedProx Strategy with convergence tracking and best-checkpoint saving.
        """

        def __init__(
            self,
            checkpoint_dir: Path = CHECKPOINT_DIR,
            save_best_checkpoint: bool = True,
            **kwargs,
        ):
            super().__init__(**kwargs)
            self.checkpoint_dir = Path(checkpoint_dir)
            self.save_best_checkpoint = save_best_checkpoint
            self.history: List[Dict[str, Union[int, float]]] = []
            self.best_eer: float = 1.0

        def aggregate_fit(
            self,
            server_round: int,
            results: List[Tuple[fl.server.client_proxy.ClientProxy, FitRes]],
            failures: List[Union[Tuple[fl.server.client_proxy.ClientProxy, FitRes], BaseException]],
        ) -> Tuple[Optional[Parameters], Dict[str, Scalar]]:
            """Aggregate client model updates."""
            if not results:
                return None, {}

            weights_results = [
                (parameters_to_ndarrays(fit_res.parameters), fit_res.num_examples)
                for _, fit_res in results
            ]

            aggregated_ndarrays = aggregate_weights(weights_results)
            parameters_aggregated = ndarrays_to_parameters(aggregated_ndarrays)

            return parameters_aggregated, {}

        def aggregate_evaluate(
            self,
            server_round: int,
            results: List[Tuple[fl.server.client_proxy.ClientProxy, EvaluateRes]],
            failures: List[Union[Tuple[fl.server.client_proxy.ClientProxy, EvaluateRes], BaseException]],
        ) -> Tuple[Optional[float], Dict[str, Scalar]]:
            """Aggregate client evaluation metrics (loss, EER, AUC)."""
            if not results:
                return None, {}

            total_samples = sum([eval_res.num_examples for _, eval_res in results])
            if total_samples == 0:
                return None, {}

            weighted_loss = sum([eval_res.loss * eval_res.num_examples for _, eval_res in results]) / total_samples
            weighted_eer = sum([eval_res.metrics.get("eer", 0.5) * eval_res.num_examples for _, eval_res in results]) / total_samples
            weighted_auc = sum([eval_res.metrics.get("auc", 0.5) * eval_res.num_examples for _, eval_res in results]) / total_samples

            record = {
                "round": server_round,
                "loss": float(weighted_loss),
                "eer": float(weighted_eer),
                "auc": float(weighted_auc),
            }
            self.history.append(record)
            print(f"[Round {server_round:02d}] Global Loss: {weighted_loss:.4f} | EER: {weighted_eer * 100:.2f}% | AUC: {weighted_auc:.4f}")

            return weighted_loss, {"eer": weighted_eer, "auc": weighted_auc}
else:
    class FedProxStrategy:
        pass
