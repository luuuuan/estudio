from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from . import models, schemas
from .auth import get_current_user
from .workflow import approve_stage, reject_stage, approved_list

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Estúdio 8-Bit API", version="0.2.0")
origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["http://localhost:4200"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def serialize(project):
    return {
        "id": project.id,
        "title": project.title,
        "topic": project.topic,
        "duration_seconds": project.duration_seconds,
        "aspect_ratio": project.aspect_ratio,
        "status": project.status,
        "current_stage": project.current_stage,
        "approved_stages": approved_list(project.approved_stages),
        "created_at": project.created_at,
    }

@app.get("/health")
def health():
    return {"status": "ok", "app": "estudio-8bit-api"}

@app.get("/api/projects")
def list_projects(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    projects = (
        db.query(models.Project)
        .filter(models.Project.owner_id == user["id"])
        .order_by(models.Project.created_at.desc())
        .all()
    )
    return [serialize(project) for project in projects]

@app.post("/api/projects", response_model=schemas.ProjectOut, status_code=201)
def create_project(payload: schemas.ProjectCreate, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = models.Project(
        owner_id=user["id"],
        title=f"Vídeo: {payload.topic[:48]}",
        topic=payload.topic,
        duration_seconds=payload.duration_seconds,
        aspect_ratio=payload.aspect_ratio,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return serialize(project)

@app.post("/api/projects/{project_id}/approve")
def approve_project_stage(project_id: str, payload: schemas.ApprovalIn, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = (
        db.query(models.Project)
        .filter(models.Project.id == project_id, models.Project.owner_id == user["id"])
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    if not payload.approved:
        reject_stage(project)
        db.commit()
        db.refresh(project)
        return serialize(project)
    try:
        approve_stage(project)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    db.commit()
    db.refresh(project)
    return serialize(project)

@app.post("/api/projects/{project_id}/retry")
def retry_project(project_id: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = (
        db.query(models.Project)
        .filter(models.Project.id == project_id, models.Project.owner_id == user["id"])
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    project.status = "in_progress"
    db.commit()
    db.refresh(project)
    return serialize(project)
