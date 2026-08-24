from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta

from ..models.database import get_db
from ..models.cheque import AuditLog
from ..models.schemas import AuditLog as AuditLogSchema

router = APIRouter(prefix="/api/audit-logs", tags=["audit"])

@router.get("/", response_model=List[AuditLogSchema])
async def get_audit_logs(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get audit logs"""
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).offset(skip).limit(limit).all()
    return logs

@router.get("/recent")
async def get_recent_logs(
    hours: int = 24,
    db: Session = Depends(get_db)
):
    """Get audit logs from the last N hours"""
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    logs = db.query(AuditLog).filter(
        AuditLog.timestamp >= cutoff_time
    ).order_by(AuditLog.timestamp.desc()).all()
    return logs
