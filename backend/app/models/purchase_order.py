from sqlalchemy import Column, Integer, String, Date, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id           = Column(Integer, primary_key=True)
    broadband_id = Column(Integer, ForeignKey("broadband.id"), nullable=False)
    po_number    = Column(String)
    po_start     = Column(Date)
    po_end       = Column(Date)
    created_at   = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at   = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version      = Column(Integer, nullable=False, default=1)
