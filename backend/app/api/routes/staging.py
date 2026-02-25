from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel, field_validator
from datetime import date
from decimal import Decimal
from app.core.database import get_db
from app.models.staged import StagedAudit, StagedCm, StagedDismantle, StagedStatus
from app.models.installation import InstallationJob
from app.models.audit_job import AuditJob
from app.models.cm_job import CmJob
from app.models.dismantle_visit import DismantleVisit
from app.models.project import Project, SubProject
from app.models.user import User, UserRole
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["staging"])

JOB_TYPE_MAP = {
    "installation": (None, InstallationJob),
    "audit":        (StagedAudit, AuditJob),
    "cm":           (StagedCm, CmJob),
    "dismantle":    (StagedDismantle, DismantleVisit),
}


class StagedSiteRow(BaseModel):
    ckt_id: str
    customer: Optional[str] = None
    height_m: Optional[Decimal] = None
    address: Optional[str] = None
    state: Optional[str] = None
    lc: Optional[str] = None
    receiving_date: date

    @field_validator("ckt_id")
    @classmethod
    def normalise_ckt(cls, v: str) -> str:
        return v.replace("\u00a0", "").strip().upper()


class StagedSiteBulk(BaseModel):
    sites: List[StagedSiteRow]


class PromoteResult(BaseModel):
    promoted: int
    skipped: int
    skipped_ckts: List[str]


def _get_staged_model(job_type: str):
    if job_type not in JOB_TYPE_MAP:
        raise HTTPException(status_code=422, detail=f"Invalid job type '{job_type}'. Must be one of: installation, audit, cm, dismantle")
    return JOB_TYPE_MAP[job_type]


def _get_sub_project(project_id: int, sub_id: int, db: Session) -> SubProject:
    sub = db.query(SubProject).filter(
        SubProject.id == sub_id,
        SubProject.project_id == project_id,
    ).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Sub-project not found")
    return sub


@router.post("/api/v1/projects/{project_id}/sub-projects/{sub_id}/stage/{job_type}",
             status_code=status.HTTP_201_CREATED)
def stage_sites(
    project_id: int,
    sub_id: int,
    job_type: str,
    payload: StagedSiteBulk,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager,
        UserRole.project_manager, UserRole.coordinator_main
    )),
):
    staged_model, _ = _get_staged_model(job_type)
    sub = _get_sub_project(project_id, sub_id, db)

    if job_type == "installation":
        # Installation goes directly to jobs, no staging table
        raise HTTPException(status_code=422, detail="Installation sites are added directly, not staged")

    created = []
    skipped = []

    for row in payload.sites:
        # Check for duplicate ckt_id in staging
        existing = db.query(staged_model).filter(
            staged_model.ckt_id == row.ckt_id,
            staged_model.sub_project_id == sub_id,
        ).first()
        if existing:
            skipped.append(row.ckt_id)
            continue

        site = staged_model(
            sub_project_id=sub_id,
            ckt_id=row.ckt_id,
            customer=row.customer,
            height_m=row.height_m,
            address=row.address,
            state=row.state,
            lc=row.lc,
            import_date=row.receiving_date,
            imported_by=current_user.id,
            status=StagedStatus.staged,
        )
        db.add(site)
        created.append(row.ckt_id)

    db.commit()

    return {
        "staged": len(created),
        "skipped": len(skipped),
        "skipped_ckts": skipped,
        "message": f"{len(created)} sites staged, {len(skipped)} skipped (duplicates)"
    }


@router.get("/api/v1/projects/{project_id}/sub-projects/{sub_id}/staged/{job_type}")
def list_staged(
    project_id: int,
    sub_id: int,
    job_type: str,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    staged_model, _ = _get_staged_model(job_type)
    if job_type == "installation":
        raise HTTPException(status_code=422, detail="Installation has no staging")

    _get_sub_project(project_id, sub_id, db)

    query = db.query(staged_model).filter(staged_model.sub_project_id == sub_id)
    if status:
        query = query.filter(staged_model.status == status)
    return query.order_by(staged_model.created_at).all()


@router.post("/api/v1/projects/{project_id}/sub-projects/{sub_id}/staged/{job_type}/{staged_id}/promote")
def promote_site(
    project_id: int,
    sub_id: int,
    job_type: str,
    staged_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.project_manager
    )),
):
    staged_model, job_model = _get_staged_model(job_type)
    if job_type == "installation":
        raise HTTPException(status_code=422, detail="Installation has no staging")

    sub = _get_sub_project(project_id, sub_id, db)

    staged = db.query(staged_model).filter(
        staged_model.id == staged_id,
        staged_model.sub_project_id == sub_id,
    ).first()
    if not staged:
        raise HTTPException(status_code=404, detail="Staged site not found")
    if staged.status == StagedStatus.promoted:
        raise HTTPException(status_code=422, detail="Site already promoted")

    job = job_model(
        project_id=project_id,
        sub_project_id=sub_id,
        ckt_id=staged.ckt_id,
        customer=staged.customer,
        height_m=staged.height_m,
        address=staged.address,
        state=staged.state,
        lc=staged.lc,
        receiving_date=staged.import_date,
        source_staged_id=staged.id,
        status="Permission Awaited",
        paid=0,
        created_by=current_user.id,
    )
    db.add(job)

    staged.status = StagedStatus.promoted
    staged.promoted_by = current_user.id
    from datetime import datetime, timezone
    staged.promoted_at = datetime.now(timezone.utc)
    staged.promoted_job_id = None  # will update after flush

    db.flush()
    staged.promoted_job_id = job.id
    db.commit()

    return {"promoted_job_id": job.id, "ckt_id": staged.ckt_id, "job_type": job_type}


@router.post("/api/v1/projects/{project_id}/sub-projects/{sub_id}/staged/{job_type}/promote-all")
def promote_all(
    project_id: int,
    sub_id: int,
    job_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo, UserRole.admin, UserRole.manager, UserRole.project_manager
    )),
):
    staged_model, job_model = _get_staged_model(job_type)
    if job_type == "installation":
        raise HTTPException(status_code=422, detail="Installation has no staging")

    sub = _get_sub_project(project_id, sub_id, db)

    pending = db.query(staged_model).filter(
        staged_model.sub_project_id == sub_id,
        staged_model.status == StagedStatus.staged,
    ).all()

    if not pending:
        raise HTTPException(status_code=422, detail="No staged sites to promote")

    promoted = []
    skipped = []

    for staged in pending:
        # Check for duplicate ckt_id in jobs table
        existing = db.query(job_model).filter(
            job_model.ckt_id == staged.ckt_id,
            job_model.project_id == project_id,
        ).first()
        if existing:
            skipped.append(staged.ckt_id)
            continue

        job = job_model(
            project_id=project_id,
            sub_project_id=sub_id,
            ckt_id=staged.ckt_id,
            customer=staged.customer,
            height_m=staged.height_m,
            address=staged.address,
            state=staged.state,
            lc=staged.lc,
            receiving_date=staged.import_date,
            source_staged_id=staged.id,
            status="Permission Awaited",
            paid=0,
            created_by=current_user.id,
        )
        db.add(job)
        db.flush()

        staged.status = StagedStatus.promoted
        staged.promoted_by = current_user.id
        from datetime import datetime, timezone
        staged.promoted_at = datetime.now(timezone.utc)
        staged.promoted_job_id = job.id
        promoted.append(staged.ckt_id)

    db.commit()

    return {
        "promoted": len(promoted),
        "skipped": len(skipped),
        "skipped_ckts": skipped,
        "message": f"{len(promoted)} sites promoted, {len(skipped)} skipped (duplicate CKT IDs)"
    }
