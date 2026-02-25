from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
from typing import List
from datetime import datetime, timezone
from app.core.database import get_db
from app.models.surcharge import Surcharge
from app.models.payment import PaymentStatus, ExecutionMode
from app.models.user import User, UserRole
from app.schemas.surcharge import SurchargeCreate, SurchargeReject, SurchargeExecute, SurchargeResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["surcharges"])


@router.post("/api/v1/{job_type}/{job_id}/surcharges",
             response_model=SurchargeResponse,
             status_code=status.HTTP_201_CREATED)
def request_surcharge(
    job_type: str,
    job_id: int,
    payload: SurchargeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    surcharge = Surcharge(
        job_type=job_type,
        job_id=job_id,
        fe_id=payload.fe_id,
        reason=payload.reason,
        amount=payload.amount,
        client_approval=payload.client_approval,
        remarks=payload.remarks,
        status=PaymentStatus.requested,
        requested_by=current_user.id,
        version=1,
    )
    db.add(surcharge)
    db.commit()
    db.refresh(surcharge)
    return surcharge


@router.patch("/api/v1/{job_type}/{job_id}/surcharges/{surcharge_id}/approve",
              response_model=SurchargeResponse)
def approve_surcharge(
    job_type: str,
    job_id: int,
    surcharge_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager
    )),
):
    surcharge = _get_surcharge(surcharge_id, job_type, job_id, db)

    if surcharge.status != PaymentStatus.requested:
        raise HTTPException(status_code=422, detail=f"Cannot approve a surcharge with status '{surcharge.status}'")

    surcharge.status = PaymentStatus.approved
    surcharge.approved_by = current_user.id
    surcharge.approved_at = datetime.now(timezone.utc)
    surcharge.version += 1
    db.commit()
    db.refresh(surcharge)

    # If client approved, update job budget
    if surcharge.client_approval:
        _update_job_budget(surcharge, db)

    return surcharge


@router.patch("/api/v1/{job_type}/{job_id}/surcharges/{surcharge_id}/reject",
              response_model=SurchargeResponse)
def reject_surcharge(
    job_type: str,
    job_id: int,
    surcharge_id: int,
    payload: SurchargeReject,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager
    )),
):
    surcharge = _get_surcharge(surcharge_id, job_type, job_id, db)

    if surcharge.status not in (PaymentStatus.requested, PaymentStatus.approved):
        raise HTTPException(status_code=422, detail=f"Cannot reject a surcharge with status '{surcharge.status}'")

    surcharge.status = PaymentStatus.rejected
    surcharge.rejected_by = current_user.id
    surcharge.rejected_at = datetime.now(timezone.utc)
    surcharge.rejection_reason = payload.rejection_reason
    surcharge.version += 1
    db.commit()
    db.refresh(surcharge)
    return surcharge


@router.patch("/api/v1/{job_type}/{job_id}/surcharges/{surcharge_id}/execute",
              response_model=SurchargeResponse)
def execute_surcharge(
    job_type: str,
    job_id: int,
    surcharge_id: int,
    payload: SurchargeExecute,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.accountant, UserRole.accounts_executive
    )),
):
    surcharge = _get_surcharge(surcharge_id, job_type, job_id, db)

    if surcharge.status != PaymentStatus.approved:
        raise HTTPException(status_code=422, detail="Surcharge must be approved before execution")

    surcharge.status = PaymentStatus.executed
    surcharge.execution_mode = payload.execution_mode
    surcharge.transaction_reference = payload.transaction_reference
    surcharge.executed_by = current_user.id
    surcharge.executed_at = datetime.now(timezone.utc)
    surcharge.version += 1
    db.commit()
    db.refresh(surcharge)
    return surcharge


@router.get("/api/v1/{job_type}/{job_id}/surcharges",
            response_model=List[SurchargeResponse])
def list_surcharges(
    job_type: str,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Surcharge).filter(
        Surcharge.job_type == job_type,
        Surcharge.job_id == job_id,
    ).order_by(Surcharge.created_at.desc()).all()


def _get_surcharge(surcharge_id: int, job_type: str, job_id: int, db: Session) -> Surcharge:
    surcharge = db.query(Surcharge).filter(
        Surcharge.id == surcharge_id,
        Surcharge.job_type == job_type,
        Surcharge.job_id == job_id,
    ).first()
    if not surcharge:
        raise HTTPException(status_code=404, detail="Surcharge not found")
    return surcharge


def _update_job_budget(surcharge: Surcharge, db: Session):
    """When a client-approved surcharge is approved, increase job budget."""
    from app.models.installation import InstallationJob
    from app.models.surcharge import Surcharge as S

    if surcharge.job_type != "installation":
        return

    job = db.query(InstallationJob).filter(InstallationJob.id == surcharge.job_id).first()
    if not job or not job.base_budget:
        return

    # job_budget = base_budget + sum of approved client-approved surcharges
    approved_surcharges = db.query(func.sum(S.amount)).filter(
        S.job_type == surcharge.job_type,
        S.job_id == surcharge.job_id,
        S.client_approval == True,
        S.status.in_([PaymentStatus.approved, PaymentStatus.executed]),
    ).scalar() or 0

    job.job_budget = job.base_budget + approved_surcharges
    if job.paid:
        job.balance = job.job_budget - job.paid
    job.version += 1
    db.commit()
