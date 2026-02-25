from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from decimal import Decimal
from enum import Enum


class RefundStatus(str, Enum):
    requested = "requested"
    approved = "approved"
    rejected = "rejected"
    executed = "executed"


class RefundCreate(BaseModel):
    fe_id: int
    amount: Decimal
    reason: Optional[str] = None


class RefundReject(BaseModel):
    rejection_reason: str


class RefundExecute(BaseModel):
    execution_mode: str
    transaction_reference: Optional[str] = None


class RefundResponse(BaseModel):
    id: int
    job_type: str
    job_id: int
    fe_id: Optional[int]
    amount: Decimal
    reason: Optional[str]
    status: RefundStatus
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    rejected_by: Optional[int]
    rejected_at: Optional[datetime]
    rejection_reason: Optional[str]
    executed_by: Optional[int]
    executed_at: Optional[datetime]
    requested_by: int
    created_at: datetime
    version: int

    class Config:
        from_attributes = True
