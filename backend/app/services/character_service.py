"""Durable project cast and reference preparation for ComfyUI video jobs."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core import config
from app.services import comfyui_client as comfy
from app.services.media_processor import _find_executable
from app.services.speech_voice_service import VoiceStore

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_CHARACTER_IMAGES = 3


class CharacterError(ValueError):
    pass


class CharacterStore:
    def __init__(self, root: Path):
        self.root = root
        self.voices = VoiceStore(config.OUTPUTS_DIR / 'speech' / 'voices')
        self._lock = threading.RLock()

    def _directory(self, project_id: str) -> Path:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', project_id or ''):
            raise CharacterError('กรุณาเลือกโปรเจกต์ที่ถูกต้อง')
        return self.root / project_id

    def _metadata(self, project_id: str, character_id: str) -> Path:
        if not re.fullmatch(r'[a-f0-9]{32}', character_id or ''):
            raise CharacterError('ไม่พบตัวละคร กรุณาเลือกใหม่')
        return self._directory(project_id) / f'{character_id}.json'

    def _load(self, project_id: str, character_id: str) -> dict:
        try:
            return json.loads(self._metadata(project_id, character_id).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CharacterError('ไม่พบตัวละครในโปรเจกต์นี้ อาจถูกลบแล้ว กรุณาเลือกใหม่') from exc

    def _image(self, project_id: str, filename: str) -> Path:
        if not re.fullmatch(r'[a-f0-9]{32}\.png', filename):
            raise CharacterError('ชื่อไฟล์ตัวละครไม่ถูกต้อง')
        return self._directory(project_id) / filename

    def list_characters(self, project_id: str) -> list[dict]:
        with self._lock:
            result = []
            for file in self._directory(project_id).glob('*.json'):
                try:
                    result.append(self._load(project_id, file.stem))
                except CharacterError:
                    continue
            return sorted(result, key=lambda item: (item['created_at'], item['id']))

    def save(self, project_id: str, name: str, appearance: str, outfits: list[dict], voice_id: str | None,
             images: list[tuple[str, bytes]], character_id: str | None = None) -> dict:
        directory = self._directory(project_id)
        name, appearance = name.strip(), appearance.strip()
        if not name or len(name) > 80 or not appearance or len(appearance) > 4000:
            raise CharacterError('กรุณาใส่ชื่อตัวละคร 1–80 และลักษณะตัวละคร 1–4,000 ตัวอักษร')
        if not isinstance(outfits, list) or len(outfits) > 10:
            raise CharacterError('บันทึกชุดได้สูงสุด 10 ชุด')
        cleaned_outfits = []
        for item in outfits:
            if not isinstance(item, dict):
                raise CharacterError('ข้อมูลชุดไม่ถูกต้อง')
            outfit_name = str(item.get('name', '')).strip()
            description = str(item.get('description', '')).strip()
            if not outfit_name or len(outfit_name) > 80 or not description or len(description) > 1000:
                raise CharacterError('แต่ละชุดต้องมีชื่อและรายละเอียด (ชื่อไม่เกิน 80 รายละเอียดไม่เกิน 1,000 ตัวอักษร)')
            if outfit_name in [outfit['name'] for outfit in cleaned_outfits]:
                raise CharacterError('ชื่อชุดต้องไม่ซ้ำกัน')
            cleaned_outfits.append({'name': outfit_name, 'description': description})
        if voice_id:
            try:
                self.voices.get_audio(voice_id)
            except ValueError as exc:
                raise CharacterError('ไม่พบเสียงประจำตัว กรุณาเลือกเสียงใหม่หรือไม่ใช้เสียง') from exc
        if len(images) > MAX_CHARACTER_IMAGES or (not character_id and not images):
            raise CharacterError('กรุณาแนบรูปตัวละคร 1–3 รูป')
        for filename, data in images:
            if Path(filename).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'):
                raise CharacterError('รูปตัวละครรองรับ PNG, JPEG และ WebP')
            if not data or len(data) > MAX_IMAGE_BYTES:
                raise CharacterError('รูปแต่ละไฟล์ต้องไม่ว่างและมีขนาดไม่เกิน 10 MB')
        ffmpeg = _find_executable('ffmpeg') if images else None
        if images and not ffmpeg:
            raise CharacterError('ไม่พบ FFmpeg สำหรับตรวจและบันทึกรูป')
        directory.mkdir(parents=True, exist_ok=True)
        prepared = []
        with tempfile.TemporaryDirectory(prefix='.upload-', dir=directory) as temporary:
            for index, (filename, data) in enumerate(images):
                extension = Path(filename).suffix.lower()
                source = Path(temporary) / f'source{index}{extension}'
                destination = Path(temporary) / f'{uuid.uuid4().hex}.png'
                source.write_bytes(data)
                decoder = {'.png':'png', '.jpg':'mjpeg', '.jpeg':'mjpeg', '.webp':'webp'}[extension]
                try:
                    completed = subprocess.run([
                        ffmpeg, '-nostdin', '-v', 'error', '-y', '-max_alloc', '134217728',
                        '-protocol_whitelist', 'file,pipe', '-c:v', decoder, '-i', str(source),
                        '-frames:v', '1', '-vf', "scale=w='min(2048,iw)':h='min(2048,ih)':force_original_aspect_ratio=decrease",
                        str(destination),
                    ], capture_output=True, timeout=30,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                    if completed.returncode or not destination.is_file():
                        raise CharacterError('เปิดรูปตัวละครไม่ได้ กรุณาใช้รูป PNG, JPEG หรือ WebP ที่สมบูรณ์')
                except (OSError, subprocess.TimeoutExpired) as exc:
                    raise CharacterError('ประมวลผลรูปไม่สำเร็จ กรุณาลองรูปใหม่') from exc
                prepared.append(destination)
            with self._lock:
                previous = self._load(project_id, character_id) if character_id else None
                character_id = character_id or uuid.uuid4().hex
                image_names = [path.name for path in prepared] if prepared else previous['images']
                now = datetime.now(timezone.utc).isoformat()
                profile = {'id': character_id, 'project_id': project_id, 'name': name, 'appearance': appearance,
                           'outfits': cleaned_outfits, 'voice_id': voice_id or None, 'images': image_names,
                           'image_count': len(image_names), 'created_at': previous['created_at'] if previous else now,
                           'updated_at': now}
                moved = []
                metadata = self._metadata(project_id, character_id)
                staging = metadata.with_suffix('.tmp')
                try:
                    for path in prepared:
                        target = self._image(project_id, path.name)
                        path.replace(target)
                        moved.append(target)
                    staging.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
                    staging.replace(metadata)
                except OSError:
                    for path in moved:
                        path.unlink(missing_ok=True)
                    staging.unlink(missing_ok=True)
                    raise
                if previous and prepared:
                    for filename in previous['images']:
                        self._image(project_id, filename).unlink(missing_ok=True)
                return profile

    def get_image(self, project_id: str, character_id: str, index: int) -> Path:
        with self._lock:
            profile = self._load(project_id, character_id)
            if index < 0 or index >= len(profile['images']):
                raise CharacterError('ไม่พบรูปตัวละครนี้')
            target = self._image(project_id, profile['images'][index])
            if not target.is_file():
                raise CharacterError('ไฟล์รูปตัวละครหายไป กรุณาแก้ไขและแนบรูปใหม่')
            return target

    def delete(self, project_id: str, character_id: str):
        with self._lock:
            profile = self._load(project_id, character_id)
            self._metadata(project_id, character_id).unlink()
            for filename in profile['images']:
                self._image(project_id, filename).unlink(missing_ok=True)

    def prepare(self, project_id: str, selections: list[dict], prompt: str, workflow_type: str,
                reference_names: list[str], audio_reference_names: list[str]) -> dict:
        reference_names, audio_reference_names = list(reference_names), list(audio_reference_names)
        use_references = workflow_type in ('REF2VA', 'REF2VA_LOW')
        cast = []
        seen = set()
        # Validate the entire selection and limits before sending any assets.
        with self._lock:
            for selection in selections:
                character_id = selection.get('id', '')
                if character_id in seen:
                    raise CharacterError('เลือกตัวละครซ้ำกัน กรุณาตรวจรายการตัวละคร')
                seen.add(character_id)
                profile = self._load(project_id, character_id)
                selected_outfit = selection.get('outfit') or ''
                outfit = next((item for item in profile['outfits'] if item['name'] == selected_outfit), None)
                if selected_outfit and not outfit:
                    raise CharacterError(f'ไม่พบชุด {selected_outfit} ของ {profile["name"]} กรุณาเลือกชุดใหม่')
                outfit = outfit or (profile['outfits'][0] if profile['outfits'] else None)
                files = [self._image(project_id, name).read_bytes() for name in profile['images']] if use_references else []
                if use_references and profile.get('voice_id'):
                    try:
                        self.voices.get_audio(profile['voice_id'])
                    except ValueError as exc:
                        raise CharacterError(f'เสียงของ {profile["name"]} ถูกลบแล้ว กรุณาแก้ไขตัวละคร') from exc
                cast.append((profile, outfit, files))
        if use_references and (len(reference_names) + sum(len(files) for _, _, files in cast) > 9 or
                               len(audio_reference_names) + len({p['voice_id'] for p, _, _ in cast if p.get('voice_id')}) > 3):
            raise CharacterError('รูปอ้างอิงรวมต้องไม่เกิน 9 รูป และเสียงอ้างอิงรวมต้องไม่เกิน 3 ไฟล์ กรุณาลดตัวละครหรือไฟล์แนบ')
        descriptions = []
        snapshots = []
        voices = {}
        for profile, outfit, files in cast:
            mapping = []
            for index, data in enumerate(files):
                result = comfy.upload_image_bytes(f'character_{profile["id"]}_{profile["images"][index]}', data, 'image/png')
                name = str(result.get('name') or '')
                folder = str(result.get('subfolder') or '').strip('/')
                stored = f'{folder}/{name}' if folder else name
                if not name or '\\' in stored or stored.startswith('/') or '..' in stored.split('/'):
                    raise CharacterError('ComfyUI คืนชื่อไฟล์รูปไม่ถูกต้อง')
                reference_names.append(stored)
                mapping.append(f'<Picture {len(reference_names)}>')
            line = f'Character {profile["name"]}: {profile["appearance"]}'
            if mapping:
                line += f' Identity references: {", ".join(mapping)}. Preserve the same face, hair and body identity.'
            if outfit:
                line += f' Clothing appearance (visual only): {outfit["description"]}.'
            if use_references and profile.get('voice_id'):
                voice_id = profile['voice_id']
                if voice_id not in voices:
                    voice = self.voices.prepare(voice_id)
                    audio_reference_names.append(voice['audio'])
                    voices[voice_id] = len(audio_reference_names)
                line += f' Voice reference: <Audio {voices[voice_id]}> belongs to {profile["name"]}.'
            descriptions.append(line)
            snapshots.append({'id':profile['id'], 'name':profile['name'], 'outfit':outfit['name'] if outfit else '',
                              'voice_id':profile.get('voice_id')})
        return {'prompt': prompt + ('\n\nProject character continuity (production notes, not dialogue):\n'
                                   'Use these notes only to maintain visual identity, clothing, and voice identity. '
                                   'Do not speak, narrate, or display these notes as subtitles or on-screen text. '
                                   'Spoken dialogue must come only from dialogue explicitly requested in the scene prompt above.\n'
                                   + '\n'.join(descriptions) if descriptions else ''),
                'reference_names': reference_names, 'audio_reference_names': audio_reference_names, 'characters': snapshots}


character_store = CharacterStore(config.OUTPUTS_DIR / 'characters')
