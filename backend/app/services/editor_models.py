"""Validated, shared editor contracts. Volumes are linear multipliers."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class EditorModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class Crop(EditorModel):
    x: float = Field(default=0, ge=0, le=1)
    y: float = Field(default=0, ge=0, le=1)
    width: float = Field(default=1, ge=.05, le=1)
    height: float = Field(default=1, ge=.05, le=1)

    @model_validator(mode='after')
    def bounds(self):
        if self.x + self.width > 1.000001 or self.y + self.height > 1.000001:
            raise ValueError('กรอบครอปต้องอยู่ภายในภาพ')
        return self


class ClipTiming(EditorModel):
    trim_start: float = Field(default=0, ge=0, le=14400)
    trim_end: float | None = Field(default=None, gt=0, le=14400)
    speed: float = Field(default=1, ge=.25, le=4)
    fade_in: float = Field(default=0, ge=0, le=30)
    fade_out: float = Field(default=0, ge=0, le=30)

    @model_validator(mode='after')
    def timing_bounds(self):
        if self.trim_end is not None and self.trim_end <= self.trim_start:
            raise ValueError('จุดออกต้องมากกว่าจุดเข้า')
        if self.trim_end is not None and (self.trim_end-self.trim_start)/self.speed < .04 - 1e-8:
            raise ValueError('คลิปหลังปรับความเร็วต้องยาวอย่างน้อย 0.04 วินาที')
        return self


class ColorGrade(EditorModel):
    brightness: float = Field(default=0, ge=-100, le=100)
    contrast: float = Field(default=100, ge=0, le=200)
    saturation: float = Field(default=100, ge=0, le=200)
    temperature: float = Field(default=0, ge=-100, le=100)


class Shot(ClipTiming):
    path: str = Field(max_length=500)
    label: str = Field(default='', max_length=300)
    volume: float = Field(default=1, ge=0, le=2)
    muted: bool = False
    crop: Crop = Field(default_factory=Crop)
    color: ColorGrade = Field(default_factory=ColorGrade)

    @field_validator('path')
    @classmethod
    def local_video(cls, value):
        path = PurePosixPath(value)
        if '\\' in value or ':' in value or value.startswith('/') or '..' in path.parts or len(path.parts) != 2 or path.parts[0] != 'videos':
            raise ValueError('เลือกไฟล์วิดีโอจากคลังมีเดียเท่านั้น')
        if path.suffix.lower() not in {'.mp4', '.mov', '.mkv', '.webm', '.avi'}:
            raise ValueError('ชนิดไฟล์วิดีโอไม่รองรับ')
        return value


class Music(ClipTiming):
    path: str = Field(max_length=500)
    label: str = Field(default='', max_length=300)
    start: float = Field(default=0, ge=0, le=14400)
    volume: float = Field(default=.3, ge=0, le=2)
    muted: bool = False
    loop: bool = False

    @field_validator('path')
    @classmethod
    def local_audio(cls, value):
        if re.fullmatch(r'editor/audio/[a-f0-9]{32}\.m4a', value):
            return value
        return Shot.local_video(value)


class Subtitle(EditorModel):
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    text: str = Field(max_length=2000)

    @model_validator(mode='after')
    def timing(self):
        if self.end <= self.start:
            raise ValueError('เวลาจบซับต้องมากกว่าเวลาเริ่ม')
        if any(ord(c) < 32 and c not in '\n\t' for c in self.text):
            raise ValueError('ข้อความซับมีอักขระควบคุมที่ไม่รองรับ')
        return self


class EndCard(EditorModel):
    image: str = Field(pattern=r'^[a-f0-9]{32}\.png$')
    duration: float = Field(default=5, ge=1, le=30)


class LayerBase(EditorModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, pattern=r'^[a-f0-9]{32}$')
    label: str = Field(default='', max_length=300)
    start: float = Field(default=0, ge=0, le=14400)
    end: float = Field(default=5, gt=0, le=14400)
    enabled: bool = True
    opacity: float = Field(default=1, ge=0, le=1)
    x: float = Field(default=.05, ge=0, le=.99)
    y: float = Field(default=.05, ge=0, le=.99)

    @model_validator(mode='after')
    def layer_time(self):
        if self.end - self.start < .04 - 1e-8:
            raise ValueError('เลเยอร์ต้องมีเวลาจบหลังเวลาเริ่มอย่างน้อย 0.04 วินาที')
        return self


class VideoLayer(Shot, LayerBase):
    kind: Literal['video'] = 'video'
    volume: float = Field(default=0, ge=0, le=2)
    width: float = Field(default=.35, ge=.05, le=1)
    height: float = Field(default=.35, ge=.05, le=1)

    @model_validator(mode='after')
    def layer_bounds(self):
        if self.x + self.width > 1.000001 or self.y + self.height > 1.000001:
            raise ValueError('กรอบเลเยอร์วิดีโอต้องอยู่ในภาพ')
        return self


class TextLayer(LayerBase):
    kind: Literal['text'] = 'text'
    text: str = Field(default='ข้อความใหม่', max_length=2000)
    font: Literal['thai', 'sans'] = 'thai'
    font_size: float = Field(default=.06, ge=.015, le=.3)
    color: str = Field(default='#ffffff', pattern=r'^#[a-fA-F0-9]{6}$')
    outline_color: str = Field(default='#000000', pattern=r'^#[a-fA-F0-9]{6}$')
    outline_width: float = Field(default=.002, ge=0, le=.02)
    background: str = Field(default='#000000', pattern=r'^#[a-fA-F0-9]{6}$')
    background_opacity: float = Field(default=0, ge=0, le=1)
    bold: bool = False

    @field_validator('text')
    @classmethod
    def plain_text(cls, value):
        if any(ord(c) < 32 and c not in '\n\t' for c in value):
            raise ValueError('ข้อความมีอักขระควบคุมที่ไม่รองรับ')
        return value


class SubtitleBackup(EditorModel):
    subtitles: list[Subtitle] = Field(default_factory=list, max_length=10000)
    duration: float = Field(gt=0, le=14400)
    key: str | None = Field(default=None, max_length=64)

    @model_validator(mode='after')
    def bounds(self):
        previous=0
        for cue in self.subtitles:
            if cue.start < previous or cue.end > self.duration + .05:
                raise ValueError('เวลาซับสำรองไม่ถูกต้อง')
            previous=cue.end
        return self


class EditorDraft(EditorModel):
    revision: int | None = Field(default=None, ge=1)
    title: str = Field(default='EP 1', min_length=1, max_length=200)
    project_id: str | None = Field(default=None, max_length=200)
    shots: list[Shot] = Field(default_factory=list, max_length=100)
    master_volume: float = Field(default=1, ge=0, le=2)
    normalize_audio: bool = True
    language: Literal['th', 'auto'] = 'th'
    subtitles: list[Subtitle] = Field(default_factory=list, max_length=10000)
    subtitle_key: str | None = Field(default=None, max_length=64)
    subtitle_duration: float | None = Field(default=None, gt=0, le=14400)
    subtitle_backup: SubtitleBackup | None = None
    burn_subtitles: bool = False
    end_card: EndCard | None = None
    music: list[Music] = Field(default_factory=list, max_length=10)
    layers: list[Annotated[VideoLayer | TextLayer, Field(discriminator='kind')]] = Field(default_factory=list, max_length=32)
    aspect_ratio: Literal['original', '16:9', '9:16', '1:1'] = 'original'
    fps: Literal[24, 25, 30, 60] = 30
    output_resolution: Literal['original', '720p', '1080p'] = 'original'

    @field_validator('title')
    @classmethod
    def title_not_blank(cls, value):
        if not value.strip():
            raise ValueError('กรุณาระบุชื่อ EP')
        return value.strip()

    @model_validator(mode='after')
    def subtitle_order(self):
        if sum(layer.kind == 'video' for layer in self.layers) > 8:
            raise ValueError('เพิ่มเลเยอร์วิดีโอได้สูงสุด 8 เลเยอร์')
        if len({layer.id for layer in self.layers}) != len(self.layers):
            raise ValueError('รหัสเลเยอร์ซ้ำกัน')
        previous = 0
        for segment in self.subtitles:
            if segment.start < previous:
                raise ValueError('ซับต้องเรียงตามเวลาและไม่ทับกัน')
            if self.subtitle_duration is None or segment.end > self.subtitle_duration + .05:
                raise ValueError('เวลาซับเกินความยาววิดีโอ')
            previous = segment.end
        return self


def timeline_key(draft: EditorDraft | dict) -> str:
    if isinstance(draft, EditorDraft):
        draft = draft.model_dump()
    value = {'paths': [dict(path=s['path'], trim_start=s.get('trim_start', 0),
                           trim_end=s.get('trim_end'), speed=s.get('speed', 1))
                       for s in draft['shots']], 'language': draft['language'], 'fps': draft.get('fps',30)}
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def srt_text(segments: list[dict]) -> str:
    def stamp(value):
        ms = round(value * 1000)
        return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}'
    blocks = []
    for item in segments:
        # Plain text only: escape markup recognized by libass/SRT decoders.
        text = item['text'].replace('{', '｛').replace('}', '｝').replace('<', '＜').replace('>', '＞').replace('\\', '＼')
        text = '\n'.join(line.strip() for line in text.splitlines() if line.strip())
        if text:
            blocks.append(f'{len(blocks) + 1}\n{stamp(item["start"])} --> {stamp(item["end"])}\n{text}\n')
    return '\n'.join(blocks)
