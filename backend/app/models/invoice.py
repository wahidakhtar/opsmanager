from sqlalchemy import Column, Integer, String, Date, Enum as SAEnum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class InvoiceType(str, enum.Enum):
    installation = "installation"
    audit = "audit"
    cm = "cm"
    dismantle = "dismantle"
    broadband = "broadband"


class InvoiceStatus(str, enum.Enum):
    pending = "pending"
    drafted = "drafted"
    raised = "raised"
    rectification = "rectification"
    credited = "credited"
    overdue = "overdue"


class Invoice(Base):
    __tablename__ = "invoices"

    id                    = Column(Integer, primary_key=True)
    invoice_number        = Column(String)
    invoice_type          = Column(SAEnum(InvoiceType, name="invoice_type"), nullable=False)
    job_type              = Column(String)
    job_id                = Column(Integer)
    sub_project_id        = Column(Integer, ForeignKey("sub_projects.id"))
    broadband_id          = Column(Integer, ForeignKey("broadband.id"))
    purchase_order_id     = Column(Integer, ForeignKey("purchase_orders.id"))
    billing_month         = Column(Integer)
    billing_year          = Column(Integer)
    invoice_date          = Column(Date)
    due_date              = Column(Date)
    status                = Column(SAEnum(InvoiceStatus, name="invoice_status"), nullable=False, default=InvoiceStatus.pending)
    payment_received_date = Column(Date)
    remarks               = Column(String)
    created_by            = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at            = Column(TIMESTAMP(timezone=True), server_default=func.now())
    version               = Column(Integer, nullable=False, default=1)
