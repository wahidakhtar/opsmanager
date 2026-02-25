from sqlalchemy import Column, Integer, String, Numeric, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from app.models.payment import PaymentStatus
from app.core.database import Base


class Refund(Base):
    __tablename__ = "refunds"

    id                    = Column(Integer, primary_key=True)
    job_type              = Column(String, nullable=False)
    job_id                = Column(Integer, nullable=False)
    fe_id                 = Column(Integer, ForeignKey("field_engineers.id"))
    amount                = Column(Numeric(12, 2), nullable=False)
    reason                = Column(String)
    status                = Column(SAEnum(PaymentStatus, name="payment_status"), nullable=False, default=PaymentStatus.requested)
    approved_by           = Column(Integer, ForeignKey("users.id"))
    approved_at           = Column(TIMESTAMP(timezone=True))
    rejected_by           = Column(Integer, ForeignKey("users.id"))
    rejected_at           = Column(TIMESTAMP(timezone=True))
    rejection_reason      = Column(String)
    execution_mode        = Column(String)
    transaction_reference = Column(String)
    executed_by           = Column(Integer, ForeignKey("users.id"))
    executed_at           = Column(TIMESTAMP(timezone=True))
    requested_by          = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version               = Column(Integer, nullable=False, default=1)
