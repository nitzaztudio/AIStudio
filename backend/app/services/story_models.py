"""Validated durable story planner records."""
import uuid
import math
from pathlib import PurePosixPath
from typing import Literal
from pydantic import BaseModel, Field, model_validator, field_validator

class Record(BaseModel):
    model_config = {'extra':'ignore','allow_inf_nan':False}

def reference_image_name(value: str) -> str:
    name = value.strip().replace('\\', '/')
    if (not name or len(name) > 512 or ':' in name
            or any(part in ('', '.', '..') for part in name.split('/'))
            or any(ord(char) < 32 for char in name)
            or PurePosixPath(name).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp', '.bmp')):
        raise ValueError('ภาพอ้างอิงต้องเป็นชื่อไฟล์ภาพภายใน ComfyUI/input (PNG, JPEG, WebP, BMP)')
    return name

class ReferenceRecord(Record):
    reference_names: list[str] = Field(default_factory=list, max_length=9)

    @field_validator('reference_names')
    @classmethod
    def validate_references(cls, values):
        names = [reference_image_name(value) for value in values]
        if len(set(names)) != len(names):
            raise ValueError('ภาพอ้างอิงซ้ำกัน')
        return names

class Character(Record):
    model_config = {'extra': 'forbid', 'allow_inf_nan': False}
    id: str = Field(pattern=r'^[a-f0-9]{32}$')
    outfit: str = Field(default='',max_length=80)

    @model_validator(mode='before')
    @classmethod
    def normalize_selection(cls, value):
        if isinstance(value, str):
            return {'id': value}
        if isinstance(value, dict):
            value = dict(value)
            for alias, canonical in (('character_id', 'id'), ('outfit_name', 'outfit')):
                if alias in value:
                    if canonical in value and value[canonical] != value[alias]:
                        raise ValueError(f'Conflicting character selection fields: {canonical}, {alias}')
                    value[canonical] = value.pop(alias)
            if not value.get('id'):
                raise ValueError('characters requires a real H3 character id; select a project character or use characters: [] and keep descriptions in bible')
        return value

class Dialogue(Record):
    speaker: str = Field(default='',max_length=80)
    text: str = Field(default='',max_length=500)

class StoryTake(Record):
    job_id: str = Field(min_length=1, max_length=100)
    created_at: str = ''
    fingerprint: str | None = None
    status: str = 'PENDING'
    seed: int | None = None
    video_path: str | None = None
    thumbnail_path: str | None = None
    message: str = ''
    review_status: Literal['pending','passed','changes_requested'] = 'pending'
    review_note: str = Field(default='',max_length=4000)
    snapshot: dict = Field(default_factory=dict)

class Shot(Record):
    id: str = Field(default_factory=lambda:uuid.uuid4().hex,pattern=r'^[a-f0-9]{32}$')
    title: str = Field(default='',max_length=200)
    action: str = Field(default='',max_length=2000)
    camera: str = Field(default='',max_length=1000)
    prompt: str = Field(default='',max_length=8000)
    negative_prompt: str = Field(default='',max_length=8000)
    dialogue: list[Dialogue] = Field(default_factory=list,max_length=8)
    duration_seconds: float = Field(default=8,ge=1,le=30)
    characters: list[Character] = Field(default_factory=list,max_length=9)
    continuity_in: str = Field(default='',max_length=2000)
    continuity_out: str = Field(default='',max_length=2000)
    approved: bool = False
    review_token: str | None = Field(default=None,pattern=r'^[a-f0-9]{32}$')
    job_id: str | None = Field(default=None,max_length=100)
    produced_fingerprint: str | None = Field(default=None,max_length=64)
    takes: list[StoryTake] = Field(default_factory=list)
    selected_take_id: str | None = Field(default=None,max_length=100)

class Scene(ReferenceRecord):
    id: str = Field(default_factory=lambda:uuid.uuid4().hex,pattern=r'^[a-f0-9]{32}$')
    title: str = Field(default='',max_length=200)
    summary: str = Field(default='',max_length=4000)
    location: str = Field(default='',max_length=1000)
    time_of_day: str = Field(default='',max_length=300)
    continuity_in: str = Field(default='',max_length=2000)
    continuity_out: str = Field(default='',max_length=2000)
    duration_seconds: int = Field(default=60,ge=1,le=1800)
    shots: list[Shot] = Field(default_factory=list,max_length=600)

class Chapter(ReferenceRecord):
    id: str = Field(default_factory=lambda:uuid.uuid4().hex,pattern=r'^[a-f0-9]{32}$')
    title: str = Field(default='',max_length=200)
    summary: str = Field(default='',max_length=4000)
    duration_seconds: int = Field(default=60,ge=1,le=43200)
    scenes: list[Scene] = Field(default_factory=list,max_length=120)

class StoryPlan(Record):
    title: str = Field(default='',max_length=200)
    premise: str = Field(default='',max_length=8000)
    genre: str = Field(default='',max_length=200)
    target_minutes: float = Field(default=10,gt=0,le=720)
    shot_seconds: int = Field(default=5,ge=3,le=15)
    style: str = Field(default='',max_length=4000)
    project_id: str | None = Field(default=None,pattern=r'^[A-Za-z0-9_-]{1,100}$')
    characters: list[Character] = Field(default_factory=list,max_length=9)
    resolution: str = '0.5 MP'
    aspect_ratio: str = '16:9 (Widescreen)'
    synopsis: str = Field(default='',max_length=8000)
    bible: str = Field(default='',max_length=16000)
    chapters: list[Chapter] = Field(default_factory=list,max_length=72)
    revision: int = Field(default=0,ge=0)

    @field_validator('aspect_ratio', mode='before')
    @classmethod
    def normalize_aspect_ratio(cls, value):
        if isinstance(value, str):
            aliases = {'9:16': '9:16 (Portrait)', '9:16 (Vertical)': '9:16 (Portrait)',
                       '9:16 (Portrait Widescreen)': '9:16 (Portrait)',
                       '16:9': '16:9 (Widescreen)', '1:1': '1:1 (Square)'}
            return aliases.get(value.strip(), value.strip())
        return value

    @model_validator(mode='after')
    def bounded_story(self):
        count=sum(len(scene.shots) for chapter in self.chapters for scene in chapter.scenes)
        expected=sum(math.ceil(scene.duration_seconds/self.shot_seconds) for chapter in self.chapters for scene in chapter.scenes)
        if max(count,expected)>20000: raise ValueError('เรื่องหนึ่งมีช็อตได้ไม่เกิน 20,000 ช็อต')
        return self

class WriteRequest(Record):
    kind: Literal['outline','chapter','shots','all']
    chapter_id: str | None = None
    scene_id: str | None = None
    revision: int
    replace: bool = False

class ProduceRequest(Record):
    revision: int
    seed_mode: Literal['new','same'] = 'new'

class TakeSelection(Record):
    revision: int = Field(ge=1)
    job_id: str = Field(min_length=1,max_length=100)

class TakeReview(TakeSelection):
    status: Literal['pending','passed','changes_requested']
    note: str = Field(default='',max_length=4000)
