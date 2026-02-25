from sqlalchemy import Column, Integer, String, Boolean, Enum as SAEnum, TIMESTAMP
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class UserRole(str, enum.Enum):
    ceo = "ceo"
    admin = "admin"
    manager = "manager"
    accountant = "accountant"
    accounts_executive = "accounts_executive"
    project_manager = "project_manager"
    coordinator_main = "coordinator_main"
    coordinator_reporting = "coordinator_reporting"


class User(Base):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True)
    name          = Column(String, nullable=False)
    email         = Column(String, nullable=False, unique=True)
    password_hash = Column(String, nullable=False)
    role          = Column(SAEnum(UserRole, name="user_role"), nullable=False)
    is_active     = Column(Boolean, nullable=False, default=True)
    created_at    = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at    = Column(TIMESTAMP(timezone=True), server_default=func.now())
