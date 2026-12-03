from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.enums import Role
from app.core.security import (
    create_access_token,
    get_current_user,
    verify_password,
)
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    AuthUserOut,
    DemoPersonaOut,
    DemoSwitchRequest,
    LoginRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["Auth & RBAC"])


def _serialize_auth_user(user: User) -> AuthUserOut:
    emp = user.employee
    full_name = (
        f"{emp.first_name} {emp.last_name}" if emp else user.email.split("@")[0]
    )
    job_title = emp.position.title if emp and emp.position else None
    department_name = emp.department.name if emp and emp.department else None
    return AuthUserOut(
        id=user.id,
        email=user.email,
        role=Role(user.role),
        employee_id=user.employee_id,
        full_name=full_name,
        job_title=job_title,
        department_name=department_name,
        persona_label=user.persona_label,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    stmt = select(User).where(User.email == payload.email.lower().strip())
    user = db.scalars(stmt).first()

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    token = create_access_token(
        user_id=user.id,
        role=Role(user.role),
        employee_id=user.employee_id,
    )
    return TokenResponse(access_token=token, user=_serialize_auth_user(user))


@router.get("/me", response_model=AuthUserOut)
def read_current_user(current_user: User = Depends(get_current_user)) -> AuthUserOut:
    return _serialize_auth_user(current_user)


@router.get("/demo-personas", response_model=list[DemoPersonaOut])
def list_demo_personas(db: Session = Depends(get_db)) -> list[DemoPersonaOut]:
    settings = get_settings()
    if not settings.DEV_DEMO_MODE:
        return []

    stmt = select(User).where(User.is_demo_persona.is_(True)).order_by(User.id.asc())
    users = db.scalars(stmt).all()
    results: list[DemoPersonaOut] = []
    for u in users:
        serialized = _serialize_auth_user(u)
        results.append(
            DemoPersonaOut(
                user_id=serialized.id,
                email=serialized.email,
                role=serialized.role,
                full_name=serialized.full_name,
                job_title=serialized.job_title,
                department_name=serialized.department_name,
                persona_label=serialized.persona_label,
            )
        )
    return results


@router.post("/demo-switch", response_model=TokenResponse)
def demo_switch_persona(
    payload: DemoSwitchRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    if not settings.DEV_DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo persona switching is disabled outside DEV_DEMO_MODE.",
        )

    user = db.get(User, payload.user_id)
    if user is None or not user.is_demo_persona or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo persona not found.",
        )

    token = create_access_token(
        user_id=user.id,
        role=Role(user.role),
        employee_id=user.employee_id,
    )
    return TokenResponse(access_token=token, user=_serialize_auth_user(user))
