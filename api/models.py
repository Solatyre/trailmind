"""Pydantic request models."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Category = Literal["work", "personal", "health", "admin", "social", "idea"]


class DumpIn(BaseModel):
    transcript: str = Field(max_length=20000)
    title: Optional[str] = Field(default=None, max_length=120)
    voice_stress: Optional[int] = Field(default=None, ge=0, le=100)
    mode: Optional[Literal["babble", "vent"]] = None

    @field_validator("transcript")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("transcript must not be empty")
        return v


class PreviewIn(BaseModel):
    transcript: str = Field(max_length=20000)
    mode: Optional[Literal["babble", "vent"]] = None


class AnswerIn(BaseModel):
    gap_id: int
    answer: str = Field(max_length=500)

    @field_validator("answer")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("answer must not be empty")
        return v


class TaskPatch(BaseModel):
    status: Optional[Literal["todo", "done"]] = None
    text: Optional[str] = Field(default=None, min_length=1, max_length=300)
    category: Optional[Category] = None
    who: Optional[str] = Field(default=None, max_length=80)
    when_iso: Optional[str] = Field(default=None, max_length=40)
    priority: Optional[int] = Field(default=None, ge=1, le=3)


class DraftIn(BaseModel):
    dump_id: int
    task_id: int
    tone: Literal["friendly", "concise", "formal"]


class ImportIn(BaseModel):
    payload: str = Field(min_length=1, max_length=20000)


class TaskIn(BaseModel):
    """Create one task inside an existing dump (Mind-map '+ Add Node')."""
    title: Optional[str] = Field(default=None, max_length=300)
    text: Optional[str] = Field(default=None, max_length=300)  # alias of title
    category: Optional[Category] = None
    priority: Optional[int] = Field(default=None, ge=1, le=3)
    who: Optional[str] = Field(default=None, max_length=80)
    when_text: Optional[str] = Field(default=None, max_length=80)
    duration_min: Optional[int] = Field(default=None, ge=1, le=1440)

    @model_validator(mode="after")
    def _need_title(self):
        if not ((self.title or "").strip() or (self.text or "").strip()):
            raise ValueError("title must not be empty")
        return self


class EquipIn(BaseModel):
    slot: Optional[str] = None
    item_id: Optional[str] = None
    color: Optional[str] = None
    fur_color: Optional[str] = None


class SttLearnIn(BaseModel):
    text: str = Field(max_length=2000)
    kind: Optional[Literal["topic", "people", "terms"]] = None

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must not be empty")
        return v
