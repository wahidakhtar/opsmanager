from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
from typing import Optional
from pydantic import BaseModel, field_validator
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from dateutil.relativedelta import relativedelta
from app.core.database import get_db
from app.models.broadband import Broadband, BroadbandStatus, Recharge, DowntimeTicket
from app.models.payment import PaymentStatus
from app.models.purchase_order import PurchaseOrder
from app.models.invoice import Invoice, InvoiceStatus
from app.models.user import User, UserRole
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["broadband"])


# ── Schemas ─────────────────────────────────────────────

class BroadbandCreate(BaseModel):
    project_id: Optional[int] = None
    sub_project_id: Optional[int] = None
    ckt_id: str
    customer: Optional[str] = None
    provider: Optional[str] = None
    receiving_date: date
    client_po_number: Optional[str] = None

    @field_validator("ckt_id")
    @classmethod
    def normalise_ckt(cls, v: str) -> str:
        return v.replace("\u00a0", "").strip().upper()


class BroadbandUpdate(BaseModel):
    customer: Optional[str] = None
    provider: Optional[str] = None
    installation_date: Optional[date] = None
    termination_date: Optional[date] = None
    client_po_number: Optional[str] = None


# ── Helpers ─────────────────────────────────────────────

def _get_site(broadband_id: int, db: Session) -> Broadband:
    site = db.query(Broadband).filter(Broadband.id == broadband_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Broadband site not found")
    return site


def _compute_next_recharge(recharge_date: date, validity_value: int, validity_unit: str) -> date:
    if validity_unit == "days":
        return recharge_date + timedelta(days=validity_value)
    return recharge_date + relativedelta(months=validity_value)


# ── Site CRUD ───────────────────────────────────────────

@router.post("/api/v1/broadband", status_code=status.HTTP_201_CREATED)
def create_site(
    payload: BroadbandCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager,
        UserRole.coordinator_main, UserRole.project_manager
    )),
):
    site = Broadband(
        project_id=payload.project_id,
        sub_project_id=payload.sub_project_id,
        ckt_id=payload.ckt_id,
        customer=payload.customer,
        provider=payload.provider,
        receiving_date=payload.receiving_date,
        client_po_number=payload.client_po_number,
        status=BroadbandStatus.installing,
        created_by=current_user.id,
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


@router.get("/api/v1/broadband/{broadband_id}")
def get_site(
    broadband_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _get_site(broadband_id, db)


@router.patch("/api/v1/broadband/{broadband_id}")
def update_site(
    broadband_id: int,
    payload: BroadbandUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager,
        UserRole.coordinator_main, UserRole.project_manager
    )),
):
    site = _get_site(broadband_id, db)
    update_data = payload.model_dump(exclude_unset=True)

    if "installation_date" in update_data and not site.installation_date:
        site.status = BroadbandStatus.live

    if "termination_date" in update_data:
        if site.status == BroadbandStatus.terminated:
            raise HTTPException(status_code=422, detail="Site is already terminated")
        site.status = BroadbandStatus.terminated

    for field, value in update_data.items():
        setattr(site, field, value)

    site.version += 1
    db.commit()
    db.refresh(site)
    return site


@router.get("/api/v1/broadband")
def list_sites(
    project_id: Optional[int] = None,
    sub_project_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Broadband)

    # Role-based restriction
    if current_user.role in (UserRole.coordinator_main, UserRole.coordinator_reporting):
        from app.models.project import UserProjectAssignment
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        if assignment:
            query = query.filter(Broadband.project_id == assignment.project_id)

    if project_id:
        query = query.filter(Broadband.project_id == project_id)

    if sub_project_id:
        query = query.filter(Broadband.sub_project_id == sub_project_id)

    if status:
        query = query.filter(Broadband.status == status)

    return query.order_by(Broadband.created_at.desc()).all()