from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from datetime import datetime, timedelta

from ..models.database import get_db
from ..models.cheque import AuditLog
from ..models.schemas import AuditLog as AuditLogSchema
from ..utils.auth import require_role, ROLE_AUDITOR, ROLE_SUPERVISOR

router = APIRouter(prefix="/api/audit-logs", tags=["audit"])

@router.get("/", response_model=List[AuditLogSchema])
async def get_audit_logs(
    skip: int = 0,
    limit: int = 100,
    user: Dict[str, Any] = Depends(require_role(ROLE_AUDITOR, ROLE_SUPERVISOR)),
    db: Session = Depends(get_db)
):
    """Get audit logs (Restricted to Auditor and Supervisor roles)"""
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).offset(skip).limit(limit).all()
    return logs

@router.get("/recent")
async def get_recent_logs(
    hours: int = 24,
    user: Dict[str, Any] = Depends(require_role(ROLE_AUDITOR, ROLE_SUPERVISOR)),
    db: Session = Depends(get_db)
):
    """Get audit logs from the last N hours (Restricted to Auditor and Supervisor roles)"""
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    logs = db.query(AuditLog).filter(
        AuditLog.timestamp >= cutoff_time
    ).order_by(AuditLog.timestamp.desc()).all()
    return logs

@router.get("/verify-chain")
async def verify_audit_hash_chain(
    user: Dict[str, Any] = Depends(require_role(ROLE_AUDITOR)),
    db: Session = Depends(get_db)
):
    """
    Cryptographic Audit Trail Integrity Verification (IT Act 2000 compliant).
    Recalculates the SHA-256 hash chain from genesis root to detect any tampering.
    Strictly restricted to Auditor role.
    """
    from ..services.audit_chain_service import AuditChainService
    return AuditChainService.verify_chain_integrity(db)

