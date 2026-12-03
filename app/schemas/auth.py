from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import UserRole


class SessionUser(BaseModel):
    id: int
    username: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    role: UserRole

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name, self.middle_name]
        return " ".join(p for p in parts if p)


class SetupStatusResponse(BaseModel):
    needs_setup: bool


class SetupAdminRequest(BaseModel):
    username: str = Field(
        ..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$"
    )
    password: str = Field(..., min_length=6, max_length=128)
    last_name: str = Field(..., min_length=1, max_length=100)
    first_name: str = Field(..., min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class CurrentUserResponse(BaseModel):
    id: int
    username: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class AuthSessionResponse(BaseModel):
    token: str
    expires_in_seconds: int
    user: CurrentUserResponse
