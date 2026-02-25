from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timezone
from app.core.database import get_db
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.project import UserProjectAssignment, Project
from app.schemas.user import UserCreate, UserUpdate, UserResponse, ProjectAssignmentCreate, ProjectAssignmentResponse
from app.api.dependencies.auth import get_current_user, require_roles

router = APIRouter(tags=["users"])

# Assignment hierarchy — who can assign whom
CAN_ASSIGN = {
    "ceo":                  {"manager", "accountant", "accounts_executive", "project_manager", "coordinator_main", "coordinator_reporting"},
    "admin":                {"manager", "accountant", "accounts_executive", "project_manager", "coordinator_main", "coordinator_reporting"},
    "manager":              {"accountant", "accounts_executive", "project_manager", "coordinator_main", "coordinator_reporting"},
    "accountant":           {"accounts_executive"},
    "project_manager":      {"coordinator_main", "coordinator_reporting"},
    "coordinator_main":     {"coordinator_reporting"},
    "accounts_executive":   set(),
    "coordinator_reporting": set(),
}



@router.post("/api/v1/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin)),
):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/api/v1/users")
def list_users(
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    users = query.order_by(User.name).all()

    result = []
    for user in users:
        assignment = db.query(UserProjectAssignment).filter(
            UserProjectAssignment.user_id == user.id,
            UserProjectAssignment.is_active == True,
        ).first()
        result.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "project_id": assignment.project_id if assignment else None,
            "assignment_id": assignment.id if assignment else None,
        })
    return result


@router.get("/api/v1/users/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/api/v1/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin)),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Prevent self-deactivation
    if user_id == current_user.id and payload.is_active is False:
        raise HTTPException(status_code=422, detail="Cannot deactivate your own account")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user


@router.post("/api/v1/users/{user_id}/assignments",
             response_model=ProjectAssignmentResponse,
             status_code=status.HTTP_201_CREATED)
def assign_to_project(
    user_id: int,
    payload: ProjectAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate assignment hierarchy
    allowed = CAN_ASSIGN.get(current_user.role.value, set())
    if user.role.value not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Your role '{current_user.role}' cannot assign role '{user.role}'"
        )

    # Deactivate all other active assignments for this user
    db.query(UserProjectAssignment).filter(
        UserProjectAssignment.user_id == user_id,
        UserProjectAssignment.project_id != payload.project_id,
        UserProjectAssignment.is_active == True,
    ).update({"is_active": False})

    # Reactivate if assignment already exists, else create
    assignment = db.query(UserProjectAssignment).filter(
        UserProjectAssignment.user_id == user_id,
        UserProjectAssignment.project_id == payload.project_id,
    ).first()

    if assignment:
        assignment.is_active = True
        assignment.assigned_by = current_user.id
    else:
        assignment = UserProjectAssignment(
            user_id=user_id,
            project_id=payload.project_id,
            assigned_by=current_user.id,
            is_active=True,
        )
        db.add(assignment)

    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("/api/v1/users/{user_id}/assignments",
            response_model=List[ProjectAssignmentResponse])
def list_assignments(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    return db.query(UserProjectAssignment).filter(
        UserProjectAssignment.user_id == user_id,
    ).order_by(UserProjectAssignment.created_at.desc()).all()


@router.delete("/api/v1/users/{user_id}/assignments/{assignment_id}",
               status_code=status.HTTP_204_NO_CONTENT)
def deactivate_assignment(
    user_id: int,
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ceo, UserRole.admin, UserRole.manager)),
):
    assignment = db.query(UserProjectAssignment).filter(
        UserProjectAssignment.id == assignment_id,
        UserProjectAssignment.user_id == user_id,
    ).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    assignment.is_active = False
    db.commit()
