from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.models.fe_assignment import JobFeAssignment
from app.models.user import User, UserRole
from app.schemas.fe_assignment import FeAssignmentCreate, FeAssignmentDeactivate, FeAssignmentResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["fe assignments"])


@router.post("/api/v1/{job_type}/{job_id}/fe-assignments",
             response_model=FeAssignmentResponse,
             status_code=status.HTTP_201_CREATED)
def assign_fe(
    job_type: str,
    job_id: int,
    payload: FeAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    # Only one active FE per job at a time
    existing_active = db.query(JobFeAssignment).filter(
        JobFeAssignment.job_type == job_type,
        JobFeAssignment.job_id == job_id,
        JobFeAssignment.is_active == True,
    ).first()

    if existing_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="There is already an active FE on this job. Mark them inactive before assigning a new one.",
        )

    assignment = JobFeAssignment(
        job_type=job_type,
        job_id=job_id,
        fe_id=payload.fe_id,
        work_description=payload.work_description,
        assigned_at=payload.assigned_at,
        assigned_by=current_user.id,
        is_active=True,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.patch("/api/v1/{job_type}/{job_id}/fe-assignments/{assignment_id}/deactivate",
              response_model=FeAssignmentResponse)
def deactivate_fe(
    job_type: str,
    job_id: int,
    assignment_id: int,
    payload: FeAssignmentDeactivate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.coordinator_main, UserRole.project_manager
    )),
):
    assignment = db.query(JobFeAssignment).filter(
        JobFeAssignment.id == assignment_id,
        JobFeAssignment.job_type == job_type,
        JobFeAssignment.job_id == job_id,
    ).first()

    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")

    if not assignment.is_active:
        raise HTTPException(status_code=422, detail="FE is already inactive")

    assignment.final_cost = payload.final_cost
    assignment.is_active = False
    db.commit()
    db.refresh(assignment)

    # Auto-generate refund if payments exceed final_cost
    _check_and_create_refund(assignment, current_user, db)

    return assignment


@router.get("/api/v1/{job_type}/{job_id}/fe-assignments",
            response_model=List[FeAssignmentResponse])
def list_fe_assignments(
    job_type: str,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(JobFeAssignment).filter(
        JobFeAssignment.job_type == job_type,
        JobFeAssignment.job_id == job_id,
    ).order_by(JobFeAssignment.assigned_at).all()


def _check_and_create_refund(assignment: JobFeAssignment, current_user: User, db: Session):
    from app.models.payment import Payment
    from app.models.refund import Refund

    executed_payments = db.query(Payment).filter(
        Payment.job_type == assignment.job_type,
        Payment.job_id == assignment.job_id,
        Payment.fe_id == assignment.fe_id,
        Payment.status == "executed",
    ).all()

    total_paid = sum(p.amount for p in executed_payments)

    if total_paid > assignment.final_cost:
        refund_amount = total_paid - assignment.final_cost
        refund = Refund(
            job_type=assignment.job_type,
            job_id=assignment.job_id,
            fe_id=assignment.fe_id,
            amount=refund_amount,
            reason="Auto-generated: payments exceed final cost on FE deactivation",
            status="requested",
            requested_by=current_user.id,
        )
        db.add(refund)
        db.commit()
