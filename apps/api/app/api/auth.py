from __future__ import annotations

import re
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_csrf
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    session_expiry,
    utcnow,
    verify_password,
)
from app.models.core import ApiKey, AuditLog, Invitation, Membership, Session, User, Workspace
from app.schemas.auth import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyOut,
    AuthResponse,
    LoginRequest,
    SetupRequest,
    UserOut,
    WorkspaceCreate,
    WorkspaceOut,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or f"ws-{uuid.uuid4().hex[:8]}"


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, name=user.name, is_superuser=user.is_superuser)


def _ws_out(ws: Workspace, role: str | None = None) -> WorkspaceOut:
    return WorkspaceOut(id=ws.id, name=ws.name, slug=ws.slug, role=role)


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        httponly=True,
        samesite="lax",
        secure=settings.app_env == "production",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")


async def _create_session(db: AsyncSession, user_id: uuid.UUID) -> tuple[str, Session]:
    settings = get_settings()
    token = generate_token(32)
    csrf = generate_token(24)
    session = Session(
        user_id=user_id,
        token_hash=hash_token(token),
        csrf_token=csrf,
        expires_at=session_expiry(settings.session_ttl_hours),
    )
    db.add(session)
    await db.flush()
    return token, session


async def _primary_workspace(
    db: AsyncSession, user_id: uuid.UUID
) -> tuple[Workspace, Membership] | None:
    res = await db.execute(
        select(Workspace, Membership)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == user_id)
        .order_by(Workspace.created_at.asc())
    )
    row = res.first()
    return (row[0], row[1]) if row else None


@router.get("/status")
async def auth_status(db: AsyncSession = Depends(get_db)) -> dict:
    count = (await db.execute(select(func.count()).select_from(User))).scalar_one()
    return {"setup_required": count == 0}


@router.post("/setup", response_model=AuthResponse)
async def setup(
    payload: SetupRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> AuthResponse:
    settings = get_settings()
    if not settings.first_run_setup_enabled:
        raise HTTPException(status_code=403, detail="Setup disabled")
    count = (await db.execute(select(func.count()).select_from(User))).scalar_one()
    if count > 0:
        raise HTTPException(status_code=409, detail="Setup already completed")

    user = User(
        email=payload.email.lower(),
        name=payload.name,
        password_hash=hash_password(payload.password),
        is_superuser=True,
    )
    db.add(user)
    await db.flush()

    slug = _slugify(payload.workspace_name)
    # ensure unique slug
    existing = (
        await db.execute(select(Workspace).where(Workspace.slug == slug))
    ).scalar_one_or_none()
    if existing:
        slug = f"{slug}-{uuid.uuid4().hex[:6]}"
    ws = Workspace(name=payload.workspace_name, slug=slug)
    db.add(ws)
    await db.flush()
    db.add(Membership(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.add(
        AuditLog(
            workspace_id=ws.id,
            actor_user_id=user.id,
            action="auth.setup",
            resource_type="user",
            resource_id=str(user.id),
            metadata_json={"email": user.email},
        )
    )
    token, session = await _create_session(db, user.id)
    await db.commit()
    _set_session_cookie(response, token)
    return AuthResponse(
        user=_user_out(user), workspace=_ws_out(ws, "owner"), csrf_token=session.csrf_token
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)
) -> AuthResponse:
    email = payload.email.lower()
    res = await db.execute(select(User).where(User.email == email))
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token, session = await _create_session(db, user.id)
    primary = await _primary_workspace(db, user.id)
    db.add(
        AuditLog(
            workspace_id=primary[0].id if primary else None,
            actor_user_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            metadata_json={},
        )
    )
    await db.commit()
    _set_session_cookie(response, token)
    ws_out = _ws_out(primary[0], primary[1].role) if primary else None
    return AuthResponse(user=_user_out(user), workspace=ws_out, csrf_token=session.csrf_token)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf),
) -> dict:
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        token_hash = hash_token(token)
        res = await db.execute(
            select(Session).where(Session.token_hash == token_hash, Session.revoked_at.is_(None))
        )
        session = res.scalar_one_or_none()
        if session:
            session.revoked_at = utcnow()
            await db.commit()
    _clear_session_cookie(response)
    return {"status": "ok"}


@router.get("/me", response_model=AuthResponse)
async def me(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
) -> AuthResponse:
    user, _auth_type, csrf = user_auth
    primary = await _primary_workspace(db, user.id)
    ws_out = _ws_out(primary[0], primary[1].role) if primary else None
    return AuthResponse(user=_user_out(user), workspace=ws_out, csrf_token=csrf)


@router.get("/workspaces", response_model=list[WorkspaceOut])
async def list_workspaces(
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
) -> list[WorkspaceOut]:
    user, _, _ = user_auth
    res = await db.execute(
        select(Workspace, Membership)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == user.id)
        .order_by(Workspace.created_at.asc())
    )
    return [_ws_out(ws, m.role) for ws, m in res.all()]


@router.post("/workspaces", response_model=WorkspaceOut)
async def create_workspace(
    payload: WorkspaceCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> WorkspaceOut:
    user, _, _ = user_auth
    slug = _slugify(payload.name)
    existing = (
        await db.execute(select(Workspace).where(Workspace.slug == slug))
    ).scalar_one_or_none()
    if existing:
        slug = f"{slug}-{uuid.uuid4().hex[:6]}"
    ws = Workspace(name=payload.name, slug=slug)
    db.add(ws)
    await db.flush()
    db.add(Membership(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.add(
        AuditLog(
            workspace_id=ws.id,
            actor_user_id=user.id,
            action="workspace.create",
            resource_type="workspace",
            resource_id=str(ws.id),
            metadata_json={"name": ws.name},
        )
    )
    await db.commit()
    return _ws_out(ws, "owner")


@router.get("/workspaces/{workspace_id}/api-keys", response_model=list[ApiKeyOut])
async def list_api_keys(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
) -> list[ApiKeyOut]:
    user, _, _ = user_auth
    # membership check
    m = (
        await db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=403, detail="Workspace access denied")
    res = await db.execute(
        select(ApiKey).where(ApiKey.workspace_id == workspace_id).order_by(ApiKey.created_at.desc())
    )
    return [
        ApiKeyOut(
            id=k.id,
            name=k.name,
            prefix=k.prefix,
            created_at=k.created_at,
            expires_at=k.expires_at,
            revoked_at=k.revoked_at,
        )
        for k in res.scalars().all()
    ]


@router.post("/workspaces/{workspace_id}/api-keys", response_model=ApiKeyCreated)
async def create_api_key(
    workspace_id: uuid.UUID,
    payload: ApiKeyCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> ApiKeyCreated:
    user, _, _ = user_auth
    m = (
        await db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if not m or m.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    raw = "rw_" + generate_token(24)
    key = ApiKey(
        workspace_id=workspace_id,
        user_id=user.id,
        name=payload.name,
        prefix=raw[:12],
        key_hash=hash_token(raw),
        scopes=["*"],
        expires_at=(utcnow() + __import__("datetime").timedelta(days=payload.expires_in_days))
        if payload.expires_in_days
        else None,
    )
    db.add(key)
    db.add(
        AuditLog(
            workspace_id=workspace_id,
            actor_user_id=user.id,
            action="api_key.create",
            resource_type="api_key",
            resource_id=key.name,
            metadata_json={"prefix": key.prefix},
        )
    )
    await db.commit()
    await db.refresh(key)
    return ApiKeyCreated(
        id=key.id,
        name=key.name,
        prefix=key.prefix,
        created_at=key.created_at,
        expires_at=key.expires_at,
        revoked_at=key.revoked_at,
        key=raw,
    )


@router.delete("/workspaces/{workspace_id}/api-keys/{key_id}")
async def revoke_api_key(
    workspace_id: uuid.UUID,
    key_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> dict:
    user, _, _ = user_auth
    m = (
        await db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if not m or m.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    key = (
        await db.execute(
            select(ApiKey).where(ApiKey.id == key_id, ApiKey.workspace_id == workspace_id)
        )
    ).scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    key.revoked_at = utcnow()
    db.add(
        AuditLog(
            workspace_id=workspace_id,
            actor_user_id=user.id,
            action="api_key.revoke",
            resource_type="api_key",
            resource_id=str(key.id),
            metadata_json={},
        )
    )
    await db.commit()
    return {"status": "ok"}


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class InvitationCreate(BaseModel):
    email: str
    role: str = Field(default="member")


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    expires_at: datetime
    accepted_at: datetime | None = None


class InvitationAccept(BaseModel):
    token: str
    name: str = ""
    password: str = Field(min_length=8, max_length=128)


@router.post("/password/change")
async def change_password(
    payload: PasswordChangeRequest,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> dict:
    user, _, _ = user_auth
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="auth.password_change",
            resource_type="user",
            resource_id=str(user.id),
            metadata_json={},
        )
    )
    await db.commit()
    return {"status": "ok"}


@router.get("/workspaces/{workspace_id}/invitations", response_model=list[InvitationOut])
async def list_invitations(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
) -> list[InvitationOut]:
    user, _, _ = user_auth
    m = (
        await db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if not m or m.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    res = await db.execute(
        select(Invitation)
        .where(Invitation.workspace_id == workspace_id)
        .order_by(Invitation.created_at.desc())
    )
    return [
        InvitationOut(
            id=i.id, email=i.email, role=i.role, expires_at=i.expires_at, accepted_at=i.accepted_at
        )
        for i in res.scalars().all()
    ]


@router.post("/workspaces/{workspace_id}/invitations")
async def create_invitation(
    workspace_id: uuid.UUID,
    payload: InvitationCreate,
    db: AsyncSession = Depends(get_db),
    user_auth: tuple[User, str, str | None] = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> dict:
    user, _, _ = user_auth
    m = (
        await db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if not m or m.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Insufficient role")
    role = payload.role if payload.role in {"admin", "member", "viewer"} else "member"
    token = generate_token(24)
    inv = Invitation(
        workspace_id=workspace_id,
        email=payload.email.lower(),
        role=role,
        token_hash=hash_token(token),
        invited_by=user.id,
        expires_at=session_expiry(24 * 7),
    )
    db.add(inv)
    db.add(
        AuditLog(
            workspace_id=workspace_id,
            actor_user_id=user.id,
            action="invitation.create",
            resource_type="invitation",
            resource_id=payload.email.lower(),
            metadata_json={"role": role},
        )
    )
    await db.commit()
    # Return token once (would be emailed in production). No email service configured.
    return {
        "id": str(inv.id),
        "email": inv.email,
        "role": inv.role,
        "token": token,
        "expires_at": inv.expires_at.isoformat(),
    }


@router.post("/invitations/accept", response_model=AuthResponse)
async def accept_invitation(
    payload: InvitationAccept,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    inv = (
        await db.execute(
            select(Invitation).where(Invitation.token_hash == hash_token(payload.token))
        )
    ).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if inv.accepted_at is not None:
        raise HTTPException(status_code=409, detail="Invitation already accepted")
    if inv.expires_at < utcnow():
        raise HTTPException(status_code=410, detail="Invitation expired")
    user = (
        await db.execute(select(User).where(User.email == inv.email.lower()))
    ).scalar_one_or_none()
    if not user:
        user = User(
            email=inv.email.lower(),
            name=payload.name or inv.email.split("@")[0],
            password_hash=hash_password(payload.password),
            is_active=True,
        )
        db.add(user)
        await db.flush()
    else:
        # Existing user must prove account ownership before invitation grants access.
        if not verify_password(payload.password, user.password_hash) or not user.is_active:
            raise HTTPException(status_code=401, detail="Invalid credentials")
    existing_m = (
        await db.execute(
            select(Membership).where(
                Membership.workspace_id == inv.workspace_id, Membership.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if not existing_m:
        db.add(Membership(workspace_id=inv.workspace_id, user_id=user.id, role=inv.role))
    inv.accepted_at = utcnow()
    ws = (await db.execute(select(Workspace).where(Workspace.id == inv.workspace_id))).scalar_one()
    db.add(
        AuditLog(
            workspace_id=inv.workspace_id,
            actor_user_id=user.id,
            action="invitation.accept",
            resource_type="invitation",
            resource_id=str(inv.id),
            metadata_json={},
        )
    )
    token, session = await _create_session(db, user.id)
    await db.commit()
    _set_session_cookie(response, token)
    role = existing_m.role if existing_m else inv.role
    return AuthResponse(
        user=_user_out(user), workspace=_ws_out(ws, role), csrf_token=session.csrf_token
    )
