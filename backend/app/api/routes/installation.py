from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
from typing import Optional
from app.core.database import get_db
from app.models.installation import InstallationJob
from app.models.payment import PaymentStatus
from app.models.refund import Refund
from app.models.user import User, UserRole
from app.schemas.installation import InstallationJobCreate, InstallationJobUpdate
from app.services.installation import validate_and_create, validate_and_update
from app.api.dependencies.auth import get_current_user, require_roles
from app.core.pagination import get_pagination, PaginationParams

router = APIRouter(tags=["installation"])


def _enrich_job(job: InstallationJob, db: Session) -> dict:
    refunds_received = db.query(func.sum(Refund.amount)).filter(
        Refund.job_type == "installation",
        Refund.job_id == job.id,
        Refund.status == PaymentStatus.executed,
    ).scalar() or 0

    data = {c.name: getattr(job, c.name) for c in job.__table__.columns}
    data["refunds_received"] = refunds_received
    data["net_paid"] = (job.paid or 0) - refunds_received
    if job.job_budget:
        data["balance"] = job.job_budget - data["net_paid"]
    return data


@router.post("/api/v1/installation", status_code=status.HTTP_201_CREATED)
def create_job(
    payload: InstallationJobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    job = validate_and_create(payload, current_user, db)
    return _enrich_job(job, db)


@router.get("/api/v1/installation/{job_id}")
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    pagination: PaginationParams = Depends(get_pagination),
):
    job = db.query(InstallationJob).filter(InstallationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _enrich_job(job, db)


@router.patch("/api/v1/installation/{job_id}")
def update_job(
    job_id: int,
    payload: InstallationJobUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    job = db.query(InstallationJob).filter(InstallationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job = validate_and_update(job, payload, current_user, db)
    return _enrich_job(job, db)


@router.get("/api/v1/installation")
def list_jobs(
    project_id: Optional[int] = None,
    sub_project_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    pagination: PaginationParams = Depends(get_pagination),
):
    query = db.query(InstallationJob)

    # Role-based restriction
    if current_user.role in (UserRole.coordinator_main, UserRole.coordinator_reporting):
        from app.models.project import UserProjectAssignment
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        if assignment:
            query = query.filter(InstallationJob.project_id == assignment.project_id)

    if project_id:
        query = query.filter(InstallationJob.project_id == project_id)

    if sub_project_id:
        query = query.filter(InstallationJob.sub_project_id == sub_project_id)

    if status:
        query = query.filter(InstallationJob.status == status)

    total = query.count()
    items = (
        query
        .order_by(InstallationJob.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
        .all()
    )

    return {
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "pages": (total + pagination.page_size - 1) // pagination.page_size,
        "items": [_enrich_job(j, db) for j in items]
    }