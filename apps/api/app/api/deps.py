from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_token, utcnow
from app.models.core import ApiKey, Membership, Session, User, Workspace


@dataclass
class AuthContext:
    user: User
    workspace: Workspace
    membership: Membership
    auth_type: str  # session|api_key
    csrf_token: str | None = None


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
    authorization: str | None = Header(default=None),
) -> tuple[User, str, str | None]:
    settings = get_settings()
    # API key auth
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if token:
            token_hash = hash_token(token)
            res = await db.execute(
                select(ApiKey, User)
                .join(User, User.id == ApiKey.user_id)
                .where(ApiKey.key_hash == token_hash, ApiKey.revoked_at.is_(None))
            )
            row = res.first()
            if not row:
                raise HTTPException(status_code=401, detail="Invalid API key")
            api_key, user = row
            if api_key.expires_at and api_key.expires_at < utcnow():
                raise HTTPException(status_code=401, detail="API key expired")
            if not user.is_active:
                raise HTTPException(status_code=401, detail="User inactive")
            api_key.last_used_at = utcnow()
            request.state.api_key = api_key
            request.state.auth_type = "api_key"
            return user, "api_key", None

    # Session cookie auth
    cookie_token: str | None = request.cookies.get(settings.session_cookie_name)
    if not cookie_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    token_hash = hash_token(cookie_token)
    res2 = await db.execute(
        select(Session, User)
        .join(User, User.id == Session.user_id)
        .where(Session.token_hash == token_hash, Session.revoked_at.is_(None))
    )
    row2 = res2.first()
    if not row2:
        raise HTTPException(status_code=401, detail="Invalid session")
    session_obj, session_user = row2
    if session_obj.expires_at < utcnow():
        raise HTTPException(status_code=401, detail="Session expired")
    if not session_user.is_active:
        raise HTTPException(status_code=401, detail="User inactive")
    request.state.session = session_obj
    request.state.auth_type = "session"
    return session_user, "session", session_obj.csrf_token


async def get_workspace_membership(
    workspace_id: uuid.UUID,
    user: User,
    db: AsyncSession,
) -> Membership:
    res = await db.execute(
        select(Membership).where(
            Membership.workspace_id == workspace_id,
            Membership.user_id == user.id,
        )
    )
    membership = res.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=403, detail="Workspace access denied")
    return membership


def require_roles(*roles: str):
    async def dep(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if ctx.membership.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return ctx

    return dep


async def get_auth_context(
    request: Request,
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
) -> AuthContext:
    user, auth_type, csrf = user_auth
    # For API key auth, ensure key belongs to same workspace
    if auth_type == "api_key":
        api_key = getattr(request.state, "api_key", None)
        if api_key is None or api_key.workspace_id != workspace_id:
            raise HTTPException(status_code=403, detail="API key not valid for workspace")
    membership = await get_workspace_membership(workspace_id, user, db)
    res = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
    workspace = res.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return AuthContext(
        user=user, workspace=workspace, membership=membership, auth_type=auth_type, csrf_token=csrf
    )


async def require_csrf(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    # Only enforce for session-cookie auth on mutating requests.
    settings = get_settings()
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    # If API key used, CSRF not required.
    auth = request.headers.get("authorization")
    if auth and auth.lower().startswith("bearer "):
        return
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return
    header = request.headers.get("x-csrf-token")
    session = getattr(request.state, "session", None)
    if session is None:
        # resolve session so we can compare
        token_hash = hash_token(token)
        res = await db.execute(
            select(Session).where(Session.token_hash == token_hash, Session.revoked_at.is_(None))
        )
        session = res.scalar_one_or_none()
    if session is None or not header or not secrets_compare(session.csrf_token, header):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


def secrets_compare(a: str, b: str) -> bool:
    import hmac

    return hmac.compare_digest(a, b)
