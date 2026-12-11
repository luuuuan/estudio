from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator

class ProjectCreate(BaseModel):
    topic: str = Field(min_length=3, max_length=500)
    duration_seconds: int = Field(ge=10, le=600)
    aspect_ratio: str = "9:16"

    @field_validator("duration_seconds")
    @classmethod
    def duration_must_be_multiple_of_ten(cls, value):
        if value % 10 != 0:
            raise ValueError("A duração deve ser múltipla de 10 segundos.")
        return value

    @field_validator("aspect_ratio")
    @classmethod
    def valid_aspect_ratio(cls, value):
        if value not in {"9:16", "16:9", "1:1"}:
            raise ValueError("Proporção inválida.")
        return value

class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    topic: str
    duration_seconds: int
    aspect_ratio: str
    status: str
    current_stage: str
    approved_stages: list[str]
    created_at: datetime

class ApprovalIn(BaseModel):
    approved: bool
    note: str | None = None


class ScriptReviewIn(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=2000)


class ImageReviewIn(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=2000)
