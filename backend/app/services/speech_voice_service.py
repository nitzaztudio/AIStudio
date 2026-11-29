"""Reusable voice references, normalized locally and uploaded to the current ComfyUI."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import threading
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path

from app.services import comfyui_client as comfy
from app.services.media_processor import _find_executable
from app.services.speech_errors import SpeechError

MAX_VOICE_BYTES = 20 * 1024 * 1024
VOICE_EXTENSIONS = {'.wav', '.mp3', '.flac', '.ogg', '.m4a'}


class VoiceStore:
    def __init__(self, root: Path):
        self.root = root
        self._lock = threading.RLock()

    def _path(self, voice_id: str, suffix: str) -> Path:
        if not re.fullmatch(r'[a-f0-9]{32}', voice_id):
            raise SpeechError('ไม่พบเสียงต้นแบบนี้ กรุณาเลือกเสียงใหม่')
        return self.root / f'{voice_id}{suffix}'

    def _load(self, voice_id: str) -> dict:
        try:
            return json.loads(self._path(voice_id, '.json').read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise SpeechError('ไม่พบเสียงต้นแบบนี้ กรุณาเลือกเสียงใหม่') from exc

    def list_voices(self) -> list[dict]:
        with self._lock:
            if not self.root.exists():
                return []
            voices = []
            for path in self.root.glob('*.json'):
                try:
                    profile = self._load(path.stem)
                    if self._path(path.stem, '.wav').is_file():
                        voices.append(profile)
                except SpeechError:
                    continue
            return sorted(voices, key=lambda v: (v['created_at'], v['id']), reverse=True)

    def create(self, name: str, gender: str, reference_text: str, filename: str, data: bytes) -> dict:
        name, reference_text = name.strip(), reference_text.strip()
        extension = Path(filename).suffix.lower()
        if not name or len(name) > 80:
            raise SpeechError('กรุณาตั้งชื่อเสียง 1–80 ตัวอักษร')
        if gender not in ('male', 'female', 'other'):
            raise SpeechError('กรุณาเลือกหมวดเสียง ชาย หญิง หรืออื่น ๆ')
        if not reference_text or len(reference_text) > 2000:
            raise SpeechError('กรุณาใส่ข้อความที่พูดในคลิปต้นแบบ 1–2,000 ตัวอักษร')
        if extension not in VOICE_EXTENSIONS:
            raise SpeechError('เสียงต้นแบบรองรับ WAV, MP3, FLAC, OGG และ M4A')
        if not data or len(data) > MAX_VOICE_BYTES:
            raise SpeechError('ไฟล์เสียงต้องไม่ว่างและมีขนาดไม่เกิน 20 MB')
        demuxer = {'.wav': 'wav', '.mp3': 'mp3', '.flac': 'flac', '.ogg': 'ogg', '.m4a': 'mov'}[extension]
        ffmpeg = _find_executable('ffmpeg')
        if not ffmpeg:
            raise SpeechError('ไม่พบ FFmpeg กรุณาตรวจการตั้งค่า FFmpeg ในระบบ')
        self.root.mkdir(parents=True, exist_ok=True)
        voice_id = uuid.uuid4().hex
        with tempfile.TemporaryDirectory(prefix='.upload-', dir=self.root) as directory:
            source = Path(directory) / f'source{extension}'
            normalized = Path(directory) / 'sample.wav'
            source.write_bytes(data)
            try:
                result = subprocess.run([
                    ffmpeg, '-nostdin', '-v', 'error', '-y', '-protocol_whitelist', 'file,pipe',
                    '-f', demuxer, '-i', str(source), '-map', '0:a:0', '-vn', '-t', '16',
                    '-ac', '1', '-ar', '24000', '-c:a', 'pcm_s16le', str(normalized),
                ], capture_output=True, timeout=30,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                if result.returncode != 0:
                    raise SpeechError('เปิดไฟล์เสียงไม่ได้ กรุณาใช้ไฟล์เสียงที่เล่นได้ตามปกติ')
                with wave.open(str(normalized)) as audio:
                    duration = audio.getnframes() / audio.getframerate()
            except (OSError, wave.Error, subprocess.TimeoutExpired) as exc:
                raise SpeechError('ประมวลผลเสียงต้นแบบไม่สำเร็จ กรุณาลองไฟล์ใหม่') from exc
            if duration < 3 or duration > 15.05:
                raise SpeechError('กรุณาใช้คลิปเสียงต้นแบบยาว 3–15 วินาที')
            profile = {'id': voice_id, 'name': name, 'gender': gender, 'reference_text': reference_text,
                       'duration': round(duration, 3), 'created_at': datetime.now(timezone.utc).isoformat()}
            with self._lock:
                target = self._path(voice_id, '.wav')
                normalized.replace(target)
                metadata = self._path(voice_id, '.json')
                temporary = metadata.with_suffix('.tmp')
                try:
                    temporary.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
                    temporary.replace(metadata)
                except OSError:
                    target.unlink(missing_ok=True)
                    temporary.unlink(missing_ok=True)
                    raise
        return profile

    def get_audio(self, voice_id: str) -> Path:
        with self._lock:
            self._load(voice_id)
            path = self._path(voice_id, '.wav')
            if not path.is_file():
                raise SpeechError('ไม่พบไฟล์เสียงต้นแบบ กรุณาอัปโหลดใหม่')
            return path

    def delete(self, voice_id: str):
        with self._lock:
            self._load(voice_id)
            self._path(voice_id, '.json').unlink()
            self._path(voice_id, '.wav').unlink(missing_ok=True)

    def prepare(self, voice_id: str) -> dict:
        # Snapshot before upload: deleting a library entry cannot remove an in-flight input.
        with self._lock:
            profile = self._load(voice_id)
            data = self.get_audio(voice_id).read_bytes()
        result = comfy.upload_image_bytes(f'speech_voice_{voice_id}.wav', data, 'audio/wav')
        name = str(result.get('name') or '')
        subfolder = str(result.get('subfolder') or '').strip('/')
        filename = f'{subfolder}/{name}' if subfolder else name
        if not name or '\\' in filename or filename.startswith('/') or '..' in filename.split('/'):
            raise SpeechError('ComfyUI คืนชื่อไฟล์เสียงต้นแบบไม่ถูกต้อง')
        return {**profile, 'audio': filename}
