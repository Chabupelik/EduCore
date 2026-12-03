from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import UserRole


class UserCreateRequest(BaseModel):
    username: str = Field(
        ..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$"
    )
    password: str = Field(..., min_length=6, max_length=128)
    last_name: str = Field(..., min_length=1, max_length=100)
    first_name: str = Field(..., min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    role: UserRole = UserRole.staff
    is_active: bool = True


class UserUpdateRequest(BaseModel):
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


class UserResponse(BaseModel):
    id: int
    username: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
