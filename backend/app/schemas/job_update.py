from pydantic import BaseModel
from datetime import date, datetime
from enum import Enum
from typing import Optional


class UpdateType(str, Enum):
    ops = "ops"
    finance = "finance"


class JobUpdateCreate(BaseModel):
    update_date: date
    update_text: str
    update_type: UpdateType = UpdateType.ops


class JobUpdateResponse(BaseModel):
    id: int
    job_type: str
    job_id: int
    update_type: UpdateType
    update_date: date
    update_text: str
    created_by: int
    created_at: datetime

    class Config:
        from_attributes = True
