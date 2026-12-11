import json
import logging
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, SessionLocal, engine, get_db
from . import models, schemas
from .auth import get_current_user
from .workflow import approve_stage, reject_stage, approved_list
from .script_service import generate_script
from .image_service import generate_and_store_image, create_signed_image_url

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
    if payload.approved and project.current_stage == "images":
        script = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
        images = db.query(models.ProjectImage).filter(models.ProjectImage.project_id == project.id).all()
        expected = len(json.loads(script.scenes_json or "[]")) if script else 0
        if expected == 0 or len(images) != expected or any(item.status != "approved" for item in images):
            raise HTTPException(status_code=409, detail="Gere e aprove todas as imagens antes de avançar para a animação e narração.")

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
    if artifact.status == "generating" and artifact.updated_at:
        updated_at = artifact.updated_at
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - updated_at >= timedelta(minutes=25):
            artifact.status = "generation_failed"
            db.commit()
            db.refresh(artifact)
            logger.warning("Geração antiga marcada como interrompida (projeto=%s)", project.id)
    return serialize_script(artifact)


async def run_script_generation(project_id: str, revision_note: str = ""):
    """Executa a geração fora da requisição HTTP para sobreviver ao refresh do navegador."""
    db = SessionLocal()
    try:
        project = db.query(models.Project).filter(models.Project.id == project_id).first()
        artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project_id).first()
        if not project or not artifact:
            logger.error("Projeto/roteiro não encontrado na tarefa em segundo plano (projeto=%s)", project_id)
            return

        try:
            generated = await generate_script(
                project.topic, project.duration_seconds, project.aspect_ratio, revision_note
            )
            artifact.title = generated["title"]
            artifact.summary = generated["summary"]
            artifact.scenes_json = json.dumps(generated["scenes"], ensure_ascii=False)
            artifact.sources_json = json.dumps(generated["sources"], ensure_ascii=False)
            artifact.status = "pending_review"
            artifact.revision_note = ""
            artifact.provider = generated["provider"]
            artifact.model = generated["model"]
            db.commit()
            logger.info("Roteiro gerado com sucesso (projeto=%s, modelo=%s)", project_id, generated["model"])
        except RuntimeError as exc:
            artifact.status = "generation_failed"
            db.commit()
            logger.warning("Geração de roteiro falhou (projeto=%s): %s", project_id, str(exc)[:500])
        except Exception:
            artifact.status = "generation_failed"
            db.commit()
            logger.exception("Falha inesperada na tarefa de geração (projeto=%s)", project_id)
    finally:
        db.close()


@app.post("/api/projects/{project_id}/script/generate", status_code=202)
def create_project_script(
    project_id: str,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "script":
        raise HTTPException(status_code=409, detail="A etapa de roteiro já foi concluída.")

    artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
    if artifact and artifact.status == "generating":
        updated_at = artifact.updated_at
        if updated_at and updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        if updated_at and datetime.now(timezone.utc) - updated_at < timedelta(minutes=25):
            raise HTTPException(status_code=409, detail="A pesquisa deste roteiro já está em andamento.")
        logger.warning("Geração anterior parece interrompida; permitindo nova tentativa (projeto=%s)", project.id)

    revision_note = artifact.revision_note if artifact and artifact.status == "revision_requested" else ""
    if not artifact:
        artifact = models.ProjectScript(project_id=project.id)
        db.add(artifact)

    artifact.status = "generating"
    artifact.revision_note = revision_note
    artifact.provider = "gemini"
    artifact.model = settings.gemini_model
    project.status = "in_progress"
    db.commit()
    db.refresh(artifact)

    background_tasks.add_task(run_script_generation, project.id, revision_note)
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


def serialize_image(image):
    return {
        "id": image.id,
        "scene_number": image.scene_number,
        "prompt": image.prompt,
        "status": image.status,
        "revision_note": image.revision_note,
        "error_message": image.error_message,
        "provider": image.provider,
        "model": image.model,
        "updated_at": image.updated_at,
    }


async def serialize_images(images):
    result = []
    for item in images:
        data = serialize_image(item)
        data["image_url"] = await create_signed_image_url(item.storage_path) if item.storage_path and settings.supabase_service_role_key else ""
        result.append(data)
    return result


async def run_one_image(project_id: str, image_id: str, revision_note: str = ""):
    db = SessionLocal()
    try:
        project = db.query(models.Project).filter(models.Project.id == project_id).first()
        artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project_id).first()
        image = db.query(models.ProjectImage).filter(models.ProjectImage.id == image_id, models.ProjectImage.project_id == project_id).first()
        if not project or not artifact or not image:
            logger.error("Projeto, roteiro ou imagem ausente na tarefa (projeto=%s, imagem=%s)", project_id, image_id)
            return
        scenes = json.loads(artifact.scenes_json or "[]")
        scene = next((item for item in scenes if int(item.get("number", 0)) == image.scene_number), None)
        if not scene:
            image.status = "generation_failed"
            image.error_message = "Cena correspondente não encontrada no roteiro."
            db.commit()
            return
        try:
            path, model, provider = await generate_and_store_image(scene, scenes, project.aspect_ratio, project_id, revision_note)
            image.storage_path = path
            image.status = "pending_review"
            image.error_message = ""
            image.revision_note = ""
            image.provider = provider
            image.model = model
            db.commit()
            logger.info("Imagem da cena %s gerada (projeto=%s, provedor=%s, modelo=%s)", image.scene_number, project_id, provider, model)
        except Exception as exc:
            image.status = "generation_failed"
            image.error_message = str(exc)[:500]
            db.commit()
            logger.exception("Falha ao gerar imagem da cena %s (projeto=%s)", image.scene_number, project_id)
    finally:
        db.close()


async def run_image_generation(project_id: str):
    db = SessionLocal()
    try:
        images = (
            db.query(models.ProjectImage)
            .filter(models.ProjectImage.project_id == project_id, models.ProjectImage.status == "generating")
            .order_by(models.ProjectImage.scene_number.asc())
            .all()
        )
        ids = [item.id for item in images]
    finally:
        db.close()
    for image_id in ids:
        await run_one_image(project_id, image_id)


@app.post("/api/projects/{project_id}/images/test", status_code=202)
def test_project_image_generation(
    project_id: str,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Gera somente a primeira cena para validar provedor e armazenamento."""
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "images":
        raise HTTPException(status_code=409, detail="Aprove o roteiro antes de testar a geração de imagens.")
    if not settings.image_generation_enabled:
        raise HTTPException(status_code=503, detail="Habilite IMAGE_GENERATION_ENABLED no Render.")
    if not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="O armazenamento seguro ainda não está configurado.")
    artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
    if not artifact or artifact.status != "approved":
        raise HTTPException(status_code=409, detail="O roteiro precisa estar aprovado.")
    scenes = json.loads(artifact.scenes_json or "[]")
    if not scenes:
        raise HTTPException(status_code=409, detail="O roteiro não possui cenas.")
    first_scene = scenes[0]
    scene_number = int(first_scene.get("number", 1))
    image = (
        db.query(models.ProjectImage)
        .filter(models.ProjectImage.project_id == project.id, models.ProjectImage.scene_number == scene_number)
        .first()
    )
    if image and image.status == "generating":
        raise HTTPException(status_code=409, detail="A geração desta cena já está em andamento.")
    if image and image.status in {"pending_review", "approved"} and image.storage_path:
        return {"status": image.status, "message": "A primeira cena já possui uma imagem salva.", "scene_number": scene_number}
    if not image:
        image = models.ProjectImage(project_id=project.id, scene_number=scene_number)
        db.add(image)
    image.status = "generating"
    image.prompt = str(first_scene.get("visual_description", ""))[:4000]
    image.error_message = ""
    db.commit()
    background_tasks.add_task(run_one_image, project.id, image.id)
    return {"status": "generating", "message": "Teste iniciado para uma única imagem.", "scene_number": scene_number}


@app.get("/api/projects/{project_id}/images")
async def get_project_images(project_id: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    images = db.query(models.ProjectImage).filter(models.ProjectImage.project_id == project.id).order_by(models.ProjectImage.scene_number.asc()).all()
    now = datetime.now(timezone.utc)
    changed = False
    for item in images:
        updated_at = item.updated_at
        if item.status == "generating" and updated_at:
            if updated_at.tzinfo is None:
                updated_at = updated_at.replace(tzinfo=timezone.utc)
            if now - updated_at >= timedelta(minutes=25):
                item.status = "generation_failed"
                item.error_message = "A tarefa foi interrompida ou excedeu o tempo limite. Você pode tentar novamente."
                changed = True
    if changed:
        db.commit()
        for item in images:
            db.refresh(item)
    return await serialize_images(images)


@app.post("/api/projects/{project_id}/images/generate", status_code=202)
def start_project_images(project_id: str, background_tasks: BackgroundTasks, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "images":
        raise HTTPException(status_code=409, detail="Aprove o roteiro antes de gerar as imagens.")
    if not settings.image_generation_enabled:
        raise HTTPException(status_code=503, detail="A geração de imagens ainda não está habilitada. Configure o provedor e o armazenamento no Render.")
    if not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="O armazenamento seguro ainda não está configurado no backend.")
    artifact = db.query(models.ProjectScript).filter(models.ProjectScript.project_id == project.id).first()
    if not artifact or artifact.status != "approved":
        raise HTTPException(status_code=409, detail="O roteiro precisa estar aprovado.")
    scenes = json.loads(artifact.scenes_json or "[]")
    if not scenes:
        raise HTTPException(status_code=409, detail="O roteiro não possui cenas.")
    images = db.query(models.ProjectImage).filter(models.ProjectImage.project_id == project.id).all()
    now = datetime.now(timezone.utc)
    for item in images:
        updated_at = item.updated_at
        if item.status == "generating" and updated_at:
            if updated_at.tzinfo is None:
                updated_at = updated_at.replace(tzinfo=timezone.utc)
            if now - updated_at >= timedelta(minutes=25):
                item.status = "generation_failed"
                item.error_message = "A tarefa anterior foi interrompida ou excedeu o tempo limite."
    if any(item.status == "generating" for item in images):
        db.commit()
        raise HTTPException(status_code=409, detail="A geração das imagens já está em andamento.")
    by_scene = {item.scene_number: item for item in images}
    for scene in scenes:
        number = int(scene.get("number", 0))
        item = by_scene.get(number)
        if item and item.status in {"approved", "pending_review"}:
            continue
        if not item:
            item = models.ProjectImage(project_id=project.id, scene_number=number)
            db.add(item)
        item.status = "generating"
        item.prompt = str(scene.get("visual_description", ""))[:4000]
        item.error_message = ""
        item.revision_note = item.revision_note or ""
    db.commit()
    background_tasks.add_task(run_image_generation, project.id)
    return {"status": "generating", "message": "Geração das imagens iniciada."}


@app.post("/api/projects/{project_id}/images/{image_id}/review")
def review_project_image(project_id: str, image_id: str, payload: schemas.ImageReviewIn, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "images":
        raise HTTPException(status_code=409, detail="O projeto não está na etapa de imagens.")
    image = db.query(models.ProjectImage).filter(models.ProjectImage.id == image_id, models.ProjectImage.project_id == project.id).first()
    if not image:
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")
    if image.status not in {"pending_review", "approved", "revision_requested"}:
        raise HTTPException(status_code=409, detail="A imagem ainda não está disponível para revisão.")
    image.status = "approved" if payload.approved else "revision_requested"
    image.revision_note = "" if payload.approved else (payload.note or "Ajustes solicitados.")
    db.commit()
    db.refresh(image)
    return serialize_image(image)


@app.post("/api/projects/{project_id}/images/{image_id}/generate", status_code=202)
def regenerate_project_image(project_id: str, image_id: str, background_tasks: BackgroundTasks, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    project = get_owned_project(project_id, user, db)
    if project.current_stage != "images":
        raise HTTPException(status_code=409, detail="O projeto não está na etapa de imagens.")
    if not settings.image_generation_enabled or not settings.supabase_service_role_key:
        raise HTTPException(status_code=503, detail="O provedor de imagens e o armazenamento ainda não estão habilitados.")
    image = db.query(models.ProjectImage).filter(models.ProjectImage.id == image_id, models.ProjectImage.project_id == project.id).first()
    if not image or image.status not in {"revision_requested", "generation_failed"}:
        raise HTTPException(status_code=409, detail="Somente imagens com ajustes solicitados ou falha podem ser geradas novamente.")
    note = image.revision_note
    image.status = "generating"
    image.error_message = ""
    db.commit()
    background_tasks.add_task(run_one_image, project.id, image.id, note)
    return {"status": "generating"}
