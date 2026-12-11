import base64
import logging
from urllib.parse import quote

import httpx

from .config import settings

logger = logging.getLogger(__name__)
GEMINI_IMAGE_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
CLOUDFLARE_RUN_URL = "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"


class ImageProviderError(RuntimeError):
    def __init__(self, message: str, fallback_allowed: bool = False):
        super().__init__(message)
        self.fallback_allowed = fallback_allowed


def image_prompt(scene: dict, all_scenes: list[dict], aspect_ratio: str, revision_note: str = "") -> str:
    visual_anchor = (
        "Visual identity for the complete video: polished 8-bit pixel art, "
        "retro 16-bit videogame aesthetic, crisp square pixels, limited coherent palette, "
        "clear silhouettes, readable composition, consistent character proportions and clothing "
        "across all scenes. Do not use photorealism, 3D rendering, blur, anti-aliasing, "
        "watermarks, logos, borders, panels, or captions."
    )
    context = " | ".join(str(item.get("visual_description", ""))[:180] for item in all_scenes[:8])
    prompt = f"""
Create ONE finished illustration frame for an educational video.
Aspect ratio: {aspect_ratio}. Fill the entire frame.
Style: {visual_anchor}
Scene {scene.get('number')}: {scene.get('visual_description', '')}
Overall visual continuity: {context}
On-screen text, only if essential and spelled exactly: {scene.get('on_screen_text') or 'none'}.
Make the central action immediately understandable. Keep important subjects inside safe margins.
Do not add speech bubbles or any text not explicitly requested.
{('Revision requested: ' + revision_note) if revision_note else ''}
""".strip()
    return prompt[:2048]


async def _generate_gemini(prompt: str, aspect_ratio: str) -> tuple[bytes, str]:
    if not settings.gemini_api_key:
        raise ImageProviderError("GEMINI_API_KEY não está configurada.", fallback_allowed=True)

    url = GEMINI_IMAGE_URL.format(model=settings.gemini_image_model)
    try:
        async with httpx.AsyncClient(timeout=180) as client:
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
        raise ImageProviderError("Falha de conexão com o Gemini.", fallback_allowed=True) from exc

    if response.status_code >= 400:
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except Exception:
            detail = response.text
        fallback_allowed = response.status_code in {408, 429, 500, 502, 503, 504}
        raise ImageProviderError(
            f"Gemini Image HTTP {response.status_code}: {str(detail)[:350]}",
            fallback_allowed=fallback_allowed,
        )

    payload = response.json()
    candidates = payload.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
    image_part = next(
        (part.get("inlineData") for part in parts if part.get("inlineData", {}).get("data")),
        None,
    )
    if not image_part:
        raise ImageProviderError(
            "O Gemini não retornou dados de imagem. Verifique o bloqueio de conteúdo ou a resposta do modelo."
        )
    try:
        image_bytes = base64.b64decode(image_part["data"], validate=True)
    except Exception as exc:
        raise ImageProviderError("O Gemini retornou uma imagem em formato inválido.") from exc
    return image_bytes, image_part.get("mimeType", "image/png")


def _cloudflare_dimensions(aspect_ratio: str) -> tuple[int, int]:
    if aspect_ratio == "9:16":
        return 720, 1280
    if aspect_ratio == "16:9":
        return 1280, 720
    return 1024, 1024


async def _generate_cloudflare(prompt: str, aspect_ratio: str) -> tuple[bytes, str]:
    # Render environment values can accidentally contain trailing newlines/spaces.
    account_id = settings.cloudflare_account_id.strip()
    api_token = settings.cloudflare_api_token.strip()
    model = settings.cloudflare_image_model.strip()

    if not account_id or not api_token:
        raise ImageProviderError(
            "Fallback Cloudflare indisponível: configure CLOUDFLARE_ACCOUNT_ID e CLOUDFLARE_API_TOKEN no Render."
        )

    width, height = _cloudflare_dimensions(aspect_ratio)
    url = CLOUDFLARE_RUN_URL.format(account_id=account_id, model=model)
    headers = {"Authorization": f"Bearer {api_token}"}
    data = {
        "prompt": prompt[:2048],
        "width": str(width),
        "height": str(height),
        "guidance": "4",
    }
    try:
        async with httpx.AsyncClient(timeout=240) as client:
            response = await client.post(
                url,
                headers=headers,
                files={key: (None, value) for key, value in data.items()},
            )
    except httpx.TransportError as exc:
        raise ImageProviderError("Falha de conexão com Cloudflare Workers AI.") from None

    if response.status_code >= 400:
        try:
            payload = response.json()
            detail = payload.get("errors") or payload.get("message") or response.text
        except Exception:
            detail = response.text
        raise ImageProviderError(f"Cloudflare Workers AI HTTP {response.status_code}: {str(detail)[:350]}")

    try:
        payload = response.json()
        encoded_image = payload.get("result", {}).get("image")
        if not encoded_image:
            raise ValueError("A resposta não contém result.image.")
        return base64.b64decode(encoded_image, validate=True), "image/jpeg"
    except Exception as exc:
        raise ImageProviderError("Cloudflare retornou uma imagem em formato inesperado.") from exc


async def _upload_image(image_bytes: bytes, mime_type: str, project_id: str, scene_number: int) -> str:
    extension = "jpg" if "jpeg" in mime_type else "png"
    path = f"{project_id}/scene-{int(scene_number):03d}.{extension}"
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
    return path


async def generate_and_store_image(
    scene: dict,
    all_scenes: list[dict],
    aspect_ratio: str,
    project_id: str,
    revision_note: str = "",
) -> tuple[str, str, str]:
    if not settings.image_generation_enabled:
        raise RuntimeError("A geração de imagens está desativada. Habilite IMAGE_GENERATION_ENABLED no Render.")
    if not settings.supabase_service_role_key:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY não está configurada no Render.")
    if not settings.supabase_url or not settings.supabase_storage_bucket:
        raise RuntimeError("Supabase Storage não está configurado.")

    prompt = image_prompt(scene, all_scenes, aspect_ratio, revision_note)
    provider = "gemini"
    model = settings.gemini_image_model

    try:
        if not settings.gemini_api_key:
            raise ImageProviderError("GEMINI_API_KEY não está configurada.", fallback_allowed=True)
        image_bytes, mime_type = await _generate_gemini(prompt, aspect_ratio)
    except ImageProviderError as gemini_error:
        if not gemini_error.fallback_allowed:
            raise
        logger.warning("Gemini indisponível; tentando fallback Cloudflare: %s", str(gemini_error)[:350])
        image_bytes, mime_type = await _generate_cloudflare(prompt, aspect_ratio)
        provider = "cloudflare"
        model = settings.cloudflare_image_model

    path = await _upload_image(image_bytes, mime_type, project_id, int(scene["number"]))
    return path, model, provider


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
