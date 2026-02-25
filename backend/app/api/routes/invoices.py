from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.models.invoice import Invoice, InvoiceStatus
from app.models.user import User, UserRole
from app.schemas.invoice import InvoiceUpdate, InvoiceResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["invoices"])

VALID_TRANSITIONS = {
    InvoiceStatus.pending:       {InvoiceStatus.drafted},
    InvoiceStatus.drafted:       {InvoiceStatus.raised},
    InvoiceStatus.raised:        {InvoiceStatus.rectification, InvoiceStatus.credited, InvoiceStatus.overdue},
    InvoiceStatus.rectification: {InvoiceStatus.drafted},
    InvoiceStatus.credited:      set(),
    InvoiceStatus.overdue:       {InvoiceStatus.credited},
}


@router.get("/api/v1/{job_type}/{job_id}/invoice", response_model=InvoiceResponse)
def get_invoice(
    job_type: str,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = db.query(Invoice).filter(
        Invoice.job_type == job_type,
        Invoice.job_id == job_id,
    ).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


@router.patch("/api/v1/{job_type}/{job_id}/invoice", response_model=InvoiceResponse)
def update_invoice(
    job_type: str,
    job_id: int,
    payload: InvoiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.accountant, UserRole.manager
    )),
):
    invoice = db.query(Invoice).filter(
        Invoice.job_type == job_type,
        Invoice.job_id == job_id,
    ).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    update_data = payload.model_dump(exclude_unset=True)

    if "status" in update_data:
        new_status = update_data["status"]
        allowed = VALID_TRANSITIONS.get(invoice.status, set())
        if new_status not in allowed:
            raise HTTPException(
                status_code=422,
                detail=f"Cannot transition invoice from '{invoice.status}' to '{new_status}'"
            )
        if new_status == InvoiceStatus.drafted and not (update_data.get("invoice_number") or invoice.invoice_number):
            raise HTTPException(status_code=422, detail="Invoice number is required to mark as drafted")
        if new_status == InvoiceStatus.credited and not (update_data.get("payment_received_date") or invoice.payment_received_date):
            raise HTTPException(status_code=422, detail="Payment received date is required to mark as credited")

    for field, value in update_data.items():
        setattr(invoice, field, value)

    invoice.version += 1
    db.commit()
    db.refresh(invoice)
    return invoice


@router.get("/api/v1/invoices", response_model=List[InvoiceResponse])
def list_invoices(
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Invoice)
    if status:
        query = query.filter(Invoice.status == status)
    return query.order_by(Invoice.created_at.desc()).all()
