"""Auth API: Naver Works OAuth 2.0 SSO."""

import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy import update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.deps import get_current_user, get_naver_works
from app.core.ratelimit import limiter
from app.core.security import TokenError, create_access_token, create_refresh_token, decode_token
from app.database import get_db
from app.integrations.naver_works import NaverWorksClient, NaverWorksError
from app.models import AuditLog, Employee
from app.models.refresh_token import RefreshToken
from app.schemas.auth import MeOut, RefreshIn, TokenOut

router = APIRouter()


@router.get("/nw/login")
async def nw_login(
    next: str = "pwa",
    nw: NaverWorksClient = Depends(get_naver_works),
) -> RedirectResponse:
    """Redirect to Naver Works OAuth consent screen."""
    state = secrets.token_urlsafe(32)
    url = nw.authorize_url(state=state, scope="user.read")
    _secure = settings.app_env == "production"
    response = RedirectResponse(url, status_code=302)
    response.set_cookie("oauth_state", state, httponly=True, secure=_secure, samesite="lax", max_age=600)
    response.set_cookie(
        "oauth_next",
        next if next in ("pwa", "admin") else "pwa",
        httponly=True,
        secure=_secure,
        samesite="lax",
        max_age=600,
    )
    return response


@router.get("/nw/callback")
@limiter.limit("10/minute")
async def nw_callback(
    request: Request,
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> RedirectResponse:
    """Handle NW OAuth callback: exchange code → upsert employee → issue JWT."""
    expected_state = request.cookies.get("oauth_state")
    if not expected_state or expected_state != state:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid state")

    try:
        token_data = await nw.exchange_code(code)
        nw_user = await nw.get_user_by_token(token_data["access_token"])
    except NaverWorksError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"NW error: {exc}") from exc

    result = await db.execute(select(Employee).where(Employee.nw_user_id == nw_user.user_id))
    employee = result.scalar_one_or_none()

    if employee is None:
        employee = Employee(
            nw_user_id=nw_user.user_id,
            email=nw_user.email,
            name=nw_user.name,
            department=nw_user.department,
            role="user",
        )
        db.add(employee)
        await db.flush()
        event_type = "auth.employee_created"
    else:
        employee.email = nw_user.email
        employee.name = nw_user.name
        employee.department = nw_user.department
        event_type = "auth.login"

    db.add(AuditLog(
        actor_id=employee.id,
        actor_email=employee.email,
        event_type=event_type,
        target_type="employee",
        target_id=employee.id,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    ))

    access = create_access_token(employee.id, employee.role)
    refresh_str, jti, fid = create_refresh_token(employee.id)
    db.add(RefreshToken(
        jti=jti,
        family_id=fid,
        employee_id=employee.id,
        expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_expire_days),
    ))

    next_dest = request.cookies.get("oauth_next", "pwa")
    if next_dest == "admin":
        frontend_url = settings.admin_base_url
    else:
        frontend_url = settings.pwa_base_url

    response = RedirectResponse(
        f"{frontend_url}/auth/callback#access={access}&refresh={refresh_str}",
        status_code=302,
    )
    response.delete_cookie("oauth_state")
    response.delete_cookie("oauth_next")
    return response


@router.post("/refresh", response_model=TokenOut)
@limiter.limit("20/minute")
async def refresh_token(
    request: Request,
    body: RefreshIn,
    db: AsyncSession = Depends(get_db),
) -> TokenOut:
    """Issue a new access+refresh token pair from a valid refresh token."""
    try:
        claims = decode_token(body.refresh_token)
    except TokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    if claims.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong token type")

    jti = claims.get("jti")
    fid = claims.get("fid")
    if not jti or not fid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "legacy token — please log in again")

    row = await db.get(RefreshToken, jti)
    if row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token not found")
    if row.revoked_at is not None:
        # Replay attack detected — revoke entire family
        await db.execute(
            sa_update(RefreshToken)
            .where(RefreshToken.family_id == fid, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC), revoke_reason="replay")
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token reuse detected — please log in again")

    # Valid: revoke old token and issue new one in same family
    row.revoked_at = datetime.now(UTC)
    row.revoke_reason = "rotated"
    await db.flush()

    employee_id = int(claims["sub"])
    result = await db.execute(select(Employee).where(Employee.id == employee_id))
    employee = result.scalar_one_or_none()
    if employee is None or not employee.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user not found or inactive")

    new_refresh_str, new_jti, _ = create_refresh_token(employee.id, family_id=fid)
    db.add(RefreshToken(
        jti=new_jti,
        family_id=fid,
        employee_id=employee.id,
        expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_expire_days),
    ))

    return TokenOut(
        access_token=create_access_token(employee.id, employee.role),
        refresh_token=new_refresh_str,
    )


@router.get("/me", response_model=MeOut)
async def me(user: Employee = Depends(get_current_user)) -> MeOut:
    return MeOut(
        id=user.id,
        email=user.email,
        name=user.name,
        department=user.department or "",
        role=user.role,
        is_admin=user.is_admin,
    )
