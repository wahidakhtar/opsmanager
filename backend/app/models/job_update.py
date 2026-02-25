from sqlalchemy import Column, Integer, String, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class UpdateType(str, enum.Enum):
    ops = "ops"
    finance = "finance"


class JobUpdate(Base):
    __tablename__ = "job_updates"

    id          = Column(Integer, primary_key=True)
    job_type    = Column(String, nullable=False)
    job_id      = Column(Integer, nullable=False)
    update_type = Column(SAEnum(UpdateType, name="update_type"), nullable=False)
    update_date = Column(Date, nullable=False)
    update_text = Column(String, nullable=False)
    created_by  = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at  = Column(TIMESTAMP(timezone=True), server_default=func.now())
