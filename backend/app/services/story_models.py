"""Validated durable story planner records."""
import uuid
import math
from typing import Literal
from pydantic import BaseModel, Field, model_validator

class Record(BaseModel):
    model_config = {'extra':'ignore','allow_inf_nan':False}

class Character(Record):
    id: str = Field(pattern=r'^[a-f0-9]{32}$')
    outfit: str = Field(default='',max_length=80)

class Dialogue(Record):
    speaker: str = Field(default='',max_length=80)
    text: str = Field(default='',max_length=500)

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

class Scene(Record):
    id: str = Field(default_factory=lambda:uuid.uuid4().hex,pattern=r'^[a-f0-9]{32}$')
    title: str = Field(default='',max_length=200)
    summary: str = Field(default='',max_length=4000)
    location: str = Field(default='',max_length=1000)
    time_of_day: str = Field(default='',max_length=300)
    continuity_in: str = Field(default='',max_length=2000)
    continuity_out: str = Field(default='',max_length=2000)
    duration_seconds: int = Field(default=60,ge=1,le=1800)
    shots: list[Shot] = Field(default_factory=list,max_length=600)

class Chapter(Record):
    id: str = Field(default_factory=lambda:uuid.uuid4().hex,pattern=r'^[a-f0-9]{32}$')
    title: str = Field(default='',max_length=200)
    summary: str = Field(default='',max_length=4000)
    duration_seconds: int = Field(default=60,ge=1,le=43200)
    scenes: list[Scene] = Field(default_factory=list,max_length=120)

class StoryPlan(Record):
    title: str = Field(default='',max_length=200)
    premise: str = Field(default='',max_length=8000)
    genre: str = Field(default='',max_length=200)
    target_minutes: int = Field(default=10,ge=1,le=720)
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
