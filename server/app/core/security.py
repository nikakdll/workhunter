import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

_BCRYPT_ROUNDS = 12


def hash_password(plain: str) -> str:
    """Хеш пароля (bcrypt без passlib — совместимо с bcrypt 4.x)."""
    pw = plain.encode("utf-8")
    if len(pw) > 72:
        pw = hashlib.sha256(pw).digest()
    salt = bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)
    return bcrypt.hashpw(pw, salt).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """Проверка: сначала как раньше (сырой UTF-8), затем SHA256 для длинных паролей."""
    if not hashed:
        return False
    try:
        h = hashed.encode("ascii")
    except UnicodeEncodeError:
        return False
    pw = plain.encode("utf-8")
    try:
        if bcrypt.checkpw(pw, h):
            return True
    except ValueError:
        pass
    try:
        return bcrypt.checkpw(hashlib.sha256(pw).digest(), h)
    except ValueError:
        return False


def create_access_token(subject: str, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = datetime.now(tz=UTC)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expire,
        "iat": now,
        "type": "access",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


def new_refresh_token_value() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
