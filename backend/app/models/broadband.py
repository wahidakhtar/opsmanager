from sqlalchemy import Column, Integer, String, Numeric, Date, Enum as SAEnum, TIMESTAMP, ForeignKey, Interval, Computed
from sqlalchemy.sql import func
import enum
from app.core.database import Base
from app.models.payment import PaymentStatus


class BroadbandStatus(str, enum.Enum):
    installing = "installing"
    live = "live"
    down = "down"
    terminated = "terminated"


class Broadband(Base):
    __tablename__ = "broadband"

    id                 = Column(Integer, primary_key=True)
    project_id         = Column(Integer, ForeignKey("projects.id"), nullable=False)
    sub_project_id     = Column(Integer, ForeignKey("sub_projects.id"))
    ckt_id             = Column(String, nullable=False)
    customer           = Column(String)
    provider           = Column(String)
    status             = Column(SAEnum(BroadbandStatus, name="broadband_status"), nullable=False, default=BroadbandStatus.installing)
    receiving_date     = Column(Date, nullable=False)
    installation_date  = Column(Date)
    termination_date   = Column(Date)
    next_recharge_date = Column(Date)
    next_invoice_date  = Column(Date)
    last_recharge_date = Column(Date)
    client_po_number   = Column(String)
    created_by         = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at         = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at         = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version            = Column(Integer, nullable=False, default=1)


class Recharge(Base):
    __tablename__ = "recharges"

    id                    = Column(Integer, primary_key=True)
    broadband_id          = Column(Integer, ForeignKey("broadband.id"), nullable=False)
    recharge_date         = Column(Date, nullable=False)
    validity_value        = Column(Numeric, nullable=False)
    validity_unit         = Column(String, nullable=False)
    amount                = Column(Numeric(12, 2))
    next_recharge_date    = Column(Date)
    status                = Column(SAEnum(PaymentStatus, name="payment_status"), nullable=False, default=PaymentStatus.requested)
    requested_by          = Column(Integer, ForeignKey("users.id"))
    approved_by           = Column(Integer, ForeignKey("users.id"))
    approved_at           = Column(TIMESTAMP(timezone=True))
    rejected_by           = Column(Integer, ForeignKey("users.id"))
    rejected_at           = Column(TIMESTAMP(timezone=True))
    rejection_reason      = Column(String)
    executed_by           = Column(Integer, ForeignKey("users.id"))
    executed_at           = Column(TIMESTAMP(timezone=True))
    execution_mode        = Column(String)
    transaction_reference = Column(String)
    created_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version               = Column(Integer, nullable=False, default=1)


class DowntimeTicket(Base):
    __tablename__ = "downtime_tickets"

    id             = Column(Integer, primary_key=True)
    broadband_id   = Column(Integer, ForeignKey("broadband.id"), nullable=False)
    ckt_id         = Column(String, nullable=False)
    start_datetime = Column(TIMESTAMP(timezone=True), nullable=False)
    end_datetime   = Column(TIMESTAMP(timezone=True))
    downtime       = Column(Interval, Computed("end_datetime - start_datetime", persisted=True))
    rfo            = Column(String)
    created_by     = Column(Integer, ForeignKey("users.id"))
    created_at     = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at     = Column(TIMESTAMP(timezone=True), server_default=func.now())
