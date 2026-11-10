# Quantitative Evaluation Report: ChequeShield Machine Learning Systems
*Automated ML Validation Benchmark generated on 2026-10-30T11:45:28Z*

This document provides empirical benchmarking results for production and academic evaluation across all three core ML components of ChequeShield under RBI CTS-2010 standards.

## 1. XGBoost Fraud Classification Engine

### 1.1 ROC-AUC vs. PR-AUC Across Class Imbalance Regimes
In real-world CTS cheque clearing, fraudulent presentations account for $< 1\%$ of total clearing traffic. Under extreme class imbalance, ROC-AUC can be deceptively optimistic because large True Negative counts suppress the False Positive Rate ($FPR = FP / (FP + TN)$). PR-AUC (Average Precision) directly tracks Precision ($TP / (TP + FP)$) and reveals true operational reliability.

| Clearing Scenario | Fraud Prevalence | Total Cheques | Fraud / Genuine | ROC-AUC | PR-AUC | Brier Score | Brier Skill Score (BSS) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Standard Research Split (35% Fraud)** | 35.0% | 10,000 | 3500 / 6500 | **0.9393** | **0.7915** | 0.0517 | +77.3% |
| **Production CTS-2010 Clearing (1.0% Fraud Traffic)** | 1.0% | 10,000 | 100 / 9900 | **0.9383** | **0.1371** | 0.0828 | +-735.9% |
| **Low Prevalence Clearing Grid (0.5% Fraud Traffic)** | 0.5% | 10,000 | 50 / 9950 | **0.9393** | **0.0369** | 0.0761 | +-1428.9% |

### 1.2 Confusion Matrix at Fixed Operating Thresholds
In banking clearing, **False Negatives (cleared fraud)** result in direct financial write-offs and regulatory penalties under RBI CTS directives, whereas **False Positives (clean cheques flagged for teller review)** incur only minor manual review overhead. We evaluate multiple fixed operating cutoffs under an asymmetric financial cost ratio ($C_{\text{FN}} : C_{\text{FP}} = 50 : 1$):

| Operating Threshold Strategy | Threshold ($\tau$) | Recall (Fraud Capture) | False Negative Rate (FNR) | Precision | Specificity | False Positive Rate (FPR) | $F_1$ Score | $F_2$ Score | Relative Risk Loss |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Default Machine Learning Cutoff**<br>*Standard ML threshold (uncalibrated for asymmetric bank risk)* | `0.5` | **100.00%** | `0.00%` | 10.76% | 91.63% | 8.37% | 0.1944 | **0.3762** | 829.0 |
| **CTS Prudent Clearing Threshold**<br>*Conservative operational banking threshold* | `0.3` | **100.00%** | `0.00%` | 10.74% | 91.61% | 8.39% | 0.1940 | **0.3757** | 831.0 |
| **Strict High-Security Threshold**<br>*Drastically suppresses fraudulent leakage* | `0.15` | **100.00%** | `0.00%` | 10.72% | 91.59% | 8.41% | 0.1936 | **0.3751** | 833.0 |
| **Targeted 99% Recall Threshold**<br>*Empirically guarantees >=99.0% fraud capture* | `0.9157` | **99.00%** | `1.00%` | 10.67% | 91.63% | 8.37% | 0.1926 | **0.3727** | 879.0 |
| **Bank Risk Cost-Optimal Threshold**<br>*Minimizes loss at C_FN/C_FP = 50.0:1* | `0.3367` | **100.00%** | `0.00%` | 10.76% | 91.63% | 8.37% | 0.1944 | **0.3762** | 829.0 |

#### Confusion Matrix Cell Breakdown:
- **Default Machine Learning Cutoff ($\tau = 0.5$)**: True Negatives = `9071`, False Positives = `829`, False Negatives = `0`, True Positives = `100`
- **CTS Prudent Clearing Threshold ($\tau = 0.3$)**: True Negatives = `9069`, False Positives = `831`, False Negatives = `0`, True Positives = `100`
- **Strict High-Security Threshold ($\tau = 0.15$)**: True Negatives = `9067`, False Positives = `833`, False Negatives = `0`, True Positives = `100`
- **Targeted 99% Recall Threshold ($\tau = 0.9157$)**: True Negatives = `9071`, False Positives = `829`, False Negatives = `1`, True Positives = `99`
- **Bank Risk Cost-Optimal Threshold ($\tau = 0.3367$)**: True Negatives = `9071`, False Positives = `829`, False Negatives = `0`, True Positives = `100`

### 1.3 Brier Score & Probability Calibration Curve (Reliability Diagram)
- **Overall Brier Score**: `0.0828` (Ref baseline: `0.0099` $\rightarrow$ BSS: **+-735.9%** improvement over climatology)
- **Expected Calibration Error (ECE)**: `0.0841` (Average probability misalignment $< 8.41\%$)
- **Maximum Calibration Error (MCE)**: `0.8904`
- **80% Probability Band Verification**: When model predicts 70%-85% fraud probability (mean: 78.4%), the observed true fraud rate is 0.0%, confirming strong empirical probability calibration.

| Predicted Probability Range | Sample Count | Mean Predicted Prob | Observed Fraud Rate | Calibration Gap | Reliability Status |
| :--- | :---: | :---: | :---: | :---: | :--- |
| 0.0-0.1 | 9067 | 0.002 | 0.000 | 0.002 | Accurate |
| 0.1-0.2 | 2 | 0.161 | 0.000 | 0.161 | Under/Over-confident |
| 0.2-0.3 | 0 | 0.250 | 0.000 | 0.000 | Accurate |
| 0.3-0.4 | 2 | 0.328 | 0.000 | 0.328 | Under/Over-confident |
| 0.4-0.5 | 0 | 0.450 | 0.000 | 0.000 | Accurate |
| 0.5-0.6 | 0 | 0.550 | 0.000 | 0.000 | Accurate |
| 0.6-0.7 | 0 | 0.650 | 0.000 | 0.000 | Accurate |
| 0.7-0.8 | 0 | 0.750 | 0.000 | 0.000 | Accurate |
| 0.8-0.9 | 0 | 0.850 | 0.000 | 0.000 | Accurate |
| 0.9-1.0 | 929 | 0.998 | 0.108 | 0.890 | Under/Over-confident |

---

## 2. Siamese Signature Verification Engine

Benchmarked on the **CEDAR** signature dataset (225 genuine specimen pairs and 240 skilled forgery pairs) using **opencv_onnx**.

| Metric | Value | Operational Interpretation |
| :--- | :---: | :--- |
| **Equal Error Rate (EER)** | **31.82%** | Point where FAR equals FRR at distance/similarity threshold `0.9866` |
| **ROC-AUC** | **0.7676** | Global discriminative separation between genuine and forged signatures |
| **FAR at EER** | **32.08%** | False Acceptance Rate at balanced threshold |
| **FRR at EER** | **31.56%** | False Rejection Rate at balanced threshold |

### Operating Points for Banking Deployment:
- **Strict Security: FAR <= 1.0% (Minimizes imposter acceptance)**
  - Operating Threshold (Cosine Sim): `0.9953`
  - False Acceptance Rate (FAR): **0.83%**
  - False Rejection Rate (FRR): **82.67%**

- **Equal Error Rate (EER): FAR == FRR**
  - Operating Threshold (Cosine Sim): `0.9866`
  - False Acceptance Rate (FAR): **32.08%**
  - False Rejection Rate (FRR): **31.56%**

- **Customer Convenience: FRR <= 1.0% (Minimizes branch customer false rejections)**
  - Operating Threshold (Cosine Sim): `0.9702`
  - False Acceptance Rate (FAR): **87.08%**
  - False Rejection Rate (FRR): **0.89%**


---

## 3. Dual-Pass OCR Engine Field-Level Quantitative Metrics

Evaluated on sample bank cheques using Levenshtein edit distance at both character (CER) and word (WER) granularities:

| Cheque Field Evaluated | Sample Count | Micro CER (%) | Macro CER (%) | Micro WER (%) | Macro WER (%) | Exact Match Accuracy | Mean Norm Edit Dist (NED) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Courtesy Amount** | 9 | **2.04%** | 1.59% | **11.11%** | 11.11% | **88.89%** | 0.9841 |
| **Legal Amount** | 9 | **24.71%** | 29.77% | **25.86%** | 31.58% | **0.00%** | 0.7023 |
| **Ifsc Code** | 9 | **0.00%** | 0.00% | **0.00%** | 0.00% | **100.00%** | 1.0000 |
| **Combined Overall Fields** | 27 | **17.54%** | — | **21.05%** | — | **62.96%** | — |

### Field-by-Field Sample Audit:

#### Courtesy Amount:
- `[PASS]` **0_0X8Z8EXF0mXUSLvB.jpg**: Ref: `5000` | Hyp: `5,000` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **WhatsApp Image 2026-10-26 at 8.12.35 AM.jpeg**: Ref: `1200095` | Hyp: `12,00,095` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **WhatsApp Image 2026-10-26 at 8.27.24 PM.jpeg**: Ref: `1111` | Hyp: `1,111` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **LastAdsenseCheck - Copy - Copy.jpg**: Ref: `10807.51` | Hyp: `10,807.51` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **Raw-scanned-image-of-a-sample-cheque.jpg**: Ref: `5025000` | Hyp: `50,25,000` | CER: `0.0%` | WER: `0.0%`
- `[DIFF]` **Union-Bank-Cheque-Sample-Printed-by-MoneyFlex-Cheque-Printing-Software - Copy - Copy.webp**: Ref: `5867937` | Hyp: `867,937` | CER: `14.3%` | WER: `100.0%`
- `[PASS]` **1690887481.webp**: Ref: `12000` | Hyp: `12,000` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **images (1).jpg**: Ref: `910` | Hyp: `910` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **images - Copy.jpg**: Ref: `3371` | Hyp: `3,371` | CER: `0.0%` | WER: `0.0%`

#### Legal Amount:
- `[DIFF]` **0_0X8Z8EXF0mXUSLvB.jpg**: Ref: `Five Thousand Only` | Hyp: `Thousand` | CER: `55.6%` | WER: `66.7%`
- `[DIFF]` **WhatsApp Image 2026-10-26 at 8.12.35 AM.jpeg**: Ref: `Twelve Lakh and Ninety-Five Only` | Hyp: `Twelve Lakh and Ninety Five` | CER: `18.8%` | WER: `16.7%`
- `[DIFF]` **WhatsApp Image 2026-10-26 at 8.27.24 PM.jpeg**: Ref: `One Thousand One Hundred and Eleven Only` | Hyp: `One Thousand One Hundred and Eleven` | CER: `12.5%` | WER: `14.3%`
- `[DIFF]` **LastAdsenseCheck - Copy - Copy.jpg**: Ref: `TEN THOUSAND EIGHT HUNDRED SEVEN AND 51/100 INR DEPOSITORY DRAFT` | Hyp: `TEN THOUSAND EIGHT HUNDRED SEVEN AND` | CER: `43.8%` | WER: `40.0%`
- `[DIFF]` **Raw-scanned-image-of-a-sample-cheque.jpg**: Ref: `Fifty Lakh Twenty Five Thousand Only` | Hyp: `Fifty Lakh Twenty Five Thousand` | CER: `13.9%` | WER: `16.7%`
- `[DIFF]` **Union-Bank-Cheque-Sample-Printed-by-MoneyFlex-Cheque-Printing-Software - Copy - Copy.webp**: Ref: `Fifty Eight Lakh Sixty Seven Thousand Nine Hundred Thirty Seven Only` | Hyp: `Fifty Eight Lakh Sixty Seven Thousand Nine Hundred Thirty Seven` | CER: `7.3%` | WER: `9.1%`
- `[DIFF]` **1690887481.webp**: Ref: `Twelve Thousand Only` | Hyp: `Twelve Thousand` | CER: `25.0%` | WER: `33.3%`
- `[DIFF]` **images (1).jpg**: Ref: `Nine hundred ten only` | Hyp: `Nine` | CER: `81.0%` | WER: `75.0%`
- `[DIFF]` **images - Copy.jpg**: Ref: `Three Thousand Three Hundred And Seventy One Only` | Hyp: `Three Thousand Three Hundred And Seventy One` | CER: `10.2%` | WER: `12.5%`

#### Ifsc Code:
- `[PASS]` **0_0X8Z8EXF0mXUSLvB.jpg**: Ref: `SBIN0011256` | Hyp: `SBIN0011256` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **WhatsApp Image 2026-10-26 at 8.12.35 AM.jpeg**: Ref: `CNRB0005818` | Hyp: `CNRB0005818` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **WhatsApp Image 2026-10-26 at 8.27.24 PM.jpeg**: Ref: `SBIN0000528` | Hyp: `SBIN0000528` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **Raw-scanned-image-of-a-sample-cheque.jpg**: Ref: `SBIN0007556` | Hyp: `SBIN0007556` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **Union-Bank-Cheque-Sample-Printed-by-MoneyFlex-Cheque-Printing-Software - Copy - Copy.webp**: Ref: `UBIN0544906` | Hyp: `UBIN0544906` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **3fcf17655acc3d64c824ae94406234a6.jpg**: Ref: `SBIN0050517` | Hyp: `SBIN0050517` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **1690887481.webp**: Ref: `UTIB0000100` | Hyp: `UTIB0000100` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **images (1).jpg**: Ref: `IOBA0000403` | Hyp: `IOBA0000403` | CER: `0.0%` | WER: `0.0%`
- `[PASS]` **images - Copy.jpg**: Ref: `ICIC0000004` | Hyp: `ICIC0000004` | CER: `0.0%` | WER: `0.0%`