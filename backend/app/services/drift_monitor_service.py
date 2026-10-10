"""
Model Drift Monitoring Service
================================
Research Component — ChequeShield CTS-2010

Tracks auditor manual override decisions vs. automatic ML model decisions.
Computes weekly precision, recall, and override rate to detect when the
XGBoost + rule-engine scoring is drifting from real ground-truth labels.

Academic Motivation:
  Static ML models degrade in fraud detection because fraudsters adapt.
  This service implements a lightweight feedback loop that:
    1. Logs each (model_decision, auditor_decision) pair.
    2. Computes precision/recall from the feedback table weekly.
    3. Raises a drift alert when override rate > DRIFT_ALERT_THRESHOLD.
    4. Exposes metrics via a research-grade REST endpoint.

The feedback table serves as a ground-truth corpus for periodic XGBoost
retraining without requiring a separate labeling pipeline.

Reference:
  Gama et al. (2014), "A Survey on Concept Drift Adaptation", ACM CSUR.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Drift alert threshold: if more than 15% of auditor decisions disagree with
# the model in the past 7 days, trigger a drift warning.
DRIFT_ALERT_THRESHOLD = 0.15

# Confusion matrix labels: model treats >= 40 as fraud (flag/reject)
FRAUD_SCORE_MEDIUM_THRESHOLD = 40.0
FRAUD_SCORE_HIGH_THRESHOLD = 70.0


def _model_label(fraud_score: Optional[float], model_decision: str) -> str:
    """Map fraud_score / model decision to binary label: 'fraud' or 'legitimate'."""
    if model_decision in ("reject", "flag"):
        return "fraud"
    return "legitimate"


def _auditor_label(auditor_decision: str) -> str:
    """Map auditor decision to binary label."""
    if auditor_decision in ("reject", "flag"):
        return "fraud"
    return "legitimate"


class DriftMonitorService:
    """
    Lightweight model performance and drift detection service.
    Works entirely from the existing AuditLog and FraudAnalysis tables
    — no additional infrastructure required.
    """

    @classmethod
    def record_feedback(
        cls,
        db: Session,
        cheque_id: int,
        model_decision: str,
        model_score: float,
        auditor_decision: str,
        auditor_id: str,
    ) -> None:
        """
        Called from the review-decision endpoint after a manual override.
        Writes one row into the ModelFeedback table.
        """
        try:
            from ..models.cheque import ModelFeedback
            agreed = (_model_label(model_score, model_decision) ==
                      _auditor_label(auditor_decision))
            row = ModelFeedback(
                cheque_id=cheque_id,
                model_decision=model_decision,
                model_score=round(float(model_score), 2),
                auditor_decision=auditor_decision,
                auditor_id=auditor_id,
                agreed=agreed,
                recorded_at=datetime.utcnow()
            )
            db.add(row)
            db.commit()
            if not agreed:
                logger.warning(
                    f"[DriftMonitor] Override on cheque #{cheque_id}: "
                    f"model={model_decision} (score={model_score:.1f}) → "
                    f"auditor={auditor_decision} (by {auditor_id})"
                )
        except Exception as e:
            logger.error(f"[DriftMonitor] Failed to record feedback: {e}")

    @classmethod
    def compute_metrics(cls, db: Session, days: int = 7) -> Dict[str, Any]:
        """
        Compute precision, recall, F1, and override rate from the last N days
        of auditor feedback.

        Returns a structured metrics dict suitable for the research dashboard.
        """
        try:
            from ..models.cheque import ModelFeedback
            cutoff = datetime.utcnow() - timedelta(days=days)
            rows = db.query(ModelFeedback).filter(
                ModelFeedback.recorded_at >= cutoff
            ).all()

            if not rows:
                return {
                    "period_days": days,
                    "total_reviewed": 0,
                    "override_count": 0,
                    "override_rate": 0.0,
                    "precision": None,
                    "recall": None,
                    "f1_score": None,
                    "drift_alert": False,
                    "drift_message": "Insufficient feedback data — no overrides recorded in window",
                    "computed_at": datetime.utcnow().isoformat()
                }

            total = len(rows)
            overrides = sum(1 for r in rows if not r.agreed)
            override_rate = round(overrides / total, 4) if total > 0 else 0.0

            # Confusion matrix from binary labels
            tp = fp = tn = fn = 0
            for r in rows:
                ml = _model_label(r.model_score, r.model_decision)
                al = _auditor_label(r.auditor_decision)
                if ml == "fraud" and al == "fraud":
                    tp += 1
                elif ml == "fraud" and al == "legitimate":
                    fp += 1
                elif ml == "legitimate" and al == "legitimate":
                    tn += 1
                else:
                    fn += 1

            precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
            recall    = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
            f1 = None
            if precision is not None and recall is not None and (precision + recall) > 0:
                f1 = round(2 * precision * recall / (precision + recall), 4)

            drift_alert = override_rate > DRIFT_ALERT_THRESHOLD
            drift_msg = (
                f"DRIFT ALERT: {overrides}/{total} decisions overridden "
                f"({override_rate*100:.1f}%) in last {days} days. "
                "Consider retraining XGBoost scorer."
            ) if drift_alert else (
                f"Model stable: override rate {override_rate*100:.1f}% is below threshold "
                f"({DRIFT_ALERT_THRESHOLD*100:.0f}%)"
            )

            return {
                "period_days": days,
                "total_reviewed": total,
                "override_count": overrides,
                "override_rate": override_rate,
                "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
                "precision": precision,
                "recall": recall,
                "f1_score": f1,
                "drift_alert": drift_alert,
                "drift_message": drift_msg,
                "computed_at": datetime.utcnow().isoformat()
            }
        except Exception as e:
            logger.error(f"[DriftMonitor] compute_metrics failed: {e}")
            return {
                "period_days": days,
                "error": str(e),
                "drift_alert": False,
                "computed_at": datetime.utcnow().isoformat()
            }

    @classmethod
    def get_feedback_log(
        cls,
        db: Session,
        days: int = 30,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Return recent model feedback rows for the research dashboard."""
        try:
            from ..models.cheque import ModelFeedback
            cutoff = datetime.utcnow() - timedelta(days=days)
            rows = db.query(ModelFeedback).filter(
                ModelFeedback.recorded_at >= cutoff
            ).order_by(ModelFeedback.recorded_at.desc()).limit(limit).all()

            return [
                {
                    "id": r.id,
                    "cheque_id": r.cheque_id,
                    "model_decision": r.model_decision,
                    "model_score": r.model_score,
                    "auditor_decision": r.auditor_decision,
                    "auditor_id": r.auditor_id,
                    "agreed": r.agreed,
                    "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None
                }
                for r in rows
            ]
        except Exception as e:
            logger.error(f"[DriftMonitor] get_feedback_log failed: {e}")
            return []
