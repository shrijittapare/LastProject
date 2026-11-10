"""
Condition 4: Proposed Federated Siamese CNN with FedProx (\u03bc=0.01).

Our proposed contribution: Mitigates multi-script client drift across bank silos
using proximal regularization, achieving near-centralized accuracy while keeping
biometric signatures private.
"""

from pathlib import Path
from ..config import DEFAULT_ROUNDS, DEFAULT_LOCAL_EPOCHS, DEFAULT_LR, FEDPROX_MU
from ..federated.simulation import run_federated_simulation


def run_fedprox_benchmark(
    rounds: int = DEFAULT_ROUNDS,
    local_epochs: int = DEFAULT_LOCAL_EPOCHS,
    lr: float = DEFAULT_LR,
    mu: float = FEDPROX_MU,
):
    print("\n==================================================================")
    print(f"Executing Benchmark Condition 4: Proposed Federated Siamese with FedProx (mu={mu})")
    print("==================================================================")

    model, history = run_federated_simulation(
        rounds=rounds,
        local_epochs=local_epochs,
        lr=lr,
        mu=mu,
        save_checkpoint_name="global_fedprox_model.pt",
    )
    return model, history


if __name__ == "__main__":
    run_fedprox_benchmark()
