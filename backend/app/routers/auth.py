"""Authentication and role-based user management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.auth import (
    ROLE_ADMIN,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.models import Role, User
from app.schemas import LoginRequest, UserCreate


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.name if user.role else "",
        "role_description": user.role.description if user.role else "",
        "organization": user.organization,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.username == payload.username, User.is_active.is_(True))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/demo-login/{role_name}")
def demo_login(role_name: str, db: Session = Depends(get_db)):
    """Demo-only instant role token issuer (disabled automatically when DEMO_MODE=false)."""
    if not settings.DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo login is disabled outside DEMO_MODE.",
        )
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .join(Role)
        .filter(Role.name == role_name.upper(), User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail=f"No demo user found for role {role_name}")
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _serialize_user(user)


@router.get("/roles")
def list_roles(db: Session = Depends(get_db)):
    roles = db.query(Role).all()
    return [
        {"id": r.id, "name": r.name, "description": r.description, "permissions": r.permissions_json}
        for r in roles
    ]


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN])),
):
    users = db.query(User).options(joinedload(User.role)).all()
    return [_serialize_user(u) for u in users]


@router.post("/users", status_code=201)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN])),
):
    role = db.query(Role).filter(Role.name == payload.role_name.upper()).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Invalid role: {payload.role_name}")
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=409, detail="Username or email already exists")
    u = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        organization=payload.organization,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return _serialize_user(u)
