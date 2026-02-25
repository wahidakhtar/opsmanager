from sqlalchemy import Column, Integer, String, Numeric, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class FieldState(str, enum.Enum):
    not_required = "not_required"
    pending = "pending"
    done = "done"


class AuditJob(Base):
    __tablename__ = "audit_jobs"

    id               = Column(Integer, primary_key=True)
    project_id       = Column(Integer, ForeignKey("projects.id"), nullable=False)
    sub_project_id   = Column(Integer, ForeignKey("sub_projects.id"))
    ckt_id           = Column(String, nullable=False)
    customer         = Column(String)
    status           = Column(String, nullable=False, default="Permission Awaited")
    receiving_date   = Column(Date, nullable=False)
    permission_date  = Column(Date)
    completion_date  = Column(Date)
    height_m         = Column(Numeric(6, 1))
    address          = Column(String)
    state            = Column(String)
    lc               = Column(String)
    painting         = Column(SAEnum(FieldState, name="field_state"))
    nut_bolt         = Column(SAEnum(FieldState, name="field_state"))
    arrester         = Column(SAEnum(FieldState, name="field_state"))
    earthpit         = Column(SAEnum(FieldState, name="field_state"))
    outcome          = Column(String)
    audit_report_status = Column(String)
    client_po_number = Column(String)
    base_budget      = Column(Numeric(12, 2))
    job_budget       = Column(Numeric(12, 2))
    paid             = Column(Numeric(12, 2), nullable=False, default=0)
    balance          = Column(Numeric(12, 2))
    source_staged_id = Column(Integer, ForeignKey("staged_audit.id"))
    created_by       = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version          = Column(Integer, nullable=False, default=1)
