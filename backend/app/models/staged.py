from sqlalchemy import Column, Integer, String, Numeric, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class StagedStatus(str, enum.Enum):
    staged = "staged"
    promoted = "promoted"
    discarded = "discarded"


class StagedAudit(Base):
    __tablename__ = "staged_audit"

    id               = Column(Integer, primary_key=True)
    sub_project_id   = Column(Integer, ForeignKey("sub_projects.id"), nullable=False)
    ckt_id           = Column(String, nullable=False)
    customer         = Column(String)
    address          = Column(String)
    state            = Column(String)
    lc               = Column(String)
    height_m         = Column(Numeric(6, 1))
    import_date      = Column(Date)
    imported_by      = Column(Integer, ForeignKey("users.id"), nullable=False)
    status           = Column(SAEnum(StagedStatus, name="staged_status"), nullable=False, default=StagedStatus.staged)
    promoted_at      = Column(TIMESTAMP(timezone=True))
    promoted_by      = Column(Integer, ForeignKey("users.id"))
    promoted_job_id  = Column(Integer)
    notes            = Column(String)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())


class StagedCm(Base):
    __tablename__ = "staged_cm"

    id               = Column(Integer, primary_key=True)
    sub_project_id   = Column(Integer, ForeignKey("sub_projects.id"), nullable=False)
    ckt_id           = Column(String, nullable=False)
    customer         = Column(String)
    address          = Column(String)
    state            = Column(String)
    lc               = Column(String)
    height_m         = Column(Numeric(6, 1))
    import_date      = Column(Date)
    imported_by      = Column(Integer, ForeignKey("users.id"), nullable=False)
    status           = Column(SAEnum(StagedStatus, name="staged_status"), nullable=False, default=StagedStatus.staged)
    promoted_at      = Column(TIMESTAMP(timezone=True))
    promoted_by      = Column(Integer, ForeignKey("users.id"))
    promoted_job_id  = Column(Integer)
    notes            = Column(String)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())


class StagedDismantle(Base):
    __tablename__ = "staged_dismantle"

    id               = Column(Integer, primary_key=True)
    sub_project_id   = Column(Integer, ForeignKey("sub_projects.id"), nullable=False)
    ckt_id           = Column(String, nullable=False)
    customer         = Column(String)
    address          = Column(String)
    state            = Column(String)
    lc               = Column(String)
    height_m         = Column(Numeric(6, 1))
    import_date      = Column(Date)
    imported_by      = Column(Integer, ForeignKey("users.id"), nullable=False)
    status           = Column(SAEnum(StagedStatus, name="staged_status"), nullable=False, default=StagedStatus.staged)
    promoted_at      = Column(TIMESTAMP(timezone=True))
    promoted_by      = Column(Integer, ForeignKey("users.id"))
    promoted_job_id  = Column(Integer)
    notes            = Column(String)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
