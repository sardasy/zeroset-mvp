"""FastAPI dependencies: authentication, authorization, integration clients."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenError, decode_token
from app.database import get_db
from app.integrations.naver_works import NaverWorksClient
from app.models import Employee

bearer_scheme = HTTPBearer(auto_error=False)

# Module-level singleton — token cache persists across requests
_nw_client: NaverWorksClient | None = None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Employee:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing token")
    try:
        claims = decode_token(credentials.credentials)
    except TokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    if claims.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong token type")

    employee_id = int(claims["sub"])
    result = await db.execute(select(Employee).where(Employee.id == employee_id))
    employee = result.scalar_one_or_none()
    if employee is None or not employee.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user not found or inactive")
    return employee


async def require_admin(user: Employee = Depends(get_current_user)) -> Employee:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin required")
    return user


def get_naver_works() -> NaverWorksClient:
    global _nw_client
    if _nw_client is None:
        _nw_client = NaverWorksClient()
    return _nw_client
