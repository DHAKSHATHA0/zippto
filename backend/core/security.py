"""Argon2id password hashing, JWT token lifecycle, and login rate limiting."""

import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Dict

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from backend.core.config import get_settings
from backend.core.exceptions import AuthenticationError, RateLimitError

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)
JWT_ALGORITHM = "HS256"


def hash_password(plain_password: str) -> str:
    """Hash password using Argon2id."""
    return _ph.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify password against Argon2id hash."""
    try:
        return _ph.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_access_token(user_id: str, email: str, expires_minutes: int = None) -> Dict:
    """Create a signed JWT access token with unique jti and expiration."""
    settings = get_settings()
    ttl = expires_minutes if expires_minutes is not None else settings.token_expiry_minutes
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl)
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "email": email,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.auth_secret_key, algorithm=JWT_ALGORITHM)
    return {"access_token": token, "jti": jti, "expires_at": exp}


def decode_access_token(token: str) -> Dict:
    """Decode and validate JWT signature and expiration."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.auth_secret_key, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc


class LoginRateLimiter:
    """Sliding-window in-memory rate limiter for login attempts."""

    def __init__(self, max_attempts: int = 10, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: Dict[str, deque] = defaultdict(deque)

    def check_and_record(self, key: str) -> None:
        now = time.monotonic()
        q = self._attempts[key]
        while q and (now - q[0]) > self.window_seconds:
            q.popleft()
        if len(q) >= self.max_attempts:
            raise RateLimitError("Too many login attempts. Please wait before retrying.")
        q.append(now)

    def reset(self, key: str) -> None:
        self._attempts.pop(key, None)


login_rate_limiter = LoginRateLimiter()
