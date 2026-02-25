from sqlalchemy import Column, Integer, String, Numeric, Date, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base


class JobFeAssignment(Base):
    __tablename__ = "job_fe_assignments"

    id               = Column(Integer, primary_key=True)
    job_type         = Column(String, nullable=False)
    job_id           = Column(Integer, nullable=False)
    fe_id            = Column(Integer, ForeignKey("field_engineers.id"), nullable=False)
    work_description = Column(String)
    final_cost       = Column(Numeric(12, 2))
    assigned_at      = Column(Date, nullable=False)
    assigned_by      = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_active        = Column(Boolean, nullable=False, default=True)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
