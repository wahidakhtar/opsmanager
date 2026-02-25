from sqlalchemy import Column, Integer, String, Numeric, Boolean, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class PaymentStatus(str, enum.Enum):
    requested = "requested"
    approved = "approved"
    rejected = "rejected"
    executed = "executed"


class ExecutionMode(str, enum.Enum):
    manual = "manual"
    gateway = "gateway"


class Payment(Base):
    __tablename__ = "payments"

    id                    = Column(Integer, primary_key=True)
    job_type              = Column(String, nullable=False)
    job_id                = Column(Integer, nullable=False)
    fe_id                 = Column(Integer, ForeignKey("field_engineers.id"), nullable=True)
    requested_by          = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount                = Column(Numeric(12, 2), nullable=False)
    remarks               = Column(String)
    status                = Column(SAEnum(PaymentStatus, name="payment_status"), nullable=False, default=PaymentStatus.requested)
    approved_by           = Column(Integer, ForeignKey("users.id"))
    approved_at           = Column(TIMESTAMP(timezone=True))
    rejected_by           = Column(Integer, ForeignKey("users.id"))
    rejected_at           = Column(TIMESTAMP(timezone=True))
    rejection_reason      = Column(String)
    execution_mode        = Column(SAEnum(ExecutionMode, name="execution_mode"))
    transaction_reference = Column(String)
    executed_by           = Column(Integer, ForeignKey("users.id"))
    executed_at           = Column(TIMESTAMP(timezone=True))
    created_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version               = Column(Integer, nullable=False, default=1)
