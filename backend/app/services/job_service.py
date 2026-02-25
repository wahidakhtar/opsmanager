from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql import func
from app.models.user import User, UserRole

USER_CONTROLLED_STATUSES = {"Hold", "Cancelled", "Rectification"}
LOCKED_AFTER_PERMISSION = {"receiving_date", "permission_date"}
LOCKED_AFTER_COMPLETION = {"receiving_date", "permission_date", "ckt_id", "height_m"}

RECTIFICATION_JOB_TYPES = {"cm"}
WCC_JOB_TYPES = {"installation", "cm", "dismantle_job"}
INVOICED_JOB_TYPES = {"installation", "cm", "dismantle_job", "audit"}

# Fields that auto-set to 'pending' on completion
REPORT_FIELDS = {
    "audit": ["audit_report_status"],
    "cm": ["cm_report"],
}


def create_job(model_class, job_type: str, payload, current_user: User, db: Session):
    project_id = _resolve_project_id(payload, current_user, db)

    fields = payload.model_dump(exclude_unset=False)
    job = model_class(project_id=project_id, **{
        k: v for k, v in fields.items()
        if hasattr(model_class, k) and k != "project_id"
    })
    job.project_id = project_id
    job.status = "Permission Awaited"
    job.paid = 0
    job.created_by = current_user.id

    db.add(job)
    try:
        db.commit()
        db.refresh(job)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"CKT ID '{payload.ckt_id}' already exists in this project",
        )
    return job


def update_job(job, job_type: str, payload, current_user: User, db: Session):
    update_data = payload.model_dump(exclude_unset=True)

    requested_status = update_data.pop("status", None)
    if requested_status:
        _validate_manual_status(job, requested_status, job_type)
        for field, value in update_data.items():
            if hasattr(job, field):
                setattr(job, field, value)
        job.status = requested_status
        job.version += 1
        db.commit()
        db.refresh(job)
        return job

    if job.permission_date and any(k in update_data for k in LOCKED_AFTER_PERMISSION):
        raise HTTPException(status_code=422, detail="Receiving date and permission date cannot be changed once permission is granted")

    if job.completion_date and any(k in update_data for k in LOCKED_AFTER_COMPLETION):
        raise HTTPException(status_code=422, detail="Structural fields cannot be changed after completion")

    receiving  = update_data.get("receiving_date",  job.receiving_date)
    permission = update_data.get("permission_date", job.permission_date)
    completion = update_data.get("completion_date", job.completion_date)

    if receiving and permission and permission < receiving:
        raise HTTPException(status_code=422, detail="Permission date cannot be before receiving date")
    if permission and completion and completion < permission:
        raise HTTPException(status_code=422, detail="Completion date cannot be before permission date")

    first_completion = "completion_date" in update_data and not job.completion_date

    # Auto-set WCC to pending on completion
    if job_type in WCC_JOB_TYPES and completion and not getattr(job, "wcc", None) and "wcc" not in update_data:
        from app.models.installation import WccStatus
        update_data["wcc"] = WccStatus.pending

    # Auto-set report fields to pending on completion
    if first_completion and job_type in REPORT_FIELDS:
        for field in REPORT_FIELDS[job_type]:
            if not getattr(job, field, None) and field not in update_data:
                update_data[field] = "pending"

    for field, value in update_data.items():
        if hasattr(job, field):
            setattr(job, field, value)

    if "base_budget" in update_data:
        job.job_budget = _compute_job_budget(job, job_type, db)
        if job.paid:
            job.balance = job.job_budget - job.paid

    new_status = _compute_status(permission, completion, job.status, job_type)
    job.status = new_status
    job.version += 1
    db.commit()
    db.refresh(job)

    if first_completion and job_type in INVOICED_JOB_TYPES:
        _auto_create_invoice(job, job_type, current_user, db)

    return job


def enrich_job(job, job_type: str, db: Session) -> dict:
    from app.models.refund import Refund
    from app.models.payment import PaymentStatus

    refunds_received = db.query(func.sum(Refund.amount)).filter(
        Refund.job_type == job_type,
        Refund.job_id == job.id,
        Refund.status == PaymentStatus.executed,
    ).scalar() or 0

    data = {c.name: getattr(job, c.name) for c in job.__table__.columns}
    data["refunds_received"] = refunds_received
    data["net_paid"] = float(job.paid or 0) - float(refunds_received)
    if job.job_budget:
        data["balance"] = float(job.job_budget) - data["net_paid"]
    return data


def _auto_create_invoice(job, job_type: str, current_user: User, db: Session):
    from app.models.invoice import Invoice, InvoiceStatus

    invoice_type_map = {
        "installation": "installation",
        "audit": "audit",
        "cm": "cm",
        "dismantle_job": "dismantle",
    }

    existing = db.query(Invoice).filter(
        Invoice.job_type == job_type,
        Invoice.job_id == job.id,
    ).first()
    if existing:
        return

    invoice = Invoice(
        invoice_type=invoice_type_map[job_type],
        job_type=job_type,
        job_id=job.id,
        status=InvoiceStatus.pending,
        created_by=current_user.id,
    )
    db.add(invoice)
    db.commit()


def _compute_job_budget(job, job_type: str, db: Session):
    from app.models.surcharge import Surcharge
    from app.models.payment import PaymentStatus

    approved_surcharges = db.query(func.sum(Surcharge.amount)).filter(
        Surcharge.job_type == job_type,
        Surcharge.job_id == job.id,
        Surcharge.client_approval == True,
        Surcharge.status.in_([PaymentStatus.approved, PaymentStatus.executed]),
    ).scalar() or 0

    return job.base_budget + approved_surcharges


def _validate_manual_status(job, requested_status: str, job_type: str):
    allowed_user_statuses = {"Hold", "Cancelled"}
    if job_type in RECTIFICATION_JOB_TYPES:
        allowed_user_statuses.add("Rectification")

    if requested_status not in allowed_user_statuses:
        raise HTTPException(
            status_code=422,
            detail=f"Status '{requested_status}' is system-controlled or not allowed for this job type",
        )

    if requested_status in ("Hold", "Cancelled"):
        if job.status not in {"Permission Awaited", "Open", "Hold"}:
            raise HTTPException(
                status_code=422,
                detail=f"Cannot set '{requested_status}' from current status '{job.status}'",
            )
    elif requested_status == "Rectification":
        if job.status != "Completed":
            raise HTTPException(
                status_code=422,
                detail="Cannot set 'Rectification' — job is not yet Completed",
            )


def _compute_status(permission_date, completion_date, current_status: str, job_type: str) -> str:
    if completion_date:
        return "Completed"
    if permission_date:
        return "Open"
    if current_status in USER_CONTROLLED_STATUSES:
        return current_status
    return "Permission Awaited"


def _resolve_project_id(payload, current_user: User, db: Session) -> int:
    from app.models.project import UserProjectAssignment, SubProject

    if getattr(payload, "project_id", None):
        return payload.project_id

    if getattr(payload, "sub_project_id", None):
        sp = db.query(SubProject).filter(SubProject.id == payload.sub_project_id).first()
        if not sp:
            raise HTTPException(status_code=404, detail="Sub-project not found")
        return sp.project_id

    if current_user.role == UserRole.coordinator_main:
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        if not assignment:
            raise HTTPException(status_code=403, detail="No project assigned to your account")
        return assignment.project_id

    raise HTTPException(status_code=422, detail="project_id could not be resolved")
