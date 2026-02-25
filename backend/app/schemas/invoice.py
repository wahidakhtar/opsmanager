from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime
from enum import Enum


class InvoiceStatus(str, Enum):
    pending = "pending"
    drafted = "drafted"
    raised = "raised"
    rectification = "rectification"
    credited = "credited"
    overdue = "overdue"


class InvoiceUpdate(BaseModel):
    invoice_number:        Optional[str] = None
    invoice_date:          Optional[date] = None
    due_date:              Optional[date] = None
    status:                Optional[InvoiceStatus] = None
    payment_received_date: Optional[date] = None
    remarks:               Optional[str] = None


class InvoiceResponse(BaseModel):
    id:                    int
    invoice_number:        Optional[str]
    invoice_type:          str
    job_type:              Optional[str]
    job_id:                Optional[int]
    sub_project_id:        Optional[int]
    invoice_date:          Optional[date]
    due_date:              Optional[date]
    status:                InvoiceStatus
    payment_received_date: Optional[date]
    remarks:               Optional[str]
    created_by:            int
    created_at:            datetime
    version:               int

    class Config:
        from_attributes = True
