import re
from typing import Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.cheque import PositivePay as PositivePayModel

class PositivePayService:
    """
    Simulates RBI Positive Pay System (PPS) Cross-Verification.
    Per RBI Mandate (RBI/2020-21/53):
    Issuers electronically pre-register key cheque details before issuance:
      - Account Number
      - Cheque Number
      - Payee Name
      - Amount in Figures
      - Cheque Date
    When presented at the clearing house, CTS cross-checks these 5 fields.
    """

    RBI_MANDATORY_THRESHOLD = 50000.0  # ₹50,000 and above per RBI guidelines

    @classmethod
    def register_cheque(
        cls,
        db: Session,
        account_number: str,
        cheque_number: str,
        registered_payee: str,
        registered_amount: float,
        registered_date: str
    ) -> PositivePayModel:
        """Register or update pre-issuance cheque details"""
        ac_clean = account_number.strip()
        ch_clean = cheque_number.strip().zfill(6)

        existing = db.query(PositivePayModel).filter(
            PositivePayModel.account_number == ac_clean,
            PositivePayModel.cheque_number == ch_clean
        ).first()

        if existing:
            existing.registered_payee = registered_payee.strip()
            existing.registered_amount = float(registered_amount)
            existing.registered_date = registered_date.strip()
            existing.registration_ts = datetime.utcnow()
            db.commit()
            db.refresh(existing)
            return existing

        record = PositivePayModel(
            account_number=ac_clean,
            cheque_number=ch_clean,
            registered_payee=registered_payee.strip(),
            registered_amount=float(registered_amount),
            registered_date=registered_date.strip(),
            registration_ts=datetime.utcnow()
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @classmethod
    def verify_presented_cheque(
        cls,
        db: Session,
        account_number: Optional[str],
        cheque_number: Optional[str],
        presented_payee: Optional[str],
        presented_amount: Optional[float],
        presented_date: Optional[str]
    ) -> Dict[str, Any]:
        """
        Cross-verify presented cheque against Positive Pay registry.
        Returns validation status, discrepancy details, and fraud penalty.
        """
        if not account_number or not cheque_number:
            return {
                "status": "skipped",
                "is_registered": False,
                "is_matched": True,
                "fraud_penalty": 0.0,
                "message": "Cheque or Account number missing; Positive Pay check bypassed"
            }

        ac_clean = account_number.strip()
        ch_clean = cheque_number.strip().zfill(6)

        record = db.query(PositivePayModel).filter(
            PositivePayModel.account_number == ac_clean,
            PositivePayModel.cheque_number == ch_clean
        ).first()

        if not record:
            # Check if amount requires mandatory Positive Pay
            is_high_value = bool(presented_amount and presented_amount >= cls.RBI_MANDATORY_THRESHOLD)
            penalty = 15.0 if is_high_value else 0.0
            warning_msg = (
                f"Cheque exceeds ₹{cls.RBI_MANDATORY_THRESHOLD:,.0f} but has NOT been pre-registered in Positive Pay"
                if is_high_value else "No Positive Pay pre-registration found for this cheque"
            )
            return {
                "status": "not_registered",
                "is_registered": False,
                "is_matched": not is_high_value,
                "fraud_penalty": penalty,
                "is_high_value": is_high_value,
                "message": warning_msg,
                "details": None
            }

        # Compare fields
        mismatches = []
        
        # 1. Amount match (allow +/- 0.50 for OCR rounding)
        if presented_amount is not None:
            if abs(float(presented_amount) - record.registered_amount) > 0.50:
                mismatches.append(f"Amount mismatch: Registered ₹{record.registered_amount:,.2f} vs Presented ₹{presented_amount:,.2f}")

        # 2. Payee match (fuzzy check)
        if presented_payee and record.registered_payee:
            norm_pres = re.sub(r'[^a-zA-Z0-9]', '', presented_payee.lower())
            norm_reg = re.sub(r'[^a-zA-Z0-9]', '', record.registered_payee.lower())
            
            # Simple token overlap or inclusion
            words_reg = set(re.findall(r'\w+', record.registered_payee.lower()))
            words_pres = set(re.findall(r'\w+', presented_payee.lower()))
            overlap = words_reg.intersection(words_pres)

            if norm_reg not in norm_pres and norm_pres not in norm_reg and len(overlap) == 0:
                mismatches.append(f"Payee mismatch: Registered '{record.registered_payee}' vs Presented '{presented_payee}'")

        # 3. Date check (string match or fuzzy)
        if presented_date and record.registered_date:
            clean_p = re.sub(r'[^\d]', '', presented_date)
            clean_r = re.sub(r'[^\d]', '', record.registered_date)
            if clean_p != clean_r and clean_r not in clean_p and clean_p not in clean_r:
                mismatches.append(f"Date discrepancy: Registered '{record.registered_date}' vs Presented '{presented_date}'")

        is_matched = len(mismatches) == 0
        fraud_penalty = 0.0 if is_matched else 45.0

        return {
            "status": "matched" if is_matched else "mismatch",
            "is_registered": True,
            "is_matched": is_matched,
            "fraud_penalty": fraud_penalty,
            "mismatches": mismatches,
            "registered_details": {
                "payee": record.registered_payee,
                "amount": record.registered_amount,
                "date": record.registered_date,
                "registration_ts": record.registration_ts.isoformat() if record.registration_ts else None
            },
            "message": "Positive Pay details verified successfully" if is_matched else f"POSITIVE PAY MISMATCH: {'; '.join(mismatches)}"
        }
