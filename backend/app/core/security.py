"""JWT issuance + verification (RS256)."""

from __future__ import annotations

import uuid as _uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from jose import JWTError, jwt

from app.config import settings

_key_cache: dict[str, str] = {}


class TokenError(Exception):
    pass


def _read_key(path: str) -> str:
    if path not in _key_cache:
        p = Path(path)
        if not p.exists():
            raise TokenError(f"key not found: {path}")
        _key_cache[path] = p.read_text()
    return _key_cache[path]


def create_access_token(employee_id: int, role: str) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(employee_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_access_expire_minutes)).timestamp()),
    }
    return jwt.encode(
        payload,
        _read_key(settings.jwt_private_key_path),
        algorithm=settings.jwt_algorithm,
    )


def create_refresh_token(employee_id: int, family_id: str | None = None) -> tuple[str, str, str]:
    """Return (token_str, jti, family_id)."""
    jti = str(_uuid.uuid4())
    fid = family_id or str(_uuid.uuid4())
    now = datetime.now(UTC)
    payload = {
        "sub": str(employee_id),
        "jti": jti,
        "fid": fid,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.jwt_refresh_expire_days)).timestamp()),
    }
    token = jwt.encode(
        payload,
        _read_key(settings.jwt_private_key_path),
        algorithm=settings.jwt_algorithm,
    )
    return token, jti, fid


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            _read_key(settings.jwt_public_key_path),
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise TokenError(str(exc)) from exc
