from sqlalchemy import Column, Integer, String, Numeric, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class DismantleOutcome(str, enum.Enum):
    asset_tx = "asset_tx"
    dismantle = "dismantle"


class DismantleVisit(Base):
    __tablename__ = "dismantle_visits"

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
    outcome          = Column(SAEnum(DismantleOutcome, name="dismantle_outcome"))
    tx_copy          = Column(String)
    client_po_number = Column(String)
    base_budget      = Column(Numeric(12, 2))
    job_budget       = Column(Numeric(12, 2))
    paid             = Column(Numeric(12, 2), nullable=False, default=0)
    balance          = Column(Numeric(12, 2))
    source_staged_id = Column(Integer, ForeignKey("staged_dismantle.id"))
    created_by       = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version          = Column(Integer, nullable=False, default=1)
