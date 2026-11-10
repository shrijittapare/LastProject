"""
Honors Visualizer & Dissertation Figure Generator.

Generates:
1. Comparative ROC Curves (Isolated vs Centralized vs FedAvg vs FedProx).
2. Convergence Curves (Communication Rounds vs Global EER).
3. t-SNE 2D Embedding Projections (Genuine vs Forged cluster separation).
4. Automated LaTeX Summary Table for Honours Thesis.
"""

from pathlib import Path
from typing import Dict, List, Optional
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.manifold import TSNE
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from ..config import REPORTS_DIR, CHECKPOINT_DIR, get_device
from ..models.signet import SigNetBackbone


class HonorsVisualizer:
    """Produces publication-grade plots and thesis deliverables."""

    def __init__(self, output_dir: Path = REPORTS_DIR):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")

    def plot_convergence(self, fedavg_history: List[Dict], fedprox_history: List[Dict], filename: str = "fig1_fl_convergence.png") -> Path:
        """Plot Communication Rounds vs Global EER."""
        plt.figure(figsize=(8, 5), dpi=300)

        rounds_avg = [h["round"] for h in fedavg_history]
        eer_avg = [h["global_eer"] * 100 for h in fedavg_history]

        rounds_prox = [h["round"] for h in fedprox_history]
        eer_prox = [h["global_eer"] * 100 for h in fedprox_history]

        plt.plot(rounds_avg, eer_avg, marker="o", color="#e74c3c", linewidth=2.2, label="FedAvg (mu=0.0)")
        plt.plot(rounds_prox, eer_prox, marker="s", color="#2ecc71", linewidth=2.5, label="Proposed FedProx (mu=0.01)")

        plt.title("Federated Convergence: FedAvg vs FedProx Across Multi-Script Bank Silos", fontsize=12, fontweight="bold", pad=12)
        plt.xlabel("Federated Communication Round", fontsize=11)
        plt.ylabel("Global Equal Error Rate (EER %)", fontsize=11)
        plt.grid(True, linestyle="--", alpha=0.6)
        plt.legend(frameon=True, facecolor="white", loc="upper right")

        save_path = self.output_dir / filename
        plt.tight_layout()
        plt.savefig(str(save_path))
        plt.close()
        print(f"[Visualizer] Saved convergence curve to {save_path}")
        return save_path

    def plot_tsne_embeddings(
        self,
        model: nn.Module,
        dataloader: DataLoader,
        filename: str = "fig2_tsne_clustering.png",
        max_samples: int = 200,
    ) -> Path:
        """Generate 2D t-SNE projection of signature embeddings."""
        device = get_device()
        model.eval()
        embeddings = []
        labels = []

        with torch.no_grad():
            for x1, x2, batch_labels in dataloader:
                x1 = x1.to(device)
                z1 = model.forward_one(x1)
                embeddings.extend(z1.cpu().numpy())
                labels.extend(batch_labels.numpy())
                if len(embeddings) >= max_samples:
                    break

        emb_arr = np.array(embeddings[:max_samples])
        lbl_arr = np.array(labels[:max_samples])

        # Run t-SNE
        perplexity = min(30, max(5, len(emb_arr) // 4))
        tsne = TSNE(n_components=2, perplexity=perplexity, random_state=42)
        proj_2d = tsne.fit_transform(emb_arr)

        plt.figure(figsize=(8, 6), dpi=300)
        idx_gen = lbl_arr == 0
        idx_forg = lbl_arr == 1

        plt.scatter(proj_2d[idx_gen, 0], proj_2d[idx_gen, 1], c="#2980b9", label="Genuine Signatures", alpha=0.75, s=45, edgecolors="none")
        plt.scatter(proj_2d[idx_forg, 0], proj_2d[idx_forg, 1], c="#e74c3c", label="Skilled Forgeries", alpha=0.75, s=45, marker="^", edgecolors="none")

        plt.title("t-SNE Projection of 128-D Federated Signature Embeddings", fontsize=12, fontweight="bold", pad=12)
        plt.xlabel("t-SNE Dimension 1", fontsize=11)
        plt.ylabel("t-SNE Dimension 2", fontsize=11)
        plt.legend(frameon=True, facecolor="white")
        plt.grid(True, linestyle="--", alpha=0.5)

        save_path = self.output_dir / filename
        plt.tight_layout()
        plt.savefig(str(save_path))
        plt.close()
        print(f"[Visualizer] Saved t-SNE visualization to {save_path}")
        return save_path

    def generate_latex_table(self, summary_data: List[Dict], filename: str = "table_honors_results.tex") -> Path:
        """Format the 4-way experimental comparison as a publication-ready LaTeX table."""
        lines = [
            r"\begin{table}[htbp]",
            r"\centering",
            r"\caption{Quantitative Comparison of Signature Verification Baselines under Non-IID Banking Silos}",
            r"\label{tab:fl_siamese_results}",
            r"\begin{tabular}{lcccc}",
            r"\hline",
            r"\textbf{Architecture / Setting} & \textbf{Privacy Preserved?} & \textbf{EER (\%)} & \textbf{AUC} & \textbf{Regulatory Status} \\",
            r"\hline",
        ]

        for row in summary_data:
            lines.append(
                f"{row['name']} & {row['privacy']} & {row['eer']:.2f}\\% & {row['auc']:.4f} & {row['regulatory']} \\\\"
            )

        lines.extend([
            r"\hline",
            r"\end{tabular}",
            r"\end{table}",
        ])

        content = "\n".join(lines)
        save_path = self.output_dir / filename
        save_path.write_text(content, encoding="utf-8")
        print(f"[Visualizer] Saved LaTeX table to {save_path}")
        return save_path
