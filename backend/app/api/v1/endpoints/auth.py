"""
Authentication API Endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.core.security import decode_token
from backend.app.models.user import User
from backend.app.schemas.user import (
    UserCreate,
    UserLogin,
    Token,
    UserResponse,
    RefreshTokenRequest,
)
from backend.app.services.auth_service import AuthService
from backend.app.services.audit_service import AuditService
from backend.app.services.user_service import UserService

router = APIRouter()
security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    token = credentials.credentials
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token or token expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: no user ID found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user = await UserService.get_user_by_id(db, user_id)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token: user no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )
    return user

@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserCreate, request: Request, db: AsyncSession = Depends(get_db)):
    token = await AuthService.register_user(db, user_in)
    await AuditService.record(
        "USER_REGISTERED",
        user_id=token.user.id,
        request=request,
        details={"email": token.user.email, "role": token.user.role},
    )
    return token

@router.post("/login", response_model=Token)
async def login(login_in: UserLogin, request: Request, db: AsyncSession = Depends(get_db)):
    try:
        token = await AuthService.authenticate_user(db, login_in)
    except HTTPException:
        await AuditService.record(
            "LOGIN_FAILED",
            request=request,
            details={"email": login_in.email},
        )
        raise
    await AuditService.record(
        "LOGIN_SUCCESS",
        user_id=token.user.id,
        request=request,
        details={"email": token.user.email, "role": token.user.role},
    )
    return token

@router.post("/refresh", response_model=Token)
async def refresh_access_token(
    body: RefreshTokenRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    try:
        token = await AuthService.refresh_tokens(db, body.refresh_token)
    except HTTPException:
        await AuditService.record("TOKEN_REFRESH_FAILED", request=request)
        raise
    await AuditService.record(
        "TOKEN_REFRESHED",
        user_id=token.user.id,
        request=request,
    )
    return token

@router.get("/me", response_model=UserResponse)
async def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user
