from sqlalchemy import Column, Integer, String, Numeric, Boolean, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from app.models.payment import PaymentStatus, ExecutionMode
from app.core.database import Base


class Surcharge(Base):
    __tablename__ = "surcharges"

    id                    = Column(Integer, primary_key=True)
    job_type              = Column(String, nullable=False)
    job_id                = Column(Integer, nullable=False)
    fe_id                 = Column(Integer, ForeignKey("field_engineers.id"))
    reason                = Column(String, nullable=False)
    amount                = Column(Numeric(12, 2), nullable=False)
    client_approval       = Column(Boolean, nullable=False, default=False)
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
    requested_by          = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version               = Column(Integer, nullable=False, default=1)
