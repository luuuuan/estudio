from abc import ABC, abstractmethod

class MediaProvider(ABC):
    @abstractmethod
    async def generate_image(self, prompt: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    async def generate_video(self, prompt: str, duration_seconds: int) -> dict:
        raise NotImplementedError

    @abstractmethod
    async def generate_voice(self, text: str, language: str = "pt-BR") -> dict:
        raise NotImplementedError
