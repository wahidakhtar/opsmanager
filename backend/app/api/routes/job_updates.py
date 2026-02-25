from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.models.job_update import JobUpdate, UpdateType
from app.models.user import User, UserRole
from app.schemas.job_update import JobUpdateCreate, JobUpdateResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["job updates"])


def _check_update_permission(update_type: UpdateType, current_user: User):
    """Ops updates: coordinators/managers. Finance updates: accountants/managers."""
    if update_type == UpdateType.finance:
        allowed = (UserRole.ceo, UserRole.admin, UserRole.accountant, UserRole.manager)
    else:
        allowed = (UserRole.ceo, UserRole.admin, UserRole.manager,
                   UserRole.coordinator_main, UserRole.coordinator_reporting)
    if current_user.role not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You do not have permission to add {update_type.value} updates"
        )


@router.post("/api/v1/{job_type}/{job_id}/updates", response_model=JobUpdateResponse,
             status_code=status.HTTP_201_CREATED)
def add_update(
    job_type: str,
    job_id: int,
    payload: JobUpdateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_update_permission(payload.update_type, current_user)

    entry = JobUpdate(
        job_type=job_type,
        job_id=job_id,
        update_type=payload.update_type,
        update_date=payload.update_date,
        update_text=payload.update_text,
        created_by=current_user.id,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/api/v1/{job_type}/{job_id}/updates", response_model=List[JobUpdateResponse])
def list_updates(
    job_type: str,
    job_id: int,
    update_type: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Filter by update_type based on role
    query = db.query(JobUpdate).filter(
        JobUpdate.job_type == job_type,
        JobUpdate.job_id == job_id,
    )

    # Coordinators can only see ops updates
    if current_user.role in (UserRole.coordinator_main, UserRole.coordinator_reporting):
        query = query.filter(JobUpdate.update_type == UpdateType.ops)
    # Accountants can only see finance updates
    elif current_user.role == UserRole.accountant:
        query = query.filter(JobUpdate.update_type == UpdateType.finance)
    # If explicit filter requested by manager/CEO/admin
    elif update_type:
        query = query.filter(JobUpdate.update_type == update_type)

    return query.order_by(JobUpdate.update_date.desc()).all()
