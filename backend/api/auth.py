"""Authentication endpoints under /api/v1/auth."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_current_user_and_token
from backend.database.connection import get_db
from backend.database.models import User
from backend.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from backend.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _user_dto(u: User) -> UserResponse:
    return UserResponse(
        user_id=u.user_id,
        email=u.email,
        full_name=u.full_name,
        is_active=u.is_active,
        created_at=u.created_at,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    user = AuthService.register(db, email=req.email, full_name=req.full_name, password=req.password)
    return _user_dto(user)


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    res = AuthService.login(db, email=req.email, password=req.password, rate_limit_key=f"{client_ip}:{req.email.lower()}")
    return TokenResponse(
        access_token=res["access_token"],
        expires_at=res["expires_at"],
        user=_user_dto(res["user"]),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(user_and_tok: tuple = Depends(get_current_user_and_token), db: Session = Depends(get_db)):
    user, payload = user_and_tok
    AuthService.logout(db, jti=payload["jti"], exp_ts=payload["exp"], user_id=user.user_id)
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return _user_dto(user)


@router.post("/change-password", status_code=status.HTTP_200_OK)
def change_password(req: ChangePasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    AuthService.change_password(db, user, req.current_password, req.new_password)
    return {"message": "Password updated successfully."}
