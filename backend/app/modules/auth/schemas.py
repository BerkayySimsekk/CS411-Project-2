from pydantic import BaseModel, field_validator

from app.core.enums import Role


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return cleaned


class DemoSwitchRequest(BaseModel):
    user_id: int


class AuthUserOut(BaseModel):
    id: int
    email: str
    role: Role
    employee_id: int | None
    full_name: str
    job_title: str | None
    department_name: str | None
    persona_label: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUserOut


class DemoPersonaOut(BaseModel):
    user_id: int
    email: str
    role: Role
    full_name: str
    job_title: str | None
    department_name: str | None
    persona_label: str | None
