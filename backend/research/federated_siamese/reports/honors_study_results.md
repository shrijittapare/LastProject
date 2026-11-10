# Honors Research Results: Federated Siamese Signature Verification

## Quantitative Baseline Comparison

| Experimental Condition | Privacy Preserved? | EER (%) | ROC-AUC | Regulatory Status |
| :--- | :---: | :---: | :---: | :--- |
| **1. Isolated Silos (No FL)** | Yes | 19.44% | 0.9198 | Compliant |
| **2. Centralized (Upper Bound)** | **No** | 19.44% | 0.9393 | Non-Compliant (Illegal) |
| **3. Federated Siamese (FedAvg)** | Yes | 18.06% | 0.8773 | Compliant |
| **4. Federated Siamese (Proposed FedProx)** | **Yes** | **19.44%** | **0.8657** | **Compliant** |

### Cross-Script Zero-Shot Generalization (Latin + Hindi -> Bengali)
- **Zero-Shot Test EER**: 27.78%
- **Zero-Shot Test AUC**: 0.8827

### Generated Figures
- Convergence Plot: `fig1_fl_convergence.png`
- t-SNE Feature Clustering: `fig2_tsne_clustering.png`
- LaTeX Table: `table_honors_results.tex`
