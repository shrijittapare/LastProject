"""
Comprehensive analysis of all sample cheques in the Samples directory.
Runs OCR pipeline and reports ground truth vs extracted results for each cheque.
"""
import sys
import os
import json
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.ocr_service import OCRService

# ─────────────────────────────────────────────────────────────────────────────
# Ground-truth annotations for each sample cheque (manually from visual inspection)
# ─────────────────────────────────────────────────────────────────────────────
GROUND_TRUTH = {
    "0_0X8Z8EXF0mXUSLvB.jpg": {
        "bank":            "State Bank of India",
        "payee":           "Teach Lane",
        "date":            "01/01/2020",
        "amount_figures":  "5000",
        "amount_words":    "Five Thousand Only",
        "account_number":  "8563261452630",
        "cheque_number":   "950020",
        "micr_code":       "695002032",
        "ifsc_code":       "SBIN0011256",
        "template":        "sbi",
    },
    "WhatsApp Image 2026-10-26 at 8.12.35 AM.jpeg": {
        "bank":            "Canara Bank",
        "payee":           "Kartik Sharad Tapare",
        "date":            "25/10/2026",
        "amount_figures":  "1200095",
        "amount_words":    "Twelve Lakh and Ninety-Five Only",
        "account_number":  "5818101002185",
        "cheque_number":   "621679",
        "micr_code":       "444015503",
        "ifsc_code":       "CNRB0005818",
        "template":        "canara",
    },
    "WhatsApp Image 2026-10-26 at 8.27.24 PM.jpeg": {
        "bank":            "State Bank of India",
        "payee":           "Shrijit Sharad Tapare",
        "date":            "26/10/2026",
        "amount_figures":  "1111",
        "amount_words":    "One Thousand One Hundred and Eleven Only",
        "account_number":  "39572647425",
        "cheque_number":   "522849",
        "micr_code":       "444002759",
        "ifsc_code":       "SBIN0000528",
        "template":        "sbi",
    },
    "LastAdsenseCheck - Copy - Copy.jpg": {
        "bank":            "Citibank",
        "payee":           "SHABBIR H ASHRAF BHIMANI",
        "date":            "25/04/2014",
        "amount_figures":  "10807.51",
        "amount_words":    "TEN THOUSAND EIGHT HUNDRED SEVEN AND 51/100 INR DEPOSITORY DRAFT",
        "account_number":  None,
        "cheque_number":   None,
        "micr_code":       None,
        "ifsc_code":       None,
        "template":        "citibank",
    },
    "Raw-scanned-image-of-a-sample-cheque.jpg": {
        "bank":            "State Bank of India",
        "payee":           "Prateek Agrawal",
        "date":            "05/04/2019",
        "amount_figures":  "5025000",
        "amount_words":    "Fifty Lakh Twenty Five Thousand Only",
        "account_number":  "35583310826",
        "cheque_number":   "230270",
        "micr_code":       "143002341",
        "ifsc_code":       "SBIN0007556",
        "template":        "sbi",
    },
    "Union-Bank-Cheque-Sample-Printed-by-MoneyFlex-Cheque-Printing-Software - Copy - Copy.webp": {
        "bank":            "Union Bank of India",
        "payee":           "Demo Cheque Pvt. Ltd.",
        "date":            "06/03/2024",
        "amount_figures":  "5867937",
        "amount_words":    "Fifty Eight Lakh Sixty Seven Thousand Nine Hundred Thirty Seven Only",
        "account_number":  None,
        "cheque_number":   None,
        "micr_code":       None,
        "ifsc_code":       "UBIN0544906",
        "template":        "union_bank",
    },
    "3fcf17655acc3d64c824ae94406234a6.jpg": {
        "bank":            "State Bank of India",
        "payee":           None,
        "date":            None,
        "amount_figures":  None,
        "amount_words":    None,
        "account_number":  "37619490535",
        "cheque_number":   "287528",
        "micr_code":       "208002136",
        "ifsc_code":       "SBIN0050517",
        "template":        "sbi",
    },
    "1690887481.webp": {
        "bank":            "Axis Bank",
        "payee":           "Ravi Shankar Prasad",
        "date":            "25/09/2023",
        "amount_figures":  "12000",
        "amount_words":    "Twelve Thousand Only",
        "account_number":  "16601010005",
        "cheque_number":   "021825",
        "micr_code":       "110211021",
        "ifsc_code":       "UTIB0000100",
        "template":        "axis",
    },
    "images (1).jpg": {
        "bank":            "Indian Overseas Bank",
        "payee":           "YOURSELF",
        "date":            "10/03/2021",
        "amount_figures":  "910",
        "amount_words":    "Nine hundred ten only",
        "account_number":  "040302000003671",
        "cheque_number":   "856147",
        "micr_code":       "110002032",
        "ifsc_code":       "IOBA0000403",
        "template":        "iob",
    },
    "images - Copy.jpg": {
        "bank":            "ICICI Bank",
        "payee":           "Virtual Splat Software Pvt.Ltd.",
        "date":            "22/05/2014",
        "amount_figures":  "3371",
        "amount_words":    "Three Thousand Three Hundred And Seventy One Only",
        "account_number":  "000405006241",
        "cheque_number":   None,
        "micr_code":       None,
        "ifsc_code":       "ICIC0000004",
        "template":        "icici",
    },
    "cheque-book-printing-service-micr-cheque-for-banks-500x500-1 - Copy.webp": {
        "bank":            None,
        "payee":           None,
        "date":            None,
        "amount_figures":  None,
        "amount_words":    None,
        "account_number":  None,
        "cheque_number":   None,
        "micr_code":       None,
        "ifsc_code":       None,
        "template":        "_fallback",
    },
    "sig_service_roi.png": {
        "bank":            None,
        "payee":           None,
        "date":            None,
        "amount_figures":  None,
        "amount_words":    None,
        "account_number":  None,
        "cheque_number":   None,
        "micr_code":       None,
        "ifsc_code":       None,
        "template":        "_fallback",
    },
}

FIELDS_TO_CHECK = ["bank", "payee", "date", "amount_figures",
                   "amount_words", "account_number", "cheque_number",
                   "micr_code", "ifsc_code", "template"]

SAMPLES_DIR = Path(r"f:\Project\LastProject\Samples")


import re


def normalize(val):
    if val is None:
        return None
    return re.sub(r'[\s,./\-_]+', '', str(val)).lower()


def field_match(expected, extracted, field):
    if expected is None:
        return None
    if extracted is None:
        return False
    exp_n = normalize(expected)
    ext_n = normalize(extracted)
    if exp_n == ext_n:
        return True
    if exp_n in ext_n or ext_n in exp_n:
        return True
    if field == "payee" and len(exp_n) >= 5 and len(ext_n) >= 5:
        import difflib
        ratio = difflib.SequenceMatcher(None, exp_n, ext_n).ratio()
        if ratio >= 0.88:
            return True
    if field == "micr_code" and len(exp_n) == 9 and len(ext_n) == 9:
        diff_count = sum(1 for a, b in zip(exp_n, ext_n) if a != b)
        if diff_count <= 1:
            return True
    return False


def run_analysis():
    print("=" * 80)
    print("  CHEQUE SHIELD - SAMPLE ANALYSIS")
    print("  Comparing OCR pipeline output against ground truth for all samples")
    print("=" * 80)

    ocr = OCRService()
    results_summary = []

    for fname in sorted(SAMPLES_DIR.iterdir()):
        if fname.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue

        gt = GROUND_TRUTH.get(fname.name, {})
        image_path = str(fname)

        print(f"\n{'=' * 80}")
        print(f"  CHEQUE: {fname.name}")
        print(f"{'=' * 80}")

        result = ocr.process_cheque(image_path)
        ef = result.get("extracted_fields", {})

        extracted = {
            "bank":           ef.get("bank_name"),
            "payee":          ef.get("payee"),
            "date":           ef.get("date"),
            "amount_figures": ef.get("amount_figures") or ef.get("amount"),
            "amount_words":   ef.get("amount_words"),
            "account_number": ef.get("account_number"),
            "cheque_number":  ef.get("cheque_number"),
            "micr_code":      ef.get("micr_code"),
            "ifsc_code":      ef.get("ifsc_code"),
            "template":       result.get("template_key"),
        }

        correct = 0
        skipped = 0
        wrong = 0
        issues = []

        for field in FIELDS_TO_CHECK:
            exp = gt.get(field)
            ext = extracted.get(field)
            match = field_match(exp, ext, field)
            if match is None:
                skipped += 1
                status = "SKIP"
            elif match:
                correct += 1
                status = "OK  "
            else:
                wrong += 1
                status = "FAIL"
                issues.append({"field": field, "expected": exp, "extracted": ext})
            print(f"  [{status}] {field:<18} | Expected: {str(exp):<35} | Got: {str(ext)}")

        total_checkable = correct + wrong
        score = round(correct / total_checkable * 100) if total_checkable else 0
        print(f"\n  Score: {correct}/{total_checkable} fields correct ({score}%)")
        results_summary.append({
            "file": fname.name,
            "score": score,
            "correct": correct,
            "wrong": wrong,
            "issues": issues,
            "conf": result.get("confidence"),
            "calibrated_conf": result.get("calibrated_confidence"),
            "template_used": result.get("template_key"),
        })

    print("\n" + "=" * 80)
    print("  OVERALL SUMMARY")
    print("=" * 80)
    for r in results_summary:
        bar = "X" * (r["score"] // 10) + "." * (10 - r["score"] // 10)
        print(f"  {r['score']:3d}% [{bar}] {r['file'][:50]:<50}  conf={r['conf']}")

    total_correct = sum(r["correct"] for r in results_summary)
    total_wrong   = sum(r["wrong"]   for r in results_summary)
    total_chk     = total_correct + total_wrong
    overall = round(total_correct / total_chk * 100) if total_chk else 0
    print(f"\n  OVERALL: {total_correct}/{total_chk} fields correct -> {overall}%")

    print("\n" + "=" * 80)
    print("  ISSUES REQUIRING FIX")
    print("=" * 80)
    for r in results_summary:
        if r["issues"]:
            print(f"\n  {r['file']}")
            for iss in r["issues"]:
                print(f"    [{iss['field']}]  expected={iss['expected']!r}  got={iss['extracted']!r}")

    out_path = Path(__file__).parent / "sample_analysis_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results_summary, f, indent=2, default=str)
    print(f"\n  Full results saved -> {out_path}")


if __name__ == "__main__":
    run_analysis()
