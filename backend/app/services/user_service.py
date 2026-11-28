"""
User Management Business Logic Service
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from fastapi import HTTPException, status
from backend.app.models.user import User, UserRole
from backend.app.schemas.user import UserResponse, UserUpdate, AdminUserUpdate
from backend.app.core.security import verify_password, get_password_hash

class UserService:
    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: str) -> User:
        stmt = select(User).where(User.id == user_id)
        res = await db.execute(stmt)
        user = res.scalars().first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")
        return user

    @staticmethod
    async def list_all_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[User]:
        stmt = select(User).order_by(User.created_at.desc()).offset(skip).limit(limit)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    @staticmethod
    async def update_profile(db: AsyncSession, user: User, updates: UserUpdate) -> User:
        data = updates.model_dump(exclude_unset=True)

        # full_name is NOT NULL in the database. Treat an explicit null or a
        # blank value as "no change" instead of letting the ORM flush a
        # constraint violation. avatar_url remains nullable so it can still
        # be cleared explicitly.
        if "full_name" in data:
            full_name = data["full_name"]
            if full_name is None or not full_name.strip():
                data.pop("full_name")
            else:
                data["full_name"] = full_name.strip()

        if not data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid update fields provided.",
            )
        for field, value in data.items():
            setattr(user, field, value)
        await db.commit()
        await db.refresh(user)
        return user

    @staticmethod
    async def admin_update_user(
        db: AsyncSession,
        target: User,
        updates: AdminUserUpdate,
        acting_admin: User,
    ) -> User:
        data = updates.model_dump(exclude_unset=True, exclude_none=True)
        if not data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No update fields provided.",
            )

        new_role = data.get("role", target.role)
        new_active = data.get("is_active", target.is_active)

        # Never allow an admin to lock themselves out.
        if target.id == acting_admin.id and (
            new_role != UserRole.ADMIN.value or new_active is False
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own admin access or deactivate your own account.",
            )

        # Keep at least one active administrator in the system.
        losing_admin = (
            target.role == UserRole.ADMIN.value
            and target.is_active
            and (new_role != UserRole.ADMIN.value or new_active is False)
        )
        if losing_admin:
            active_admins = await db.scalar(
                select(func.count(User.id)).where(
                    User.role == UserRole.ADMIN.value,
                    User.is_active.is_(True),
                )
            )
            if (active_admins or 0) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="At least one active administrator is required.",
                )

        for field, value in data.items():
            setattr(target, field, value)
        await db.commit()
        await db.refresh(target)
        return target

    @staticmethod
    async def change_password(db: AsyncSession, user: User, current_password: str, new_password: str) -> None:
        if not verify_password(current_password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
        user.hashed_password = get_password_hash(new_password)
        await db.commit()
        await db.refresh(user)