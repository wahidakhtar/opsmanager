#!/usr/bin/env python3
# dev_seed.py — idempotent dev seeder for all domains (Audit/CM/Installation/Dismantle/Broadband)

from app.core.database import SessionLocal
from app.models.project import Project, SubProject, SubProjectType
from app.models.user import User
from app.models.audit_job import AuditJob
from app.models.cm_job import CmJob
from app.models.installation import InstallationJob
from app.models.dismantle_visit import DismantleVisit
from app.models.broadband import Broadband
from datetime import date

def ensure_subproject(db, project_id, name, typ):
    sp = db.query(SubProject).filter(SubProject.project_id == project_id, SubProject.name == name).first()
    if not sp:
        sp = SubProject(project_id=project_id, name=name, type=typ)
        db.add(sp)
        db.commit()
        db.refresh(sp)
    return sp

def delete_jobs_for_project(db, project_id):
    db.query(AuditJob).filter(AuditJob.project_id == project_id).delete(synchronize_session=False)
    db.query(CmJob).filter(CmJob.project_id == project_id).delete(synchronize_session=False)
    db.query(InstallationJob).filter(InstallationJob.project_id == project_id).delete(synchronize_session=False)
    db.query(DismantleVisit).filter(DismantleVisit.project_id == project_id).delete(synchronize_session=False)
    db.query(Broadband).filter(Broadband.project_id == project_id).delete(synchronize_session=False)
    db.commit()

def seed_for_project(db, project, created_by_user_id):
    # ensure 3 subprojects exist
    adhoc = ensure_subproject(db, project.id, "Individual Sites", SubProjectType.adhoc)
    bulk_a = ensure_subproject(db, project.id, "Bulk Batch A", SubProjectType.bulk)
    bulk_b = ensure_subproject(db, project.id, "Bulk Batch B", SubProjectType.bulk)

    subs = [adhoc, bulk_a, bulk_b]

    # remove existing jobs for that project to avoid duplicates
    delete_jobs_for_project(db, project.id)

    # add 2 jobs per subproject for each domain
    for sub in subs:
        for i in range(2):
            # Audit
            db.add(AuditJob(
                project_id=project.id,
                sub_project_id=sub.id,
                ckt_id=f"AUD-{project.id}-{sub.id}-{i}",
                receiving_date=date.today(),
                created_by=created_by_user_id,
                status="Permission Awaited"
            ))

            # CM
            db.add(CmJob(
                project_id=project.id,
                sub_project_id=sub.id,
                ckt_id=f"CM-{project.id}-{sub.id}-{i}",
                receiving_date=date.today(),
                created_by=created_by_user_id,
                status="Permission Awaited",
                paid=0
            ))

            # Installation
            db.add(InstallationJob(
                project_id=project.id,
                sub_project_id=sub.id,
                ckt_id=f"INS-{project.id}-{sub.id}-{i}",
                receiving_date=date.today(),
                created_by=created_by_user_id,
                status="Permission Awaited",
                paid=0
            ))

            # Dismantle (visits)
            db.add(DismantleVisit(
                project_id=project.id,
                sub_project_id=sub.id,
                ckt_id=f"DISV-{project.id}-{sub.id}-{i}",
                receiving_date=date.today(),
                created_by=created_by_user_id,
                status="Permission Awaited"
            ))

            # Broadband
            db.add(Broadband(
                project_id=project.id,
                sub_project_id=sub.id,
                ckt_id=f"BB-{project.id}-{sub.id}-{i}",
                receiving_date=date.today(),
                created_by=created_by_user_id,
                status="installing"
            ))

        db.commit()  # commit per subproject to keep transactions short

def main():
    db = SessionLocal()
    # pick an existing user for created_by; fallback to id=1
    admin = db.query(User).first()
    created_by = admin.id if admin else 1

    # canonical project names we created earlier
    canonical = ["Mast Installation", "Mast CM", "Mast Audit", "Mast Dismantle", "Broadband"]

    projects = db.query(Project).filter(Project.name.in_(canonical)).all()
    if not projects:
        print("No canonical projects found. Aborting. Ensure projects exist first.")
        return

    for p in projects:
        print(f"Seeding project: {p.id} - {p.name}")
        seed_for_project(db, p, created_by)

    # report counts
    counts = {
        "audit": db.query(AuditJob).count(),
        "cm": db.query(CmJob).count(),
        "installation": db.query(InstallationJob).count(),
        "dismantle_visits": db.query(DismantleVisit).count(),
        "broadband": db.query(Broadband).count(),
        "subprojects": db.query(SubProject).count(),
        "projects": db.query(Project).count()
    }
    print("Seed complete. Counts:", counts)

if __name__ == "__main__":
    main()
