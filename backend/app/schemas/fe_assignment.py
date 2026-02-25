from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime
from decimal import Decimal


class FeAssignmentCreate(BaseModel):
    fe_id: int
    work_description: Optional[str] = None
    assigned_at: date


class FeAssignmentDeactivate(BaseModel):
    final_cost: Decimal


class FeAssignmentResponse(BaseModel):
    id: int
    job_type: str
    job_id: int
    fe_id: int
    work_description: Optional[str]
    final_cost: Optional[Decimal]
    assigned_at: date
    assigned_by: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
