from sqlalchemy import Column, Integer, String, Boolean, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy import Column, Integer, String, Boolean, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
import enum
from app.core.database import Base


class SubProjectType(str, enum.Enum):
    bulk = "bulk"
    adhoc = "adhoc"


class Project(Base):
    __tablename__ = "projects"

    id         = Column(Integer, primary_key=True)
    name       = Column(String, nullable=False)
    domain = Column(String, nullable=False)
    status     = Column(String, nullable=False, default="active")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version    = Column(Integer, nullable=False, default=1)


class SubProject(Base):
    __tablename__ = "sub_projects"

    id               = Column(Integer, primary_key=True)
    project_id       = Column(Integer, ForeignKey("projects.id"), nullable=False)
    name             = Column(String, nullable=False)
    type             = Column(SAEnum(SubProjectType, name="sub_project_type"), nullable=False, default=SubProjectType.bulk)
    start_date       = Column(Date)
    client_po_number = Column(String)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version          = Column(Integer, nullable=False, default=1)


class UserProjectAssignment(Base):
    __tablename__ = "user_project_assignments"

    id          = Column(Integer, primary_key=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False)
    project_id  = Column(Integer, ForeignKey("projects.id"), nullable=False)
    assigned_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_active   = Column(Boolean, nullable=False, default=True)
