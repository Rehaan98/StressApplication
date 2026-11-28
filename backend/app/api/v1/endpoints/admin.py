"""
Admin Management Endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.audit_log import AuditLog
from backend.app.schemas.user import UserResponse, AdminUserUpdate
from backend.app.schemas.audit import AuditLogResponse
from backend.app.api.v1.deps import verify_admin
from backend.app.services.audit_service import AuditService
from backend.app.services.user_service import UserService

router = APIRouter()

@router.get("/users", response_model=List[UserResponse])
async def admin_list_users(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(verify_admin)
):
    return await UserService.list_all_users(db, skip, limit)


@router.patch("/users/{user_id}", response_model=UserResponse)
async def admin_update_user(
    user_id: str,
    updates: AdminUserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(verify_admin),
):
    target = await UserService.get_user_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    updated = await UserService.admin_update_user(db, target, updates, admin)
    await AuditService.record(
        "ADMIN_USER_UPDATED",
        user_id=admin.id,
        request=request,
        details={
            "target_user_id": updated.id,
            "target_email": updated.email,
            "changes": updates.model_dump(exclude_unset=True, exclude_none=True),
        },
    )
    return updated


@router.get("/audit-logs", response_model=List[AuditLogResponse])
async def admin_list_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    action: Optional[str] = Query(default=None, max_length=100),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(verify_admin),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    res = await db.execute(stmt)
    logs = list(res.scalars().all())

    user_ids = {log.user_id for log in logs if log.user_id}
    emails = {}
    if user_ids:
        user_res = await db.execute(select(User.id, User.email).where(User.id.in_(user_ids)))
        emails = {row[0]: row[1] for row in user_res.all()}

    return [
        AuditLogResponse(
            id=log.id,
            user_id=log.user_id,
            user_email=emails.get(log.user_id) if log.user_id else None,
            action=log.action,
            ip_address=log.ip_address,
            details=log.details,
            created_at=log.created_at,
        )
        for log in logs
    ]
