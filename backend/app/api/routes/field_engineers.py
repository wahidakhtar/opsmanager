from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.models.field_engineer import FieldEngineer
from app.models.user import User
from app.api.dependencies.auth import get_current_user
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

router = APIRouter(tags=["field engineers"])


class FieldEngineerResponse(BaseModel):
    id: int
    name: str
    phone: Optional[str]
    bank_account: Optional[str]
    ifsc: Optional[str]
    upi_id: Optional[str]
    active_flag: bool
    version: int

    class Config:
        from_attributes = True


@router.get("/api/v1/field-engineers", response_model=List[FieldEngineerResponse])
def list_field_engineers(
    active_only: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(FieldEngineer)
    if active_only:
        query = query.filter(FieldEngineer.active_flag == True)
    return query.order_by(FieldEngineer.name).all()


@router.get("/api/v1/field-engineers/{fe_id}", response_model=FieldEngineerResponse)
def get_field_engineer(
    fe_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fe = db.query(FieldEngineer).filter(FieldEngineer.id == fe_id).first()
    if not fe:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Field engineer not found")
    return fe
