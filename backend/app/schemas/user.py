from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    ceo = "ceo"
    admin = "admin"
    manager = "manager"
    accountant = "accountant"
    accounts_executive = "accounts_executive"
    project_manager = "project_manager"
    coordinator_main = "coordinator_main"
    coordinator_reporting = "coordinator_reporting"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    user_id: int
    name: str
    role: UserRole
    token_type: str = "bearer"

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: UserRole


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ProjectAssignmentCreate(BaseModel):
    user_id: int
    project_id: int


class ProjectAssignmentResponse(BaseModel):
    id: int
    user_id: int
    project_id: int
    assigned_by: int
    is_active: bool
    assigned_at: datetime

    class Config:
        from_attributes = True
