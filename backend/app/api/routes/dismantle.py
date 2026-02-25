from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel, field_validator
from datetime import date
from decimal import Decimal
from app.core.database import get_db
from app.models.dismantle_visit import DismantleVisit, DismantleOutcome
from app.models.dismantle_job import DismantleJob
from app.models.installation import WccStatus
from app.models.user import User, UserRole
from app.services.job_service import create_job, update_job, enrich_job
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["dismantle"])


class DismantleVisitCreate(BaseModel):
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

    @field_validator("ckt_id")
    @classmethod
    def normalise_ckt(cls, v: str) -> str:
        return v.replace("\u00a0", "").strip().upper()


class DismantleVisitUpdate(BaseModel):
    status: Optional[str] = None
    customer: Optional[str] = None
    permission_date: Optional[date] = None
    completion_date: Optional[date] = None
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    state: Optional[str] = None
    lc: Optional[str] = None
    outcome: Optional[DismantleOutcome] = None
    tx_copy: Optional[str] = None
    client_po_number: Optional[str] = None
    base_budget: Optional[Decimal] = None


class DismantleJobCreate(BaseModel):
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
    source_visit_id: Optional[int] = None

    @field_validator("ckt_id")
    @classmethod
    def normalise_ckt(cls, v: str) -> str:
        return v.replace("\u00a0", "").strip().upper()


class DismantleJobUpdate(BaseModel):
    status: Optional[str] = None
    customer: Optional[str] = None
    permission_date: Optional[date] = None
    completion_date: Optional[date] = None
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    state: Optional[str] = None
    lc: Optional[str] = None
    wcc: Optional[WccStatus] = None
    scrap_value: Optional[Decimal] = None
    client_po_number: Optional[str] = None
    base_budget: Optional[Decimal] = None


def _apply_visit_completion_defaults(job: DismantleVisit, update_data: dict) -> dict:
    first_completion = "completion_date" in update_data and not job.completion_date
    if not first_completion:
        return update_data
    outcome = update_data.get("outcome") or job.outcome or DismantleOutcome.asset_tx
    update_data["outcome"] = outcome
    if "tx_copy" not in update_data:
        update_data["tx_copy"] = "pending" if outcome == DismantleOutcome.asset_tx else "NA"
    return update_data


def _apply_outcome_change(job: DismantleVisit, update_data: dict) -> dict:
    if "outcome" in update_data and "completion_date" not in update_data:
        outcome = update_data["outcome"]
        if "tx_copy" not in update_data:
            update_data["tx_copy"] = "pending" if outcome == DismantleOutcome.asset_tx else "NA"
    return update_data


def _auto_create_dismantle_job(visit: DismantleVisit, current_user, db: Session):
    existing = db.query(DismantleJob).filter(
        DismantleJob.source_visit_id == visit.id
    ).first()
    if existing:
        return existing

    job = DismantleJob(
        project_id=visit.project_id,
        sub_project_id=visit.sub_project_id,
        ckt_id=visit.ckt_id,
        customer=visit.customer,
        height_m=visit.height_m,
        address=visit.address,
        state=visit.state,
        lc=visit.lc,
        receiving_date=visit.completion_date or visit.receiving_date,
        status="Permission Awaited",
        paid=0,
        source_visit_id=visit.id,
        created_by=current_user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/api/v1/dismantle-visits")
def list_dismantle_visits(
    project_id: Optional[int] = None,
    sub_project_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(DismantleVisit)

    if current_user.role in (UserRole.coordinator_main, UserRole.coordinator_reporting):
        from app.models.project import UserProjectAssignment
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        if assignment:
            query = query.filter(DismantleVisit.project_id == assignment.project_id)

    if project_id:
        query = query.filter(DismantleVisit.project_id == project_id)

    if sub_project_id:
        query = query.filter(DismantleVisit.sub_project_id == sub_project_id)

    if status:
        query = query.filter(DismantleVisit.status == status)

    return [
        enrich_job(j, "dismantle_visit", db)
        for j in query.order_by(DismantleVisit.created_at.desc()).all()
    ]


@router.get("/api/v1/dismantle-jobs")
def list_dismantle_jobs(
    project_id: Optional[int] = None,
    sub_project_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(DismantleJob)

    if current_user.role in (UserRole.coordinator_main, UserRole.coordinator_reporting):
        from app.models.project import UserProjectAssignment
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        if assignment:
            query = query.filter(DismantleJob.project_id == assignment.project_id)

    if project_id:
        query = query.filter(DismantleJob.project_id == project_id)

    if sub_project_id:
        query = query.filter(DismantleJob.sub_project_id == sub_project_id)

    if status:
        query = query.filter(DismantleJob.status == status)

    return [
        enrich_job(j, "dismantle_job", db)
        for j in query.order_by(DismantleJob.created_at.desc()).all()
    ]