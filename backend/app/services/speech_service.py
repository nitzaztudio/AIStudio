"""Persistent audio-only jobs executed by ComfyUI's shared GPU queue."""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core import config
from app.services import comfyui_client as comfy
from app.services.speech_errors import SpeechError
from app.services.speech_voice_service import VoiceStore

DEFAULT_MODEL = "dots.tts SOAR BF16 (auto-download)"
MAX_TEXT_LENGTH = 1000
AUDIO_EXTENSIONS = {".mp3", ".flac"}


def node_info() -> dict[str, Any]:
    info = {}
    for name in ("DotsTTSLoadModel", "DotsTTSGenerate", "SaveAudioMP3", "SaveAudio", "DotsTTSVoiceClone", "LoadAudio"):
        info.update(comfy._http_request("GET", f"/object_info/{name}", timeout=10))
    return info


def model_choices(info: dict) -> list[str]:
    spec = info.get("DotsTTSLoadModel", {}).get("input", {}).get("required", {}).get("model", [])
    if spec and isinstance(spec[0], list):
        return spec[0]
    if len(spec) > 1 and isinstance(spec[1], dict):
        return spec[1].get("options", [])
    return []


def build_workflow(text: str, model: str, seed: int, format: str, job_id: str, voice: dict | None = None) -> dict:
    fast = " MF " in model
    workflow = {
        "1": {"class_type": "DotsTTSLoadModel", "inputs": {
            "model": model, "device": "auto", "dtype": "auto", "attention": "sdpa",
            "download_if_missing": True, "compile": False,
        }},
        "2": {"class_type": "DotsTTSGenerate", "inputs": {
            "dotstts_model": ["1", 0], "text": text, "language": "TH", "seed": seed,
            "steps": 4 if fast else 10, "CFG": 0.0 if fast else 1.2,
            "normalize_text": False, "max_audio_patches": 500,
        }},
        "3": {"class_type": "SaveAudioMP3" if format == "mp3" else "SaveAudio", "inputs": {
            "audio": ["2", 0], "filename_prefix": f"speech/{job_id}",
            **({"quality": "320k"} if format == "mp3" else {}),
        }},
    }
    if voice:
        workflow['2']['class_type'] = 'DotsTTSVoiceClone'
        workflow['2']['inputs'].update(reference_audio=['4', 0], reference_text=voice['reference_text'])
        workflow['4'] = {'class_type': 'LoadAudio', 'inputs': {'audio': voice['audio']}}
    return workflow


class SpeechService:
    def __init__(self, root: Path, voice_store: VoiceStore | None = None):
        self.root = root
        self.voices = voice_store or VoiceStore(root / "voices")
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None

    def start_worker(self):
        if self._worker and self._worker.is_alive():
            return
        self._stop.clear()
        self._worker = threading.Thread(target=self._worker_loop, name='speech-results', daemon=True)
        self._worker.start()

    def stop_worker(self):
        self._stop.set()
        if self._worker:
            self._worker.join(timeout=5)

    def _worker_loop(self):
        while not self._stop.is_set():
            try:
                self.reconcile_jobs()
            except Exception:
                import logging
                logging.getLogger(__name__).exception('Speech result reconciliation failed')
            self._stop.wait(4)


    def _ensure_root(self):
        self.root.mkdir(parents=True, exist_ok=True)

    def _save(self, job: dict):
        with self._lock:
            self._ensure_root()
            target = self.root / f"{job['id']}.json"
            temporary = target.with_suffix('.tmp')
            temporary.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding='utf-8')
            temporary.replace(target)

    def _connection_error(self, job_id: str, error: Exception):
        # Submission may have completed while the network request was waiting.
        # Merge only the error into the latest record, never an old snapshot.
        with self._lock:
            latest = self._load(job_id)
            latest['connection_error'] = str(error)
            self._save(latest)

    def _load(self, job_id: str) -> dict:
        if not re.fullmatch(r'[a-f0-9]{32}', job_id):
            raise SpeechError('ไม่พบงานเสียงนี้')
        try:
            return json.loads((self.root / f'{job_id}.json').read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise SpeechError('ไม่พบงานเสียงนี้') from exc

    def status(self) -> dict:
        try:
            info = node_info()
            missing = [n for n in ('DotsTTSLoadModel', 'DotsTTSGenerate', 'SaveAudioMP3', 'SaveAudio') if n not in info]
            models = model_choices(info)
            return {
                'ready': not missing and bool(models), 'connected': True,
                'voice_cloning_ready': all(n in info for n in ('DotsTTSVoiceClone', 'LoadAudio')),
                'models': models, 'default_model': DEFAULT_MODEL if DEFAULT_MODEL in models else (models[0] if models else ''),
                'missing_nodes': missing,
                'message': ('พร้อมสร้างเสียงพูดภาษาไทย' if not missing and models else
                            'ยังไม่พบ Dots TTS: ติดตั้ง custom node แล้วรีสตาร์ต ComfyUI'),
                'max_text_length': MAX_TEXT_LENGTH,
            }
        except Exception as exc:
            return {'ready': False, 'connected': False, 'models': [], 'missing_nodes': [],
                    'message': f'เชื่อมต่อ ComfyUI ไม่สำเร็จ: {exc}', 'max_text_length': MAX_TEXT_LENGTH, 'voice_cloning_ready': False}

    def create(self, text: str, model: str = DEFAULT_MODEL, seed: int = -1, format: str = 'mp3', voice_id: str | None = None) -> dict:
        text = text.strip()
        if not text or len(text) > MAX_TEXT_LENGTH:
            raise SpeechError(f'กรุณาใส่ข้อความ 1–{MAX_TEXT_LENGTH:,} ตัวอักษร')
        if format not in ('mp3', 'flac'):
            raise SpeechError('รองรับไฟล์ MP3 และ FLAC เท่านั้น')
        if seed < -1 or seed > 2147483647:
            raise SpeechError('Seed ต้องอยู่ระหว่าง -1 ถึง 2147483647')
        status = self.status()
        if not status['ready']:
            raise SpeechError(status['message'])
        if model not in status['models']:
            raise SpeechError('ไม่พบโมเดลที่เลือกใน ComfyUI กรุณาตรวจสอบอีกครั้ง')
        voice = None
        if voice_id:
            if not status.get('voice_cloning_ready'):
                raise SpeechError('ComfyUI ยังไม่มี DotsTTSVoiceClone หรือ LoadAudio กรุณาติดตั้ง node และรีสตาร์ต ComfyUI')
            try:
                voice = self.voices.prepare(voice_id)
            except comfy.ComfyUIError as exc:
                raise SpeechError(f'ส่งเสียงต้นแบบไป ComfyUI ไม่สำเร็จ: {exc}') from exc
        job_id = uuid.uuid4().hex
        seed = secrets.randbelow(2147483646) + 1 if seed == -1 else seed
        job = {'id': job_id, 'text': text, 'model': model, 'seed': seed, 'format': format,
               'status': 'SUBMITTING', 'message': 'กำลังส่งงานไป ComfyUI',
               'created_at': datetime.now(timezone.utc).isoformat(), 'prompt_id': None,
               'audio_path': None, 'error': None, 'voice_id': voice_id or None,
               'voice_name': voice['name'] if voice else None, 'voice_gender': voice['gender'] if voice else None}
        self._save(job)
        try:
            prompt_id, _, _ = comfy.submit_prompt(build_workflow(text, model, seed, format, job_id, voice=voice))
        except Exception as exc:
            job.update(status='FAILED', error=str(exc), message='ส่งงานไม่สำเร็จ')
            self._save(job)
            raise SpeechError(str(exc)) from exc
        job.update(prompt_id=prompt_id, status='PENDING', message='รอในคิว ComfyUI')
        self._save(job)
        return job

    def _refresh(self, job: dict, queue: dict | None) -> dict:
        if job['status'] in ('DONE', 'FAILED'):
            return job
        if not job.get('prompt_id'):
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(job['created_at'])).total_seconds()
            if age < 120:
                return job
            job.update(status='FAILED', error='Backend หยุดระหว่างส่งงาน กรุณาสร้างใหม่', message='ส่งงานไม่สำเร็จ')
            self._save(job)
            return job
        prompt_id = job['prompt_id']
        history = comfy.get_history(prompt_id)
        entry = history.get(prompt_id)
        if entry:
            status = entry.get('status') or {}
            messages = status.get('messages') or []
            failures = [item for item in messages if item[0] in ('execution_error', 'execution_interrupted')]
            if status.get('status_str') == 'error' or failures:
                detail = failures[-1][1].get('exception_message', 'การสร้างเสียงถูกหยุด') if failures else 'ComfyUI สร้างเสียงไม่สำเร็จ'
                job.update(status='FAILED', error=detail, message='สร้างเสียงไม่สำเร็จ')
            elif status.get('completed') or status.get('status_str') == 'success':
                files = [f for f in comfy.extract_output_files(entry)
                         if Path(f['filename']).suffix.lower() in AUDIO_EXTENSIONS and str(f['node_id']) == '3']
                if not files:
                    job.update(status='FAILED', error='ComfyUI ทำงานเสร็จแต่ไม่พบไฟล์เสียง', message='ไม่พบผลลัพธ์เสียง')
                else:
                    suffix = Path(files[0]['filename']).suffix.lower()
                    destination = self.root / f"{job['id']}{suffix}"
                    temporary = destination.with_suffix('.part')
                    comfy.download_output_file(files[0], temporary)
                    if not temporary.stat().st_size:
                        temporary.unlink(missing_ok=True)
                        raise SpeechError('ไฟล์เสียงจาก ComfyUI ว่างเปล่า กรุณาลองตรวจสอบอีกครั้ง')
                    temporary.replace(destination)
                    job.update(status='DONE', audio_path=f"speech/{destination.name}", message='สร้างเสียงเสร็จแล้ว',
                               completed_at=datetime.now(timezone.utc).isoformat())
        elif queue is not None:
            running = {str(item[1]) for item in queue.get('queue_running', [])}
            pending = {str(item[1]) for item in queue.get('queue_pending', [])}
            if prompt_id in running:
                job.update(status='RUNNING', message='กำลังสร้างเสียง (ครั้งแรกอาจกำลังดาวน์โหลดโมเดล)')
                job.pop('missing_since', None)
            elif prompt_id in pending:
                job.update(status='PENDING', message='รอในคิว ComfyUI')
                job.pop('missing_since', None)
            else:
                # History may appear just after the queue snapshot: allow a grace period.
                since = job.setdefault('missing_since', time.time())
                if time.time() - since > 60:
                    job.update(status='FAILED', error='ไม่พบงานใน ComfyUI อาจถูกรีสตาร์ตหรือล้างคิว กรุณาสร้างใหม่', message='ไม่พบงานในคิว')
        self._save(job)
        return job

    def list_jobs(self) -> list[dict]:
        # Disk reads only: offline ComfyUI must never block history or playback.
        with self._lock:
            self._ensure_root()
            jobs = []
            for path in self.root.glob('*.json'):
                try:
                    jobs.append(self._load(path.stem))
                except SpeechError:
                    continue
            return sorted(jobs, key=lambda j: (j['created_at'], j['id']), reverse=True)

    def reconcile_jobs(self) -> list[dict]:
        jobs = self.list_jobs()
        active = [j for j in jobs if j['status'] not in ('DONE', 'FAILED')]
        if not active:
            return jobs
        try:
            queue = comfy._http_request('GET', '/queue', timeout=5)
        except Exception as exc:
            for job in active:
                self._connection_error(job['id'], exc)
            return self.list_jobs()
        for job in active:
            if self._stop.is_set():
                break
            job.pop('connection_error', None)
            try:
                self._refresh(job, queue)
            except Exception as exc:
                self._connection_error(job['id'], exc)
        return self.list_jobs()

    def get_audio(self, job_id: str) -> Path:
        with self._lock:
            job = self._load(job_id)
            if job['status'] != 'DONE':
                raise SpeechError('ไฟล์เสียงยังไม่พร้อม')
            name = Path(job.get('audio_path') or '').name
            target = (self.root / name).resolve()
            if target.parent != self.root.resolve() or target.suffix not in AUDIO_EXTENSIONS or not target.is_file():
                raise SpeechError('ไม่พบไฟล์เสียง')
            return target


speech_service = SpeechService(config.OUTPUTS_DIR / 'speech')
