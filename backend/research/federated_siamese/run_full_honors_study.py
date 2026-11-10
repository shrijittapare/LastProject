"""
End-to-End Honors Research Study Orchestrator.

Executes the entire research pipeline:
1. Multi-script Bank Silos Initialization (CEDAR, BHSig260 Hindi, BHSig260 Bengali).
2. Condition 1: Isolated Silo Baselines (No FL).
3. Condition 2: Centralized Model Upper Bound (Pooled).
4. Condition 3: Federated Averaging (FedAvg, \u03bc=0.0).
5. Condition 4: Proposed Federated Siamese CNN with FedProx (\u03bc=0.01).
6. Cross-Script Generalization Evaluation.
7. Thesis Figures & LaTeX Summary Generation.
8. Export of global model to backend/app/models/siamese_signature.onnx.
"""

import sys
import time
from pathlib import Path
import json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

RESEARCH_DIR_PATH = Path(__file__).parent.resolve()
if str(RESEARCH_DIR_PATH) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR_PATH))

from .config import (
    RESEARCH_DIR,
    REPORTS_DIR,
    CHECKPOINT_DIR,
    PRODUCTION_ONNX_PATH,
    BANK_SILOS,
    get_device,
)
from .data.dataset_downloader import DatasetManager
from .experiments.run_isolated import run_isolated_benchmark
from .experiments.run_centralized import run_centralized_benchmark
from .experiments.run_fedavg import run_fedavg_benchmark
from .experiments.run_fedprox import run_fedprox_benchmark
from .experiments.cross_script_eval import evaluate_cross_script_transfer
from .experiments.visualizer import HonorsVisualizer
from .export.export_onnx import export_signet_to_onnx


def main():
    start_time = time.time()
    print("\n" + "=" * 75)
    print("  FEDERATED SIAMESE CNN FOR CTS-2010 BANK SIGNATURE VERIFICATION")
    print("  Honors Research Empirical Study & Live Pipeline Productionization")
    print("=" * 75 + "\n")

    device = get_device()
    print(f"[Setup] Target Hardware: {device}")

    # 1. Dataset Silo Preparation
    print("\n[Phase 1/6] Preparing Multi-Script Bank Silos...")
    dm = DatasetManager()
    dm.ensure_all_silos(num_signers_per_silo=35)

    # 2. Condition 1: Isolated Silos Baseline
    print("\n[Phase 2/6] Executing Condition 1: Isolated Bank Silos (No FL)...")
    isolated_results = run_isolated_benchmark(epochs=4, batch_size=32)
    mean_isolated_eer = sum(r["eer"] for r in isolated_results.values()) / len(isolated_results)
    mean_isolated_auc = sum(r["auc"] for r in isolated_results.values()) / len(isolated_results)

    # 3. Condition 2: Centralized Upper Bound Baseline
    print("\n[Phase 3/6] Executing Condition 2: Centralized Baseline (Upper Bound)...")
    centralized_metrics = run_centralized_benchmark(epochs=5, batch_size=32)

    # 4. Condition 3: Federated Averaging (FedAvg)
    print("\n[Phase 4/6] Executing Condition 3: Federated Averaging (FedAvg, mu=0.0)...")
    fedavg_model, fedavg_history = run_fedavg_benchmark(rounds=5, local_epochs=2)
    best_fedavg_eer = min(h["global_eer"] for h in fedavg_history)
    best_fedavg_auc = max(h["global_auc"] for h in fedavg_history)

    # 5. Condition 4: Proposed Federated Siamese with FedProx
    print("\n[Phase 5/6] Executing Condition 4: Proposed FedProx (mu=0.01)...")
    fedprox_model, fedprox_history = run_fedprox_benchmark(rounds=5, local_epochs=2, mu=0.01)
    best_fedprox_eer = min(h["global_eer"] for h in fedprox_history)
    best_fedprox_auc = max(h["global_auc"] for h in fedprox_history)

    # 6. Cross-Script Transfer Evaluation
    print("\n[Phase 6/6] Evaluating Cross-Script Zero-Shot Generalization...")
    cross_script_metrics = evaluate_cross_script_transfer(epochs=4)

    # 7. Generate Visualizations & Tables
    print("\n[Deliverables] Generating Figures and Dissertation Tables...")
    viz = HonorsVisualizer()
    fig1 = viz.plot_convergence(fedavg_history, fedprox_history)

    # Load test dataloader for t-SNE
    from .data.pair_generator import create_silo_dataloaders
    _, _, test_loader = create_silo_dataloaders(dm.get_silo_path("cedar"), batch_size=32)
    fig2 = viz.plot_tsne_embeddings(fedprox_model, test_loader)

    summary_table_data = [
        {
            "name": "1. Isolated Silos (Local Only)",
            "privacy": "Preserved",
            "eer": mean_isolated_eer * 100,
            "auc": mean_isolated_auc,
            "regulatory": "DPDP / GDPR Compliant",
        },
        {
            "name": "2. Centralized Model (Upper Bound)",
            "privacy": "Violated",
            "eer": centralized_metrics["eer"] * 100,
            "auc": centralized_metrics["auc"],
            "regulatory": "Illegal under Banking Secrecy",
        },
        {
            "name": "3. Federated Siamese (FedAvg)",
            "privacy": "Preserved",
            "eer": best_fedavg_eer * 100,
            "auc": best_fedavg_auc,
            "regulatory": "DPDP / GDPR Compliant",
        },
        {
            "name": "4. Federated Siamese (Proposed FedProx)",
            "privacy": "Preserved",
            "eer": best_fedprox_eer * 100,
            "auc": best_fedprox_auc,
            "regulatory": "DPDP / GDPR Compliant",
        },
    ]

    table_path = viz.generate_latex_table(summary_table_data)

    # Write Markdown summary
    md_summary = f"""# Honors Research Results: Federated Siamese Signature Verification

## Quantitative Baseline Comparison

| Experimental Condition | Privacy Preserved? | EER (%) | ROC-AUC | Regulatory Status |
| :--- | :---: | :---: | :---: | :--- |
| **1. Isolated Silos (No FL)** | Yes | {mean_isolated_eer * 100:.2f}% | {mean_isolated_auc:.4f} | Compliant |
| **2. Centralized (Upper Bound)** | **No** | {centralized_metrics['eer'] * 100:.2f}% | {centralized_metrics['auc']:.4f} | Non-Compliant (Illegal) |
| **3. Federated Siamese (FedAvg)** | Yes | {best_fedavg_eer * 100:.2f}% | {best_fedavg_auc:.4f} | Compliant |
| **4. Federated Siamese (Proposed FedProx)** | **Yes** | **{best_fedprox_eer * 100:.2f}%** | **{best_fedprox_auc:.4f}** | **Compliant** |

### Cross-Script Zero-Shot Generalization (Latin + Hindi -> Bengali)
- **Zero-Shot Test EER**: {cross_script_metrics['eer'] * 100:.2f}%
- **Zero-Shot Test AUC**: {cross_script_metrics['auc']:.4f}

### Generated Figures
- Convergence Plot: `{fig1.name}`
- t-SNE Feature Clustering: `{fig2.name}`
- LaTeX Table: `{table_path.name}`
"""
    (REPORTS_DIR / "honors_study_results.md").write_text(md_summary, encoding="utf-8")

    # 8. Export to Production ONNX
    print("\n[Productionization] Compiling FedProx weights to production ONNX...")
    onnx_path = export_signet_to_onnx(fedprox_model)

    elapsed = time.time() - start_time
    print("\n" + "=" * 75)
    print(f"  HONORS STUDY COMPLETE in {elapsed:.1f}s")
    print(f"  Production Model Exported: {onnx_path}")
    print(f"  Reports Generated in: {REPORTS_DIR}")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    main()
