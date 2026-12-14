"""Audit logging service for security and administrative accountability."""

import json
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.models import AuditLog


def log_audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_id: Optional[int] = None,
    college_id: Optional[int] = None,
    details: Optional[dict[str, Any] | str] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Persist an immutable audit log entry."""
    serialized_details = (
        json.dumps(details, default=str) if isinstance(details, dict) else details
    )
    entry = AuditLog(
        college_id=college_id,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=serialized_details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
