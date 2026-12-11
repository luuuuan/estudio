import asyncio
import base64
import logging
import random
from urllib.parse import quote

import httpx

from .config import settings

logger = logging.getLogger(__name__)
GEMINI_IMAGE_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def image_prompt(scene: dict, all_scenes: list[dict], aspect_ratio: str, revision_note: str = "") -> str:
    visual_anchor = (
        "Visual identity for the complete video: polished 8-bit pixel art, "
        "retro 16-bit videogame aesthetic, crisp square pixels, limited coherent palette, "
        "clear silhouettes, readable composition, consistent character proportions and clothing "
        "across all scenes. Do not use photorealism, 3D rendering, blur, anti-aliasing, "
        "watermarks, logos, borders, panels, or captions."
    )
    context = " | ".join(str(item.get("visual_description", ""))[:220] for item in all_scenes[:12])
    return f"""
Create ONE finished illustration frame for an educational video.
Aspect ratio: {aspect_ratio}. Fill the entire frame.
Style: {visual_anchor}
Scene {scene.get('number')}: {scene.get('visual_description', '')}
Overall visual continuity across the video: {context}
On-screen text, only if essential and spelled exactly: {scene.get('on_screen_text') or 'none'}.
Make the central action immediately understandable. Keep important subjects inside safe margins.
Do not add speech bubbles or any text not explicitly requested.
{('Revision requested: ' + revision_note) if revision_note else ''}
""".strip()


async def generate_and_store_image(scene: dict, all_scenes: list[dict], aspect_ratio: str, project_id: str, revision_note: str = "") -> tuple[str, str]:
    if not settings.image_generation_enabled:
        raise RuntimeError("A geração de imagens está desativada. Habilite IMAGE_GENERATION_ENABLED no Render após configurar o armazenamento.")
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY não está configurada no Render.")
    if not settings.supabase_service_role_key:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY não está configurada no Render.")
    if not settings.supabase_url or not settings.supabase_storage_bucket:
        raise RuntimeError("Supabase Storage não está configurado.")

    model = settings.gemini_image_model
    prompt = image_prompt(scene, all_scenes, aspect_ratio, revision_note)
    url = GEMINI_IMAGE_URL.format(model=model)
    last_error = "O provedor não retornou uma imagem."
    async with httpx.AsyncClient(timeout=180) as client:
        for attempt in range(4):
            try:
                response = await client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "responseModalities": ["TEXT", "IMAGE"],
                            "imageConfig": {"aspectRatio": aspect_ratio},
                        },
                    },
                )
            except httpx.TransportError as exc:
                last_error = str(exc)
                if attempt == 3:
                    raise RuntimeError("Falha de conexão com o provedor de imagens.") from exc
                await asyncio.sleep(min(2 ** attempt, 8) + random.uniform(0, 0.5))
                continue

            if response.status_code in {408, 429, 500, 502, 503, 504} and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = min(float(retry_after), 20) if retry_after else min(2 ** attempt, 8)
                except ValueError:
                    delay = min(2 ** attempt, 8)
                await asyncio.sleep(delay + random.uniform(0, 0.5))
                continue
            if response.status_code >= 400:
                try:
                    last_error = response.json().get("error", {}).get("message", last_error)
                except Exception:
                    pass
                raise RuntimeError(f"Gemini Image HTTP {response.status_code}: {last_error[:350]}")

            payload = response.json()
            candidates = payload.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
            image_part = next((part.get("inlineData") for part in parts if part.get("inlineData", {}).get("data")), None)
            if not image_part:
                raise RuntimeError("O modelo não retornou dados de imagem. Verifique o bloqueio de conteúdo ou a resposta do modelo.")
            image_bytes = base64.b64decode(image_part["data"])
            mime_type = image_part.get("mimeType", "image/png")
            extension = "jpg" if "jpeg" in mime_type else "png"
            break
        else:
            raise RuntimeError(last_error)

    path = f"{project_id}/scene-{int(scene['number']):03d}.{extension}"
    bucket = quote(settings.supabase_storage_bucket, safe="")
    object_path = quote(path, safe="/")
    storage_url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{bucket}/{object_path}"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": mime_type,
        "x-upsert": "true",
    }
    async with httpx.AsyncClient(timeout=90) as client:
        upload = await client.post(storage_url, headers=headers, content=image_bytes)
        if upload.status_code >= 400:
            logger.error("Supabase Storage upload falhou (HTTP %s): %s", upload.status_code, upload.text[:300])
            raise RuntimeError(f"Falha ao salvar a imagem no Supabase Storage (HTTP {upload.status_code}).")
    return path, model


async def create_signed_image_url(storage_path: str) -> str:
    bucket = quote(settings.supabase_storage_bucket, safe="")
    object_path = quote(storage_path, safe="/")
    url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/sign/{bucket}/{object_path}"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(url, headers=headers, json={"expiresIn": 3600})
        if response.status_code >= 400:
            logger.error("Não foi possível criar URL assinada (HTTP %s): %s", response.status_code, response.text[:300])
            return ""
        signed = response.json().get("signedURL", "")
        if signed.startswith("http"):
            return signed
        return f"{settings.supabase_url.rstrip('/')}/storage/v1{signed}"
