import hashlib
import json
from datetime import datetime
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from ..models.cheque import AuditHashChain as AuditHashChainModel

class AuditChainService:
    """
    Append-only SHA-256 Hash Chain for Tamper-Evident Audit Trails.
    Implements a cryptographically linked ledger for clearing house operations,
    satisfying legal integrity mandates (IT Act 2000 Section 65B).
    """

    GENESIS_HASH = hashlib.sha256(b"CHEQUESHIELD_CTS_GENESIS_ROOT").hexdigest()

    @classmethod
    def append_entry(
        cls,
        db: Session,
        action: str,
        user_id: str,
        details: Any,
        audit_log_id: Optional[int] = None
    ) -> AuditHashChainModel:
        """
        Calculates SHA-256(prev_hash + payload) and appends a new block to the chain.
        """
        # Fetch the most recent block
        last_block = db.query(AuditHashChainModel).order_by(AuditHashChainModel.id.desc()).first()
        prev_hash = last_block.block_hash if last_block else cls.GENESIS_HASH

        payload_dict = {
            "action": action,
            "user_id": user_id,
            "details": details if isinstance(details, (dict, list, str, int, float)) else str(details),
            "timestamp": datetime.utcnow().isoformat()
        }
        payload_str = json.dumps(payload_dict, sort_keys=True)

        # Compute block hash linking to previous block
        hasher = hashlib.sha256()
        hasher.update(prev_hash.encode('utf-8'))
        hasher.update(payload_str.encode('utf-8'))
        block_hash = hasher.hexdigest()

        chain_entry = AuditHashChainModel(
            audit_log_id=audit_log_id,
            block_hash=block_hash,
            prev_hash=prev_hash,
            payload=payload_str,
            created_at=datetime.utcnow()
        )
        db.add(chain_entry)
        db.commit()
        db.refresh(chain_entry)
        return chain_entry

    @classmethod
    def verify_chain_integrity(cls, db: Session) -> Dict[str, Any]:
        """
        Recalculates all hashes in the chain from genesis to tip.
        Detects any deleted records, inserted records, or mutated payloads.
        """
        entries = db.query(AuditHashChainModel).order_by(AuditHashChainModel.id.asc()).all()
        if not entries:
            return {"is_valid": True, "total_blocks": 0, "message": "Audit chain is empty"}

        expected_prev_hash = cls.GENESIS_HASH
        corrupted_blocks = []

        for idx, entry in enumerate(entries):
            # Check prev_hash pointer
            if entry.prev_hash != expected_prev_hash:
                corrupted_blocks.append({
                    "id": entry.id,
                    "index": idx,
                    "error": "Broken pointer: prev_hash does not match preceding block_hash",
                    "expected": expected_prev_hash,
                    "actual": entry.prev_hash
                })

            # Check block_hash computation
            hasher = hashlib.sha256()
            hasher.update(entry.prev_hash.encode('utf-8'))
            hasher.update(entry.payload.encode('utf-8'))
            computed_hash = hasher.hexdigest()

            if entry.block_hash != computed_hash:
                corrupted_blocks.append({
                    "id": entry.id,
                    "index": idx,
                    "error": "Data tampering detected: block_hash does not match payload",
                    "expected": computed_hash,
                    "actual": entry.block_hash
                })

            expected_prev_hash = entry.block_hash

        is_intact = len(corrupted_blocks) == 0
        return {
            "is_valid": is_intact,
            "total_blocks": len(entries),
            "latest_block_hash": entries[-1].block_hash if entries else None,
            "corrupted_blocks": corrupted_blocks,
            "message": "Audit hash chain is cryptographically intact" if is_intact else f"TAMPERING DETECTED in {len(corrupted_blocks)} block(s)"
        }
