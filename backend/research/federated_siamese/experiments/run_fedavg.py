"""
Condition 3: Standard Federated Averaging (FedAvg baseline, \u03bc=0.0).

Demonstrates federated learning without data sharing, but highlights potential drift
when client data distributions are non-IID across scripts.
"""

from pathlib import Path
from ..config import DEFAULT_ROUNDS, DEFAULT_LOCAL_EPOCHS, DEFAULT_LR
from ..federated.simulation import run_federated_simulation


def run_fedavg_benchmark(
    rounds: int = DEFAULT_ROUNDS,
    local_epochs: int = DEFAULT_LOCAL_EPOCHS,
    lr: float = DEFAULT_LR,
):
    print("\n==================================================================")
    print("Executing Benchmark Condition 3: Federated Learning with FedAvg (mu=0.0)")
    print("==================================================================")

    model, history = run_federated_simulation(
        rounds=rounds,
        local_epochs=local_epochs,
        lr=lr,
        mu=0.0,
        save_checkpoint_name="global_fedavg_model.pt",
    )
    return model, history


if __name__ == "__main__":
    run_fedavg_benchmark()
