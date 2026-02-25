from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql import func
from app.models.installation import InstallationJob, WccStatus
from app.models.user import User, UserRole
from app.schemas.installation import InstallationJobCreate, InstallationJobUpdate

USER_CONTROLLED_STATUSES = {"Hold", "Cancelled", "Rectification"}
LOCKED_AFTER_PERMISSION = {"receiving_date", "permission_date"}
LOCKED_AFTER_COMPLETION = {"receiving_date", "permission_date", "ckt_id", "height_m"}


def validate_and_create(payload: InstallationJobCreate, current_user: User, db: Session) -> InstallationJob:
    project_id = _resolve_project_id(payload, current_user, db)

    job = InstallationJob(
        project_id=project_id,
        sub_project_id=payload.sub_project_id,
        ckt_id=payload.ckt_id,
        customer=payload.customer,
        status="Permission Awaited",
        receiving_date=payload.receiving_date,
        height_m=payload.height_m,
        address=payload.address,
        city=payload.city,
        lc=payload.lc,
        client_po_number=payload.client_po_number,
        paid=0,
        created_by=current_user.id,
    )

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


def validate_and_update(job: InstallationJob, payload: InstallationJobUpdate, current_user: User, db: Session) -> InstallationJob:
    update_data = payload.model_dump(exclude_unset=True)

    requested_status = update_data.pop("status", None)
    if requested_status:
        _validate_manual_status(job, requested_status)
        for field, value in update_data.items():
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

    if completion and not job.wcc and "wcc" not in update_data:
        update_data["wcc"] = WccStatus.pending

    for field, value in update_data.items():
        setattr(job, field, value)

    if "base_budget" in update_data:
        job.job_budget = _compute_job_budget(job, db)
        if job.paid:
            job.balance = job.job_budget - job.paid

    new_status = _compute_status(permission, completion, job.status)
    was_completed = job.status == "Completed"
    job.status = new_status
    job.version += 1
    db.commit()
    db.refresh(job)

    # Auto-create invoice on first completion — no PO required
    if new_status == "Completed" and not was_completed:
        _auto_create_invoice(job, current_user, db)

    return job


def _auto_create_invoice(job: InstallationJob, current_user: User, db: Session):
    from app.models.invoice import Invoice, InvoiceType, InvoiceStatus

    existing = db.query(Invoice).filter(
        Invoice.job_type == "installation",
        Invoice.job_id == job.id,
    ).first()

    if existing:
        return

    invoice = Invoice(
        invoice_type=InvoiceType.installation,
        job_type="installation",
        job_id=job.id,
        status=InvoiceStatus.pending,
        created_by=current_user.id,
    )
    db.add(invoice)
    db.commit()


def _compute_job_budget(job: InstallationJob, db: Session):
    from app.models.surcharge import Surcharge
    from app.models.payment import PaymentStatus

    approved_surcharges = db.query(func.sum(Surcharge.amount)).filter(
        Surcharge.job_type == "installation",
        Surcharge.job_id == job.id,
        Surcharge.client_approval == True,
        Surcharge.status.in_([PaymentStatus.approved, PaymentStatus.executed]),
    ).scalar() or 0

    return job.base_budget + approved_surcharges


def _validate_manual_status(job: InstallationJob, requested_status: str):
    if requested_status not in USER_CONTROLLED_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"Status '{requested_status}' is system-controlled and cannot be set manually",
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


def _compute_status(permission_date, completion_date, current_status: str) -> str:
    if completion_date:
        return "Completed"
    if permission_date:
        return "Open"
    if current_status in USER_CONTROLLED_STATUSES:
        return current_status
    return "Permission Awaited"


def _resolve_project_id(payload: InstallationJobCreate, current_user: User, db: Session) -> int:
    from app.models.project import UserProjectAssignment, SubProject

    if payload.project_id:
        return payload.project_id

    if payload.sub_project_id:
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

    raise HTTPException(status_code=422, detail="project_id could not be resolved — provide project_id or sub_project_id")
