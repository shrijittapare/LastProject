"""
CLI Entry Point for Quantitative Evaluation Suite.
Usage:
    python run_quantitative_evaluation.py --all
    python run_quantitative_evaluation.py --xgboost
    python run_quantitative_evaluation.py --siamese
    python run_quantitative_evaluation.py --ocr
"""

import sys
import os
import argparse
from pathlib import Path

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Ensure utf-8 output encoding
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from research.quantitative_evaluation import (
    evaluate_xgboost_fraud,
    evaluate_siamese_signature,
    evaluate_ocr_engine,
    run_full_quantitative_benchmark,
)


def main():
    parser = argparse.ArgumentParser(description="ChequeShield Quantitative ML Evaluation Suite")
    parser.add_argument("--all", action="store_true", help="Run full benchmark across all components")
    parser.add_argument("--xgboost", action="store_true", help="Run XGBoost Fraud Classifier evaluation (ROC/PR-AUC, Confusion Matrix, Brier, Calibration)")
    parser.add_argument("--siamese", action="store_true", help="Run Siamese Signature Verification evaluation (FAR, FRR, EER)")
    parser.add_argument("--ocr", action="store_true", help="Run OCR Engine evaluation (CER and WER on Courtesy, Legal, and IFSC)")
    parser.add_argument("--save-md", action="store_true", default=True, help="Save evaluation report to markdown file")

    args = parser.parse_args()

    # If no flags passed, default to --all
    if not (args.all or args.xgboost or args.siamese or args.ocr):
        args.all = True

    if args.all:
        run_full_quantitative_benchmark(save_markdown=args.save_md)
    else:
        if args.xgboost:
            print("\n" + "=" * 80)
            print("  XGBOOST FRAUD CLASSIFICATION EVALUATION")
            print("=" * 80)
            res = evaluate_xgboost_fraud()
            sc = res["scenarios"]["realistic_cts_traffic"]
            print(f"ROC-AUC (1% Traffic): {sc['roc_auc']}")
            print(f"PR-AUC  (1% Traffic): {sc['pr_auc']}")
            print(f"Brier Score:          {res['calibration']['brier_score']}")
            print(f"Expected Calib Error: {res['calibration']['expected_calibration_error_ece']}")
            print("\nConfusion Matrix at Fixed Operating Thresholds:")
            for op in res["operating_thresholds"]:
                print(f"  [{op['threshold']:.2f}] {op['name']:<35} Recall: {op['recall_sensitivity']*100:.2f}% | FNR: {op['false_negative_rate_fnr']*100:.2f}% | Prec: {op['precision']*100:.2f}% | FPR: {op['false_positive_rate_fpr']*100:.2f}% | Loss: {op['bank_relative_risk_loss']}")

        if args.siamese:
            print("\n" + "=" * 80)
            print("  SIAMESE SIGNATURE VERIFICATION EVALUATION")
            print("=" * 80)
            res = evaluate_siamese_signature()
            m = res["metrics"]
            print(f"Backend Engine:    {res['engine_backend']}")
            print(f"Equal Error Rate:  {m['eer_percent']}% (Threshold: {m['eer_optimal_threshold']})")
            print(f"ROC-AUC:           {m['roc_auc']}")
            print(f"FAR @ EER:         {m['far_at_eer']*100:.2f}% | FRR @ EER: {m['frr_at_eer']*100:.2f}%")
            print("\nOperating Points:")
            for k, op in m["operating_points"].items():
                print(f"  {op['description']:<60} Thresh: {op['threshold']:<7} FAR: {op['far']*100:.2f}% | FRR: {op['frr']*100:.2f}%")

        if args.ocr:
            print("\n" + "=" * 80)
            print("  OCR ENGINE QUANTITATIVE EVALUATION (CER & WER)")
            print("=" * 80)
            res = evaluate_ocr_engine()
            for f_key, f_val in res["fields"].items():
                print(f"\n{f_key.upper()}:")
                print(f"  Micro CER: {f_val['micro_cer_percent']}% | Macro CER: {f_val['macro_cer_percent']}%")
                print(f"  Micro WER: {f_val['micro_wer_percent']}% | Macro WER: {f_val['macro_wer_percent']}%")
                print(f"  Exact Match Accuracy: {f_val['exact_match_accuracy_percent']}%")


if __name__ == "__main__":
    main()
