from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from decimal import Decimal
from enum import Enum


class PaymentStatus(str, Enum):
    requested = "requested"
    approved = "approved"
    rejected = "rejected"
    executed = "executed"


class ExecutionMode(str, Enum):
    manual = "manual"
    gateway = "gateway"


class SurchargeCreate(BaseModel):
    fe_id: int
    reason: str
    amount: Decimal
    client_approval: bool = False
    remarks: Optional[str] = None


class SurchargeReject(BaseModel):
    rejection_reason: str


class SurchargeExecute(BaseModel):
    execution_mode: ExecutionMode
    transaction_reference: Optional[str] = None


class SurchargeResponse(BaseModel):
    id: int
    job_type: str
    job_id: int
    fe_id: Optional[int]
    reason: str
    amount: Decimal
    client_approval: bool
    remarks: Optional[str]
    status: PaymentStatus
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    rejected_by: Optional[int]
    rejected_at: Optional[datetime]
    rejection_reason: Optional[str]
    execution_mode: Optional[ExecutionMode]
    transaction_reference: Optional[str]
    executed_by: Optional[int]
    executed_at: Optional[datetime]
    requested_by: int
    created_at: datetime
    version: int

    class Config:
        from_attributes = True
