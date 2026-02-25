from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import date
from decimal import Decimal
from enum import Enum


class WccStatus(str, Enum):
    pending = "pending"
    signed = "signed"


class InstallationJobCreate(BaseModel):
    project_id: Optional[int] = None
    sub_project_id: Optional[int] = None
    ckt_id: str
    customer: Optional[str] = None
    receiving_date: date
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    city: Optional[str] = None
    lc: Optional[str] = None
    client_po_number: Optional[str] = None

    @field_validator("ckt_id")
    @classmethod
    def normalise_ckt(cls, v: str) -> str:
        return v.replace("\u00a0", "").strip().upper()


class InstallationJobUpdate(BaseModel):
    status: Optional[str] = None
    customer: Optional[str] = None
    receiving_date: Optional[date] = None
    permission_date: Optional[date] = None
    completion_date: Optional[date] = None
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    city: Optional[str] = None
    lc: Optional[str] = None
    edd: Optional[date] = None
    wcc: Optional[WccStatus] = None
    progress: Optional[str] = None
    client_po_number: Optional[str] = None
    base_budget: Optional[Decimal] = None


class InstallationJobResponse(BaseModel):
    id: int
    project_id: int
    sub_project_id: Optional[int]
    ckt_id: str
    customer: Optional[str]
    status: str
    receiving_date: Optional[date]
    permission_date: Optional[date]
    completion_date: Optional[date]
    height_m: Optional[Decimal]
    address: Optional[str]
    city: Optional[str]
    lc: Optional[str]
    edd: Optional[date]
    wcc: Optional[WccStatus]
    progress: Optional[str]
    client_po_number: Optional[str]
    base_budget: Optional[Decimal]
    job_budget: Optional[Decimal]
    paid: Decimal
    refunds_received: Decimal
    net_paid: Decimal
    balance: Optional[Decimal]
    created_by: int
    version: int

    class Config:
        from_attributes = True
