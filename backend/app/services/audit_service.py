"""
Audit logging service.

Writes security-relevant events (login, predictions, admin changes, data
ingestion) to the ``audit_logs`` table. Each record uses its own short-lived
session so an audit entry survives even when the request itself fails (for
example a rejected login) and never changes the outcome of the request.

Only metadata is stored here — never passwords, raw audio, transcripts, or
free-text answers.
"""

import logging
from typing import Any, Dict, Optional

from fastapi import Request

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.audit_log import AuditLog

logger = logging.getLogger("stress_ai.audit")


def _client_ip(request: Optional[Request]) -> Optional[str]:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    if request.client and request.client.host:
        return request.client.host[:45]
    return None


class AuditService:
    @staticmethod
    async def record(
        action: str,
        user_id: Optional[str] = None,
        request: Optional[Request] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Persist one audit entry. Never raises into the caller."""
        try:
            entry = AuditLog(
                user_id=user_id,
                action=action,
                ip_address=_client_ip(request),
                details=details or {},
            )
            async with AsyncSessionLocal() as session:
                session.add(entry)
                await session.commit()
        except Exception:  # pragma: no cover - audit must not break requests
            logger.exception("Failed to write audit log for action %s", action)
