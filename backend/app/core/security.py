import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext
from passlib.exc import UnknownHashError

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Base class of every token validation error (bad signature, expired, malformed).
# Replaces python-jose's JWTError (CVE-2026-85394, no fixed release).
JWTError = jwt.PyJWTError


# Stored for accounts that must never authenticate (e.g. ingested datasets).
# Not a valid bcrypt hash, so verify_password always rejects it.
UNUSABLE_PASSWORD_HASH = "!"


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except (UnknownHashError, ValueError):
        return False


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def _primary_role(roles: list[str]) -> str:
    for r in ("admin", "doctor", "national_admin"):
        if r in roles:
            return r
    return "user"


def create_access_token(user_id: str, roles: list[str] | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    _roles = roles or []
    payload = {
        "sub": user_id,
        "exp": expire,
        "type": "access",
        "roles": _roles,
        "role": _primary_role(_roles),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> tuple[str, str, datetime]:
    """Returns (token, jti, expires_at)."""
    jti = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    payload = {
        "sub": user_id,
        "jti": jti,
        "exp": expires_at,
        "type": "refresh",
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, expires_at


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def decode_token(token: str) -> dict:
    """Raises JWTError on invalid token."""
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )


def generate_pid() -> str:
    return "PID-" + secrets.token_hex(5).upper()
