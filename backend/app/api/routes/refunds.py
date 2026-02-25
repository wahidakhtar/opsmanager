from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timezone
from app.core.database import get_db
from app.models.refund import Refund
from app.models.payment import PaymentStatus
from app.models.user import User, UserRole
from app.schemas.refund import RefundCreate, RefundReject, RefundExecute, RefundResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["refunds"])


@router.post("/api/v1/{job_type}/{job_id}/refunds",
             response_model=RefundResponse,
             status_code=status.HTTP_201_CREATED)
def request_refund(
    job_type: str,
    job_id: int,
    payload: RefundCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    refund = Refund(
        job_type=job_type,
        job_id=job_id,
        fe_id=payload.fe_id,
        amount=payload.amount,
        reason=payload.reason,
        status=PaymentStatus.requested,
        requested_by=current_user.id,
        version=1,
    )
    db.add(refund)
    db.commit()
    db.refresh(refund)
    return refund


@router.patch("/api/v1/{job_type}/{job_id}/refunds/{refund_id}/approve",
              response_model=RefundResponse)
def approve_refund(
    job_type: str,
    job_id: int,
    refund_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager
    )),
):
    refund = _get_refund(refund_id, job_type, job_id, db)

    if refund.status != PaymentStatus.requested:
        raise HTTPException(status_code=422, detail=f"Cannot approve a refund with status '{refund.status}'")

    refund.status = PaymentStatus.approved
    refund.approved_by = current_user.id
    refund.approved_at = datetime.now(timezone.utc)
    refund.version += 1
    db.commit()
    db.refresh(refund)
    return refund


@router.patch("/api/v1/{job_type}/{job_id}/refunds/{refund_id}/reject",
              response_model=RefundResponse)
def reject_refund(
    job_type: str,
    job_id: int,
    refund_id: int,
    payload: RefundReject,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager
    )),
):
    refund = _get_refund(refund_id, job_type, job_id, db)

    if refund.status not in (PaymentStatus.requested, PaymentStatus.approved):
        raise HTTPException(status_code=422, detail=f"Cannot reject a refund with status '{refund.status}'")

    refund.status = PaymentStatus.rejected
    refund.rejected_by = current_user.id
    refund.rejected_at = datetime.now(timezone.utc)
    refund.rejection_reason = payload.rejection_reason
    refund.version += 1
    db.commit()
    db.refresh(refund)
    return refund


@router.patch("/api/v1/{job_type}/{job_id}/refunds/{refund_id}/execute",
              response_model=RefundResponse)
def execute_refund(
    job_type: str,
    job_id: int,
    refund_id: int,
    payload: RefundExecute,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.accountant, UserRole.accounts_executive
    )),
):
    refund = _get_refund(refund_id, job_type, job_id, db)

    if refund.status != PaymentStatus.approved:
        raise HTTPException(status_code=422, detail="Refund must be approved before execution")

    refund.status = PaymentStatus.executed
    refund.execution_mode = payload.execution_mode
    refund.transaction_reference = payload.transaction_reference
    refund.executed_by = current_user.id
    refund.executed_at = datetime.now(timezone.utc)
    refund.version += 1
    db.commit()
    db.refresh(refund)
    return refund


@router.get("/api/v1/{job_type}/{job_id}/refunds",
            response_model=List[RefundResponse])
def list_refunds(
    job_type: str,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Refund).filter(
        Refund.job_type == job_type,
        Refund.job_id == job_id,
    ).order_by(Refund.created_at.desc()).all()


def _get_refund(refund_id: int, job_type: str, job_id: int, db: Session) -> Refund:
    refund = db.query(Refund).filter(
        Refund.id == refund_id,
        Refund.job_type == job_type,
        Refund.job_id == job_id,
    ).first()
    if not refund:
        raise HTTPException(status_code=404, detail="Refund not found")
    return refund
