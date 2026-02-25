from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel, field_validator
from datetime import date
from decimal import Decimal
from enum import Enum
from app.core.database import get_db
from app.models.cm_job import CmJob
from app.models.audit_job import FieldState
from app.models.installation import WccStatus
from app.models.user import User, UserRole
from app.services.job_service import create_job, update_job, enrich_job
from app.api.dependencies.auth import get_current_user, require_roles
from app.core.pagination import get_pagination, paginate, PaginationParams

router = APIRouter(tags=["cm"])
JOB_TYPE = "cm"


class CmJobCreate(BaseModel):
    project_id: Optional[int] = None
    sub_project_id: Optional[int] = None
    ckt_id: str
    customer: Optional[str] = None
    receiving_date: date
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    state: Optional[str] = None
    lc: Optional[str] = None
    client_po_number: Optional[str] = None
    source_audit_id: Optional[int] = None

    @field_validator("ckt_id")
    @classmethod
    def normalise_ckt(cls, v: str) -> str:
        return v.replace("\u00a0", "").strip().upper()


class CmJobUpdate(BaseModel):
    status: Optional[str] = None
    customer: Optional[str] = None
    permission_date: Optional[date] = None
    completion_date: Optional[date] = None
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    state: Optional[str] = None
    lc: Optional[str] = None
    painting: Optional[FieldState] = None
    nut_bolt: Optional[FieldState] = None
    arrester: Optional[FieldState] = None
    earthpit: Optional[FieldState] = None
    wcc: Optional[WccStatus] = None
    cm_report: Optional[str] = None
    client_po_number: Optional[str] = None
    base_budget: Optional[Decimal] = None
    progress: Optional[str] = None


def _validate_completion(job: CmJob, update_data: dict):
    fields = ["painting", "nut_bolt", "arrester", "earthpit"]
    pending = []
    for f in fields:
        val = update_data.get(f, getattr(job, f))
        if val == FieldState.pending:
            pending.append(f)
    if pending:
        raise HTTPException(
            status_code=422,
            detail=f"Cannot complete — the following items are still pending: {', '.join(pending)}"
        )


@router.post("/api/v1/cm", status_code=status.HTTP_201_CREATED)
def create_cm_job(
    payload: CmJobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    job = create_job(CmJob, JOB_TYPE, payload, current_user, db)
    return enrich_job(job, JOB_TYPE, db)


@router.get("/api/v1/cm/{job_id}")
def get_cm_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    pagination: PaginationParams = Depends(get_pagination),
):
    job = db.query(CmJob).filter(CmJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="CM job not found")
    return enrich_job(job, JOB_TYPE, db)


@router.patch("/api/v1/cm/{job_id}")
def update_cm_job(
    job_id: int,
    payload: CmJobUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    job = db.query(CmJob).filter(CmJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="CM job not found")

    update_data = payload.model_dump(exclude_unset=True)
    if "completion_date" in update_data:
        _validate_completion(job, update_data)

    job = update_job(job, JOB_TYPE, payload, current_user, db)
    return enrich_job(job, JOB_TYPE, db)


@router.get("/api/v1/cm")
def list_cm_jobs(
    project_id: Optional[int] = None,
    sub_project_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    pagination: PaginationParams = Depends(get_pagination),
):
    query = db.query(CmJob)

    # Role-based restriction
    if current_user.role in (UserRole.coordinator_main, UserRole.coordinator_reporting):
        from app.models.project import UserProjectAssignment
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        if assignment:
            query = query.filter(CmJob.project_id == assignment.project_id)

    if project_id:
        query = query.filter(CmJob.project_id == project_id)

    if sub_project_id:
        query = query.filter(CmJob.sub_project_id == sub_project_id)

    if status:
        query = query.filter(CmJob.status == status)

    total = query.count()
    items = (
        query
        .order_by(CmJob.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
        .all()
    )

    return {
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "pages": (total + pagination.page_size - 1) // pagination.page_size,
        "items": [enrich_job(j, JOB_TYPE, db) for j in items]
    }