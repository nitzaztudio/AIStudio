"""Durable single-process editing queue, independent of the ComfyUI GPU queue."""
from __future__ import annotations

import copy
import json
import logging
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.services.editor_models import EditorDraft, timeline_key

log = logging.getLogger(__name__)


class EditorError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc).isoformat()


class EditorService:
    def __init__(self, root: Path, pipeline=None):
        self.root = root.resolve()
        self.base = self.root / 'editor'
        self.pipeline = pipeline
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._worker = None

    def _path(self, collection, id):
        if not re.fullmatch(r'[a-f0-9]{32}', id):
            raise EditorError('ไม่พบรายการ', 404)
        return self.base / collection / f'{id}.json'

    def _read(self, collection, id):
        try:
            return json.loads(self._path(collection, id).read_text(encoding='utf-8'))
        except FileNotFoundError:
            raise EditorError('ไม่พบรายการ', 404)

    def _write(self, collection, data):
        path = self._path(collection, data['id'])
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f'.{uuid.uuid4().hex}.tmp')
        try:
            tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding='utf-8')
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)

    def _list(self, collection):
        items = []
        for path in (self.base / collection).glob('*.json'):
            try:
                items.append(json.loads(path.read_text(encoding='utf-8')))
            except (OSError, ValueError):
                log.warning('Ignoring unreadable editor record')
        return sorted(items, key=lambda x: x['created_at'], reverse=True)

    def source(self, path):
        target = (self.root / path).resolve()
        if not target.is_relative_to(self.root / 'videos') or not target.is_file():
            raise EditorError('ไม่พบไฟล์ Shot ในคลังมีเดีย', 404)
        return target

    def end_card_path(self, name):
        if not re.fullmatch(r'[a-f0-9]{32}\.png', name):
            raise EditorError('ไม่พบ End Card', 404)
        target = (self.base / 'end-cards' / name).resolve()
        if not target.is_relative_to(self.base.resolve()) or not target.is_file():
            raise EditorError('ไม่พบ End Card', 404)
        return target

    def get_draft(self, id):
        with self._lock:
            return self._read('drafts', id)

    def list_drafts(self):
        with self._lock:
            return self._list('drafts')

    def delete_draft(self, id, revision):
        with self._lock:
            draft = self.get_draft(id)
            if draft['revision'] != revision:
                raise EditorError('ร่างนี้มีการแก้ไขใหม่ กรุณาเปิดร่างล่าสุดก่อนลบ', 409)
            if any(job['draft_id'] == id and job['status'] in {'queued', 'running'} for job in self.list_jobs()):
                raise EditorError('ร่างนี้มีงานในคิวหรือกำลังประมวลผล กรุณารอให้เสร็จหรือยกเลิกงานก่อนลบ', 409)
            # Only remove the draft metadata. Sources, shared assets and completed jobs remain available.
            self._path('drafts', id).unlink()
            return {'id': id, 'deleted': True}

    def save_draft(self, draft: EditorDraft, id=None):
        with self._lock:
            previous = self._read('drafts', id) if id else None
            if previous and draft.revision != previous['revision']:
                raise EditorError('ร่างมีซับหรือข้อมูลใหม่บน backend กรุณาโหลดร่างล่าสุดก่อนบันทึก เพื่อไม่เขียนทับข้อมูลใหม่', 409)
            for shot in draft.shots:
                self.source(shot.path)
            for layer in draft.layers:
                if layer.kind == 'video':
                    self.source(layer.path)
            for music in draft.music:
                if not self.pipeline:
                    raise EditorError('บริการเสียงยังไม่พร้อม')
                self.pipeline.audio_source(music.path)
            if draft.end_card:
                self.end_card_path(draft.end_card.image)
            data = draft.model_dump()
            if draft.subtitle_key == 'retimed-v1' and draft.subtitle_backup:
                # Frontend explicitly mapped validated cue times to the new timeline.
                data['subtitle_key'] = timeline_key(draft)
            elif draft.subtitle_key != timeline_key(draft):
                # Preserve editable text and original timing; never burn stale captions.
                data.update(subtitle_key=None, burn_subtitles=False)
            data.update(id=id or uuid.uuid4().hex, created_at=previous['created_at'] if previous else now(),
                        updated_at=now(), revision=(previous.get('revision', 0) + 1) if previous else 1)
            self._write('drafts', data)
            return data

    def duplicate(self, id):
        data = EditorDraft.model_validate(self.get_draft(id))
        data.title = (data.title[:180] + ' (สำเนา)')
        return self.save_draft(data)

    def get_job(self, id):
        with self._lock:
            return self._availability(self._read('jobs', id))

    def _availability(self, job):
        relative = (job.get('result') or {}).get('video_path')
        target = (self.root / relative).resolve() if relative else None
        job['files_available'] = bool(target and target.is_relative_to(self.root / 'videos') and target.is_file())
        return job

    def list_jobs(self):
        with self._lock:
            return [self._availability(job) for job in self._list('jobs')]

    def mark_history_synced(self, id):
        with self._lock:
            job = self.get_job(id)
            if job['status'] != 'completed' or job['kind'] != 'export' or not job['files_available']:
                raise EditorError('ไม่มีไฟล์ส่งออกสำหรับบันทึกประวัติ', 409)
            return self._update_job(id, history_synced=True)

    def _update_job(self, id, **changes):
        with self._lock:
            data = self._read('jobs', id)
            data.update(changes, updated_at=now())
            self._write('jobs', data)
            return data

    def submit(self, draft_id, kind):
        if kind not in {'transcribe', 'export'}:
            raise EditorError('ชนิดงานไม่ถูกต้อง')
        with self._lock:
            data = self.get_draft(draft_id)
            draft = EditorDraft.model_validate(data)
            if not draft.shots:
                raise EditorError('เลือกอย่างน้อย 1 Shot')
            for shot in draft.shots:
                self.source(shot.path)
            caps = self.pipeline.capabilities()
            required = 'transcribe_ready' if kind == 'transcribe' else 'render_ready'
            if not caps.get(required):
                raise EditorError('ระบบยังไม่พร้อม: ' + '; '.join(caps.get('issues', [])))
            if kind == 'export':
                for layer in draft.layers:
                    if layer.kind == 'video':
                        self.source(layer.path)
                    elif layer.enabled and not caps.get('layers_ready'):
                        raise EditorError('ข้อความต้องมี FFmpeg libass และฟอนต์ กรุณาตรวจการตั้งค่า')
            if kind == 'export' and draft.burn_subtitles:
                if not caps.get('burn_ready'):
                    raise EditorError('การฝังซับต้องมี FFmpeg libass และฟอนต์ภาษาไทย')
                if draft.subtitle_key != timeline_key(draft):
                    raise EditorError('กรุณาสร้างซับสำหรับ Shot ชุดปัจจุบันก่อน')
            if draft.end_card:
                self.end_card_path(draft.end_card.image)
            # Repeated HTTP submissions while a job is active return the same snapshot.
            for existing in self.list_jobs():
                if existing['draft_id'] == draft_id and existing['kind'] == kind and existing['revision'] == data['revision'] and existing['status'] in {'queued', 'running'}:
                    return existing
            job = dict(id=uuid.uuid4().hex, draft_id=draft_id, revision=data['revision'], kind=kind,
                       snapshot=copy.deepcopy(data), status='queued', stage='queued', cancel_requested=False,
                       created_at=now(), updated_at=now(), result=None, error=None, history_synced=False)
            self._write('jobs', job)
            self._wake.set()
            return job

    def retry(self, id):
        with self._lock:
            old = self.get_job(id)
            if old['status'] not in {'failed', 'cancelled'}:
                raise EditorError('ลองใหม่ได้เฉพาะงานที่ล้มเหลวหรือยกเลิกแล้ว')
            if old['kind'] == 'transcribe':
                self.get_draft(old['draft_id'])
            # Retry the immutable original, even when the draft has since changed.
            for shot in EditorDraft.model_validate(old['snapshot']).shots:
                self.source(shot.path)
            job = copy.deepcopy(old)
            job.update(id=uuid.uuid4().hex, status='queued', stage='queued', cancel_requested=False,
                       created_at=now(), updated_at=now(), result=None, error=None, history_synced=False)
            self._write('jobs', job)
            self._wake.set()
            return job

    def cancel(self, id):
        with self._lock:
            job = self.get_job(id)
            if job['status'] in {'queued', 'running'}:
                return self._update_job(id, cancel_requested=True,
                                        status='cancelled' if job['status'] == 'queued' else 'running')
            return job

    def recover(self):
        with self._lock:
            for job in self.list_jobs():
                if job['status'] == 'running':
                    if hasattr(self.pipeline, 'recover_job'):
                        self.pipeline.recover_job(job['id'])
                    self._update_job(job['id'], status='failed', stage='interrupted',
                                     error='Backend หยุดระหว่างทำงาน กรุณากดลองใหม่')

    def start_worker(self):
        if self._worker and self._worker.is_alive():
            return
        self.recover()
        self._stop.clear()
        self._worker = threading.Thread(target=self._loop, name='editor-worker', daemon=True)
        self._worker.start()

    def stop_worker(self):
        self._stop.set()
        self._wake.set()
        if self._worker:
            self._worker.join(timeout=8)

    def _loop(self):
        while not self._stop.is_set():
            try:
                with self._lock:
                    jobs = [j for j in reversed(self.list_jobs()) if j['status'] == 'queued']
                    job = self._update_job(jobs[0]['id'], status='running', stage='preparing') if jobs else None
                if job:
                    self._execute(job)
                    continue
            except Exception:
                log.exception('Editor queue iteration failed')
            self._wake.wait(.5)
            self._wake.clear()

    def _execute(self, job):
        id = job['id']
        def cancelled():
            return self._stop.is_set() or self.get_job(id)['cancel_requested']
        try:
            result = self.pipeline.run(job, lambda s: self._update_job(id, stage=s), cancelled)
            with self._lock:
                if cancelled():
                    if hasattr(self.pipeline, 'discard'):
                        self.pipeline.discard(id)
                    raise InterruptedError()
                if job['kind'] == 'transcribe':
                    draft = self.get_draft(job['draft_id'])
                    applied = (timeline_key(draft) == timeline_key(job['snapshot'])
                               and draft['subtitles'] == job['snapshot']['subtitles']
                               and draft['subtitle_key'] == job['snapshot']['subtitle_key'])
                    if applied:
                        backup = draft.get('subtitle_backup') or (dict(subtitles=draft['subtitles'],
                            duration=draft['subtitle_duration'], key=draft['subtitle_key'])
                            if draft['subtitles'] and draft.get('subtitle_duration') else None)
                        draft.update(subtitles=result['segments'], subtitle_key=timeline_key(job['snapshot']), subtitle_backup=backup,
                                     subtitle_duration=result['duration'], revision=draft['revision'] + 1, updated_at=now())
                        self._write('drafts', draft)
                    result['applied'] = applied
                self._update_job(id, status='completed', stage='completed', result=result)
        except InterruptedError:
            self._update_job(id, status='cancelled', stage='cancelled', error=None)
        except Exception as exc:
            log.exception('Editor job failed')
            self._update_job(id, status='failed', stage='failed', error=str(exc)[:1500])
