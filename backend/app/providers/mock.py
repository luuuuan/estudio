from .base import MediaProvider

class MockProvider(MediaProvider):
    async def generate_image(self, prompt: str) -> dict:
        return {"mode": "mock", "status": "not_generated", "prompt": prompt}

    async def generate_video(self, prompt: str, duration_seconds: int) -> dict:
        return {"mode": "mock", "status": "not_generated", "prompt": prompt, "duration_seconds": duration_seconds}

    async def generate_voice(self, text: str, language: str = "pt-BR") -> dict:
        return {"mode": "mock", "status": "not_generated", "text": text, "language": language}
