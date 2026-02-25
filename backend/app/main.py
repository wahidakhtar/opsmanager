from fastapi import FastAPI, Depends
from app.core.config import get_settings
from app.api.routes import auth, installation, job_updates, fe_assignments, payments, surcharges, invoices, refunds, audit, cm, dismantle, broadband, users, projects, staging, field_engineers
from app.api.dependencies.auth import get_current_user
from app.models.user import User
from fastapi.middleware.cors import CORSMiddleware

settings = get_settings()

app = FastAPI(
    title="Ops Manager",
    version="1.0.0",
    docs_url="/api/docs" if settings.ENVIRONMENT == "development" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(invoices.router)
app.include_router(installation.router)
app.include_router(audit.router)
app.include_router(cm.router)
app.include_router(dismantle.router)
app.include_router(broadband.router)
app.include_router(job_updates.router)
app.include_router(fe_assignments.router)
app.include_router(payments.router)
app.include_router(surcharges.router)
app.include_router(refunds.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(staging.router)
app.include_router(field_engineers.router)


@app.get("/api/v1/health")
def health_check():
    return {"status": "ok", "environment": settings.ENVIRONMENT}


@app.get("/api/v1/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
    }
