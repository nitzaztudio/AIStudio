"""Bounded, version-independent ComfyUI production requests."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.story_models import Dialogue

Stage = Literal['score', 'music', 'storyboard', 'character', 'video']


class WorkflowProfile(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=120)
    stage: Stage
    workflow: dict[str, Any]


class PreflightRequest(BaseModel):
    workflow: dict[str, Any]


class RunRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    profile_id: str = Field(min_length=1, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    request_id: str = Field(min_length=8, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    label: str = Field(default='', max_length=160)
    dialogue: list[Dialogue] = Field(default_factory=list, max_length=8)


class PairRequest(BaseModel):
    video_path: str = Field(min_length=1, max_length=400)


class EditorTransfer(BaseModel):
    asset_index: int = Field(ge=0)
    image_seconds: float = Field(default=5, ge=1, le=30)
