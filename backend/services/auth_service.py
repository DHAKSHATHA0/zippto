"""User registration, login, logout, profile, and password management."""

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.core.exceptions import AuthenticationError, ConflictError, ValidationError
from backend.core.security import (
    create_access_token,
    hash_password,
    login_rate_limiter,
    verify_password,
)
from backend.database.models import TokenBlocklist, User
from backend.database.repositories import TenantRepository


class AuthService:
    @staticmethod
    def register(db: Session, email: str, full_name: str, password: str) -> User:
        norm_email = email.lower().strip()
        if "@" not in norm_email or "." not in norm_email.split("@")[-1]:
            raise ValidationError("Invalid email address format.")
        if TenantRepository.get_user_by_email(db, norm_email) is not None:
            raise ConflictError("An account with this email already exists.")

        user = User(
            email=norm_email,
            full_name=full_name.strip(),
            password_hash=hash_password(password),
            is_active=True,
        )
        db.add(user)
        db.flush()
        TenantRepository.record_audit(
            db, action="USER_REGISTERED", actor_user_id=user.user_id, resource_id=user.user_id
        )
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def login(db: Session, email: str, password: str, rate_limit_key: str = None) -> dict:
        norm_email = email.lower().strip()
        rl_key = rate_limit_key or norm_email
        login_rate_limiter.check_and_record(rl_key)

        user = TenantRepository.get_user_by_email(db, norm_email)
        if user is None or not verify_password(password, user.password_hash):
            TenantRepository.record_audit(
                db, action="LOGIN_FAILED", metadata={"email": norm_email}
            )
            db.commit()
            raise AuthenticationError("Invalid email or password.")
        if not user.is_active:
            raise AuthenticationError("Account is inactive.")

        login_rate_limiter.reset(rl_key)
        tok = create_access_token(user_id=user.user_id, email=user.email)
        TenantRepository.record_audit(
            db, action="LOGIN_SUCCESS", actor_user_id=user.user_id, resource_id=user.user_id
        )
        db.commit()
        return {"user": user, **tok}

    @staticmethod
    def logout(db: Session, jti: str, exp_ts: int, user_id: str) -> None:
        if not TenantRepository.is_token_revoked(db, jti):
            db.add(
                TokenBlocklist(
                    jti=jti,
                    expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
                )
            )
        TenantRepository.record_audit(db, action="LOGOUT", actor_user_id=user_id, resource_id=user_id)
        db.commit()

    @staticmethod
    def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Current password is incorrect.")
        user.password_hash = hash_password(new_password)
        TenantRepository.record_audit(db, action="PASSWORD_CHANGED", actor_user_id=user.user_id, resource_id=user.user_id)
        db.commit()
