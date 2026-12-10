import json
import re
from urllib.parse import quote

import httpx

from .config import settings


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
    url = GEMINI_URL.format(model=settings.gemini_model)
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            url,
            params={"key": settings.gemini_api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.4,
                    "responseMimeType": "application/json",
                },
            },
        )
        if response.status_code >= 400:
            detail = "O Gemini não conseguiu gerar o roteiro."
            try:
                detail = response.json().get("error", {}).get("message", detail)
            except Exception:
                pass
            raise RuntimeError(detail[:500])
        payload = response.json()
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        try:
            script = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RuntimeError("O Gemini retornou um roteiro em formato inválido. Tente novamente.") from exc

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
        "model": settings.gemini_model,
    }
