from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import date

from app.core.database import get_db
from app.models.project import Project, SubProject, SubProjectType, UserProjectAssignment
from app.models.installation import InstallationJob
from app.models.audit_job import AuditJob
from app.models.cm_job import CmJob
from app.models.dismantle_job import DismantleJob
from app.models.user import User, UserRole
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["projects"])


# ── Schemas ─────────────────────────────────────────────

class ProjectCreate(BaseModel):
    name: str


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    status: str

    class Config:
        from_attributes = True


class SubProjectCreate(BaseModel):
    name: str
    type: SubProjectType = SubProjectType.bulk
    start_date: Optional[date] = None
    client_po_number: Optional[str] = None


class SubProjectUpdate(BaseModel):
    name: Optional[str] = None
    start_date: Optional[date] = None
    client_po_number: Optional[str] = None


class SubProjectResponse(BaseModel):
    id: int
    project_id: int
    name: str
    type: SubProjectType
    start_date: Optional[date]
    client_po_number: Optional[str]

    class Config:
        from_attributes = True


# ── Role-aware Projects Endpoint ───────────────────────

@router.get("/api/v1/projects/my", response_model=List[ProjectResponse])
def get_my_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.ceo,
        UserRole.admin,
        UserRole.manager,
        UserRole.accountant,
        UserRole.accounts_executive,
        UserRole.project_manager,
        UserRole.coordinator_main,
        UserRole.coordinator_reporting,
    )),
):
    full_access_roles = {
        UserRole.ceo,
        UserRole.admin,
        UserRole.manager,
        UserRole.accountant,
        UserRole.accounts_executive,
    }

    if current_user.role in full_access_roles:
        return db.query(Project).order_by(Project.name).all()

    assignments = db.query(UserProjectAssignment).filter(
        UserProjectAssignment.user_id == current_user.id
    ).all()

    project_ids = [a.project_id for a in assignments]

    return db.query(Project).filter(
        Project.id.in_(project_ids)
    ).order_by(Project.name).all()


# ── Standard Project Routes ─────────────────────────────

@router.post("/api/v1/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin)),
):
    project = Project(
        name=payload.name,
        status="active",
        created_by=current_user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    adhoc = SubProject(
        project_id=project.id,
        name="Individual Sites",
        type=SubProjectType.adhoc,
    )
    db.add(adhoc)
    db.commit()

    return project


@router.get("/api/v1/projects", response_model=List[ProjectResponse])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Project).order_by(Project.name).all()


@router.get("/api/v1/projects/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


# ── Sub-projects ───────────────────────────────────────

@router.post("/api/v1/projects/{project_id}/sub-projects",
             response_model=SubProjectResponse,
             status_code=status.HTTP_201_CREATED)
def create_sub_project(
    project_id: int,
    payload: SubProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    sub = SubProject(
        project_id=project_id,
        name=payload.name,
        type=payload.type,
        start_date=payload.start_date,
        client_po_number=payload.client_po_number,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/api/v1/projects/{project_id}/sub-projects",
            response_model=List[SubProjectResponse])
def list_sub_projects(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(SubProject).filter(
        SubProject.project_id == project_id
    ).order_by(SubProject.created_at.desc()).all()


@router.patch("/api/v1/projects/{project_id}/sub-projects/{sub_id}",
              response_model=SubProjectResponse)
def update_sub_project(
    project_id: int,
    sub_id: int,
    payload: SubProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    sub = db.query(SubProject).filter(
        SubProject.id == sub_id,
        SubProject.project_id == project_id,
    ).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Sub-project not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(sub, field, value)
    sub.version += 1
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/api/v1/projects/{project_id}/jobs")
def get_project_jobs(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    full_access_roles = {
        UserRole.ceo,
        UserRole.admin,
        UserRole.manager,
        UserRole.accountant,
        UserRole.accounts_executive,
    }

    if current_user.role not in full_access_roles:
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == current_user.id,
            UserProjectAssignment.project_id == project_id,
            UserProjectAssignment.is_active == True,
        ).first()

        if not assignment:
            raise HTTPException(status_code=403, detail="Not authorized")

    installation_count = db.query(InstallationJob).filter(
        InstallationJob.project_id == project_id
    ).count()

    audit_count = db.query(AuditJob).filter(
        AuditJob.project_id == project_id
    ).count()

    cm_count = db.query(CmJob).filter(
        CmJob.project_id == project_id
    ).count()

    dismantle_count = db.query(DismantleJob).filter(
        DismantleJob.project_id == project_id
    ).count()

    return {
        "project": {
            "id": project.id,
            "name": project.name,
            "status": project.status,
        },
        "counts": {
            "installation": installation_count,
            "audit": audit_count,
            "cm": cm_count,
            "dismantle": dismantle_count,
        }
    }

