import json
import logging
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from . import models, schemas
from .auth import get_current_user
from .workflow import approve_stage, reject_stage, approved_list
from .script_service import generate_script

logger = logging.getLogger(__name__)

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
    if payload.approved and project.current_stage == "script":
        artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
        if not artifact or artifact.status != "approved":
            raise HTTPException(status_code=409, detail="Gere e aprove o roteiro antes de avançar para as imagens.")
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


def serialize_script(artifact):
    return {
        "title": artifact.title,
        "summary": artifact.summary,
        "scenes": json.loads(artifact.scenes_json or "[]"),
        "sources": json.loads(artifact.sources_json or "[]"),
        "status": artifact.status,
        "revision_note": artifact.revision_note,
        "provider": artifact.provider,
        "model": artifact.model,
        "updated_at": artifact.updated_at,
    }


def get_owned_project(project_id: str, user: dict, db: Session):
    project = (
        db.query(models.Project)
        .filter(models.Project.id == project_id, models.Project.owner_id == user["id"])
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return project


@app.get("/api/projects/{project_id}/script")
def get_project_script(project_id: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Este projeto ainda não possui um roteiro.")
    return serialize_script(artifact)


@app.post("/api/projects/{project_id}/script/generate")
async def create_project_script(project_id: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "script":
        raise HTTPException(status_code=409, detail="A etapa de roteiro já foi concluída.")

    artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
    if artifact and artifact.status == "generating":
        updated_at = artifact.updated_at
        if updated_at and updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        if updated_at and datetime.now(timezone.utc) - updated_at < timedelta(minutes=15):
            raise HTTPException(status_code=409, detail="A pesquisa deste roteiro já está em andamento.")
        logger.warning("Geração anterior parece interrompida; permitindo nova tentativa (projeto=%s)", project.id)

    revision_note = artifact.revision_note if artifact and artifact.status == "revision_requested" else ""
    if not artifact:
        artifact = models.ProjectScript(project_id=project.id)
        db.add(artifact)

    # Persiste o estado antes de chamar serviços externos. A interface consegue
    # recuperar este status mesmo se o usuário atualizar ou fechar a página.
    artifact.status = "generating"
    artifact.revision_note = revision_note
    artifact.provider = "gemini"
    artifact.model = settings.gemini_model
    project.status = "in_progress"
    db.commit()
    db.refresh(artifact)

    try:
        generated = await generate_script(project.topic, project.duration_seconds, project.aspect_ratio, revision_note)
    except RuntimeError as exc:
        artifact.status = "generation_failed"
        db.commit()
        logger.warning("Geração de roteiro falhou (projeto=%s): %s", project.id, str(exc)[:500])
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception:
        artifact.status = "generation_failed"
        db.commit()
        logger.exception("Falha inesperada ao gerar roteiro do projeto %s", project.id)
        raise HTTPException(status_code=502, detail="Falha ao pesquisar o tema ou gerar o roteiro. Consulte os logs do backend para identificar a causa.")

    artifact.title = generated["title"]
    artifact.summary = generated["summary"]
    artifact.scenes_json = json.dumps(generated["scenes"], ensure_ascii=False)
    artifact.sources_json = json.dumps(generated["sources"], ensure_ascii=False)
    artifact.status = "pending_review"
    artifact.revision_note = ""
    artifact.provider = generated["provider"]
    artifact.model = generated["model"]
    db.commit()
    db.refresh(artifact)
    return serialize_script(artifact)


@app.post("/api/projects/{project_id}/script/review")
def review_project_script(project_id: str, payload: schemas.ScriptReviewIn, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "script":
        raise HTTPException(status_code=409, detail="O projeto não está mais na etapa de roteiro.")
    artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Gere o roteiro antes de revisá-lo.")
    artifact.status = "approved" if payload.approved else "revision_requested"
    artifact.revision_note = "" if payload.approved else (payload.note or "Ajustes solicitados.")
    project.status = "in_progress" if payload.approved else "needs_revision"
    db.commit()
    db.refresh(artifact)
    return serialize_script(artifact)
