import asyncio
import json
import logging
import random
import re
from urllib.parse import quote

import httpx

from .config import settings

logger = logging.getLogger(__name__)
RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


class ProviderError(RuntimeError):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


WIKIPEDIA_API = "https://pt.wikipedia.org/w/api.php"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


async def research_topic(topic: str) -> list[dict]:
    """Busca referências públicas na Wikipédia em português."""
    headers = {"User-Agent": f"Estudio8BitBot/0.1 (https://estudio-5ite.onrender.com/) httpx/{httpx.__version__}", "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=20, headers=headers) as client:
        response = await client.get(
            WIKIPEDIA_API,
            params={
                "action": "query",
                "list": "search",
                "srsearch": topic,
                "srnamespace": 0,
                "srlimit": 5,
                "format": "json",
            },
        )
        response.raise_for_status()
        results = response.json().get("query", {}).get("search", [])

        sources = []
        for item in results[:5]:
            title = item.get("title", "").strip()
            if not title:
                continue
            detail = await client.get(
                WIKIPEDIA_API,
                params={
                    "action": "query",
                    "prop": "extracts|info",
                    "explaintext": 1,
                    "exintro": 1,
                    "exchars": 3500,
                    "inprop": "url",
                    "titles": title,
                    "format": "json",
                },
            )
            detail.raise_for_status()
            pages = detail.json().get("query", {}).get("pages", {})
            page = next(iter(pages.values()), {})
            extract = re.sub(r"\s+", " ", page.get("extract", "")).strip()
            if extract:
                sources.append({
                    "title": page.get("title", title),
                    "url": page.get("fullurl") or f"https://pt.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                    "excerpt": extract[:3500],
                    "publisher": "Wikipédia",
                })
        return sources


async def generate_script(topic: str, duration_seconds: int, aspect_ratio: str, revision_note: str = '') -> dict:
    if not settings.gemini_api_key:
        raise RuntimeError(
            "A chave do Gemini ainda não está configurada no Render. "
            "Adicione GEMINI_API_KEY nas variáveis de ambiente."
        )

    sources = await research_topic(topic)
    if not sources:
        raise RuntimeError(
            "Não encontrei fontes suficientes na Wikipédia em português para este tema. "
            "Tente reformular o tema."
        )

    research_context = "\n\n".join(
        f"FONTE: {source['title']}\nURL: {source['url']}\nCONTEÚDO: {source['excerpt']}"
        for source in sources
    )
    prompt = f"""
Você é roteirista de vídeos educativos em português brasileiro.
Crie um roteiro original, claro e didático, baseado SOMENTE nos fatos do material de pesquisa abaixo.
Não invente dados, estatísticas, datas, nomes ou afirmações que não estejam sustentados pelas fontes.
Se as fontes não sustentarem uma afirmação, não a inclua.
Tema: {topic}
Duração total: {duration_seconds} segundos.
Formato: {aspect_ratio}.
Estilo visual: animação educativa em pixel art 8-bit.
Divida em cenas curtas cuja duração somada seja exatamente {duration_seconds} segundos.
A narração deve caber no tempo de cada cena, em português brasileiro.
Retorne SOMENTE JSON válido neste formato:
{{
  "title": "título curto",
  "summary": "resumo do vídeo",
  "scenes": [
    {{
      "number": 1,
      "duration_seconds": 5,
      "narration": "texto narrado",
      "visual_description": "descrição visual da cena em pixel art 8-bit",
      "on_screen_text": "texto curto opcional"
    }}
  ]
}}
Material de pesquisa:
{research_context}
"""
    request_body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }

    async def call_model(model: str) -> dict:
        url = GEMINI_URL.format(model=model)
        async with httpx.AsyncClient(timeout=90) as client:
            for attempt in range(5):
                try:
                    response = await client.post(
                        url,
                        params={"key": settings.gemini_api_key},
                        json=request_body,
                    )
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    if attempt == 4:
                        logger.exception("Gemini: falha de rede após 5 tentativas (modelo=%s)", model)
                        raise RuntimeError("O serviço de IA está demorando ou temporariamente indisponível. Tente novamente.") from exc
                    delay = min(2 ** attempt, 16) + random.uniform(0, 0.5)
                    logger.warning("Gemini: erro de rede; nova tentativa %s/4 em %.1fs (modelo=%s)", attempt + 1, delay, model)
                    await asyncio.sleep(delay)
                    continue

                if response.status_code < 400:
                    logger.info("Gemini: geração concluída (modelo=%s, tentativa=%s)", model, attempt + 1)
                    return response.json()

                detail = "O Gemini não conseguiu gerar o roteiro."
                try:
                    detail = response.json().get("error", {}).get("message", detail)
                except Exception:
                    pass

                if response.status_code not in RETRYABLE_STATUS_CODES or attempt == 4:
                    logger.error("Gemini: HTTP %s (modelo=%s): %s", response.status_code, model, detail[:300])
                    raise ProviderError(response.status_code, f"Gemini HTTP {response.status_code}: {detail[:350]}")

                retry_after = response.headers.get("Retry-After")
                try:
                    delay = min(float(retry_after), 30) if retry_after else min(2 ** attempt, 16)
                except ValueError:
                    delay = min(2 ** attempt, 16)
                delay += random.uniform(0, 0.5)
                logger.warning("Gemini: HTTP %s; nova tentativa %s/4 em %.1fs (modelo=%s)", response.status_code, attempt + 1, delay, model)
                await asyncio.sleep(delay)
        raise RuntimeError("Não foi possível gerar o roteiro.")

    try:
        payload = await call_model(settings.gemini_model)
        used_model = settings.gemini_model
    except RuntimeError as primary_error:
        if isinstance(primary_error, ProviderError) and primary_error.status_code not in RETRYABLE_STATUS_CODES:
            raise
        fallback_model = settings.gemini_fallback_model.strip()
        if not fallback_model or fallback_model == settings.gemini_model:
            raise
        logger.warning("Gemini principal indisponível; tentando modelo alternativo %s", fallback_model)
        try:
            payload = await call_model(fallback_model)
            used_model = fallback_model
        except RuntimeError:
            logger.exception("O modelo alternativo do Gemini também falhou")
            raise primary_error

    try:
        candidate = payload["candidates"][0]["content"]["parts"][0]["text"]
        script = json.loads(candidate)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("O Gemini retornou uma resposta vazia ou em formato inválido. Tente novamente.") from exc

    scenes = script.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError("O roteiro gerado não contém cenas válidas.")
    if sum(int(scene.get("duration_seconds", 0)) for scene in scenes) != duration_seconds:
        raise RuntimeError("A duração das cenas não corresponde à duração do vídeo. Gere novamente.")

    return {
        "title": str(script.get("title", topic))[:160],
        "summary": str(script.get("summary", ""))[:2000],
        "scenes": scenes,
        "sources": sources,
        "status": "pending_review",
        "provider": "gemini",
        "model": used_model,
    }
