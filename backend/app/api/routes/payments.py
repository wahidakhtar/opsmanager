from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
from typing import List
from datetime import datetime, timezone
from app.core.database import get_db
from app.models.payment import Payment, PaymentStatus
from app.models.user import User, UserRole
from app.schemas.payment import PaymentCreate, PaymentApprove, PaymentReject, PaymentExecute, PaymentResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["payments"])


@router.post("/api/v1/{job_type}/{job_id}/payments",
             response_model=PaymentResponse,
             status_code=status.HTTP_201_CREATED)
def request_payment(
    job_type: str,
    job_id: int,
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    payment = Payment(
        job_type=job_type,
        job_id=job_id,
        fe_id=payload.fe_id,
        requested_by=current_user.id,
        amount=payload.amount,
        remarks=payload.remarks,
        status=PaymentStatus.requested,
        version=1,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


@router.patch("/api/v1/{job_type}/{job_id}/payments/{payment_id}/approve",
              response_model=PaymentResponse)
def approve_payment(
    job_type: str,
    job_id: int,
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager
    )),
):
    payment = _get_payment(payment_id, job_type, job_id, db)

    if payment.status != PaymentStatus.requested:
        raise HTTPException(status_code=422, detail=f"Cannot approve a payment with status '{payment.status}'")

    payment.status = PaymentStatus.approved
    payment.approved_by = current_user.id
    payment.approved_at = datetime.now(timezone.utc)
    payment.version += 1
    db.commit()
    db.refresh(payment)
    return payment


@router.patch("/api/v1/{job_type}/{job_id}/payments/{payment_id}/reject",
              response_model=PaymentResponse)
def reject_payment(
    job_type: str,
    job_id: int,
    payment_id: int,
    payload: PaymentReject,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager
    )),
):
    payment = _get_payment(payment_id, job_type, job_id, db)

    if payment.status not in (PaymentStatus.requested, PaymentStatus.approved):
        raise HTTPException(status_code=422, detail=f"Cannot reject a payment with status '{payment.status}'")

    payment.status = PaymentStatus.rejected
    payment.rejected_by = current_user.id
    payment.rejected_at = datetime.now(timezone.utc)
    payment.rejection_reason = payload.rejection_reason
    payment.version += 1
    db.commit()
    db.refresh(payment)
    return payment


@router.patch("/api/v1/{job_type}/{job_id}/payments/{payment_id}/execute",
              response_model=PaymentResponse)
def execute_payment(
    job_type: str,
    job_id: int,
    payment_id: int,
    payload: PaymentExecute,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.accountant, UserRole.accounts_executive
    )),
):
    payment = _get_payment(payment_id, job_type, job_id, db)

    if payment.status != PaymentStatus.approved:
        raise HTTPException(status_code=422, detail="Payment must be approved before execution")

    payment.status = PaymentStatus.executed
    payment.execution_mode = payload.execution_mode
    payment.transaction_reference = payload.transaction_reference
    payment.executed_by = current_user.id
    payment.executed_at = datetime.now(timezone.utc)
    payment.version += 1
    db.commit()
    db.refresh(payment)

    # Update paid and balance on the job
    _update_job_financials(payment, db)

    return payment


@router.get("/api/v1/{job_type}/{job_id}/payments",
            response_model=List[PaymentResponse])
def list_payments(
    job_type: str,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Payment).filter(
        Payment.job_type == job_type,
        Payment.job_id == job_id,
    ).order_by(Payment.created_at.desc()).all()


def _get_payment(payment_id: int, job_type: str, job_id: int, db: Session) -> Payment:
    payment = db.query(Payment).filter(
        Payment.id == payment_id,
        Payment.job_type == job_type,
        Payment.job_id == job_id,
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


def _update_job_financials(payment: Payment, db: Session):
    from app.models.installation import InstallationJob
    from app.models.payment import PaymentStatus

    if payment.job_type != "installation":
        return

    job = db.query(InstallationJob).filter(InstallationJob.id == payment.job_id).first()
    if not job:
        return

    total_executed = db.query(func.sum(Payment.amount)).filter(
        Payment.job_type == payment.job_type,
        Payment.job_id == payment.job_id,
        Payment.status == PaymentStatus.executed,
    ).scalar() or 0

    job.paid = total_executed
    if job.job_budget:
        job.balance = job.job_budget - total_executed
    job.version += 1
    db.commit()
