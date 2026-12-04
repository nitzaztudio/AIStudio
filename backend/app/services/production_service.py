"""Real API-graph registry and restart-safe ComfyUI production jobs.

Metadata is durable before submission. A lost submit response is never retried
automatically: ComfyUI may already be running the graph.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from app.services import comfyui_client, media_processor

ASSET_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.mp4', '.webm', '.mov', '.mkv',
                    '.wav', '.mp3', '.flac', '.ogg', '.m4a', '.mid', '.midi', '.json',
                    '.txt', '.md', '.csv', '.musicxml', '.xml', '.abc', '.srt'}


def validate_graph(graph: dict) -> None:
    if not isinstance(graph, dict) or not graph or len(graph) > 300:
        raise ValueError('Workflow ต้องมี 1–300 nodes ในรูปแบบ API JSON')
    if len(json.dumps(graph, allow_nan=False).encode('utf-8')) > 2 * 1024 * 1024:
        raise ValueError('Workflow ต้องไม่เกิน 2 MB')
    links = {}
    for ident, node in graph.items():
        if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}', ident):
            raise ValueError('Node ID ไม่ถูกต้อง')
        if not isinstance(node, dict) or not isinstance(node.get('class_type'), str) or not node['class_type'].strip() or not isinstance(node.get('inputs'), dict):
            raise ValueError('ต้อง Export แบบ API JSON ไม่ใช่ workflow สำหรับหน้า canvas')
        links[ident] = []
        for value in node['inputs'].values():
            if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], int):
                if value[0] not in graph or isinstance(value[1], bool) or value[1] < 0:
                    raise ValueError(f'Node {ident}: connection ไม่ถูกต้อง')
                links[ident].append(value[0])
    active, done = set(), set()

    def visit(ident):
        if ident in active:
            raise ValueError('Workflow มี connection วนกลับ')
        if ident in done:
            return
        active.add(ident)
        for dependency in links[ident]:
            visit(dependency)
        active.remove(ident)
        done.add(ident)

    for ident in graph:
        visit(ident)


class ComfyProductionClient:
    def object_info(self):
        return comfyui_client._http_request('GET', '/object_info', timeout=20)

    def submit_prompt(self, workflow):
        client_id = uuid.uuid4().hex
        response = comfyui_client._http_request('POST', '/prompt', payload={
            'prompt': comfyui_client._clean_workflow_for_prompt(workflow), 'client_id': client_id,
        }, timeout=30)
        if not response.get('prompt_id'):
            raise comfyui_client.ComfyUIError('ComfyUI ไม่คืน prompt_id: ' + json.dumps(response, ensure_ascii=False))
        # ComfyUI may accept valid output branches and reject other branches.
        # A returned ID must survive even when node_errors is nonempty.
        return str(response['prompt_id']), client_id, response
    get_history = staticmethod(comfyui_client.get_history)
    download_output_file = staticmethod(comfyui_client.download_output_file)


class ProductionStore:
    def __init__(self, outputs_root: Path, client=None):
        self.outputs_root = outputs_root.resolve()
        self.root = self.outputs_root / 'production'
        self.client = client or ComfyProductionClient()
        self.lock = threading.RLock()
        self._refresh_locks = {}

    def _path(self, group, ident):
        if not re.fullmatch(r'[a-f0-9]{32}', ident):
            raise ValueError('ไม่พบรายการที่เลือก')
        return self.root / group / f'{ident}.json'

    def _write(self, path, record):
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
        try:
            with os.fdopen(handle, 'w', encoding='utf-8') as stream:
                json.dump(record, stream, ensure_ascii=False, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, path)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def _read(self, group, ident):
        try:
            return json.loads(self._path(group, ident).read_text(encoding='utf-8'))
        except FileNotFoundError as exc:
            raise ValueError('ไม่พบรายการที่เลือก') from exc

    def _list(self, group):
        records = []
        for path in (self.root / group).glob('*.json'):
            try:
                records.append(json.loads(path.read_text(encoding='utf-8')))
            except (OSError, ValueError):
                continue
        return sorted(records, key=lambda row: row['created_at'], reverse=True)

    def list_profiles(self):
        with self.lock:
            return self._list('profiles')

    def save_profile(self, profile):
        validate_graph(profile.workflow)
        if not profile.name.strip():
            raise ValueError('กรุณาตั้งชื่อ workflow')
        record = dict(profile.model_dump(), id=uuid.uuid4().hex, created_at=self._now())
        with self.lock:
            self._write(self._path('profiles', record['id']), record)
        return record

    def preflight(self, graph):
        validate_graph(graph)
        info = self.client.object_info()
        if not isinstance(info, dict) or not info:
            raise ValueError('ComfyUI ไม่คืนข้อมูล nodes สำหรับตรวจสอบ')
        errors = []
        for ident, node in graph.items():
            kind = node['class_type']
            if kind not in info:
                errors.append(f'Node {ident}: ยังไม่ได้ติดตั้ง {kind}')
                continue
            inputs = info[kind].get('input', {})
            for key, schema in inputs.get('required', {}).items():
                if schema and schema[0] == 'COMFY_AUTOGROW_V3':
                    options = schema[1] if len(schema) > 1 else {}
                    if options.get('min', 1) == 0 or any(k.startswith(key + '.') for k in node['inputs']):
                        continue
                if key not in node['inputs']:
                    errors.append(f'Node {ident}: ขาด input {key}')
            declared = {**inputs.get('required', {}), **inputs.get('optional', {})}
            for key, value in node['inputs'].items():
                schema = declared.get(key, [])
                if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], int):
                    upstream = info.get(graph[value[0]]['class_type'], {})
                    if 'output' in upstream and value[1] >= len(upstream['output']):
                        errors.append(f'Node {ident}: output index ของ {key} ไม่ถูกต้อง')
                    elif 'output' in upstream and schema and isinstance(schema[0], str):
                        actual = upstream['output'][value[1]]
                        expected = schema[0]
                        if isinstance(actual, str) and expected not in {'COMBO', 'COMFY_AUTOGROW_V3', 'COMFY_DYNAMICCOMBO_V3'}:
                            source_types = {part.strip() for part in actual.split(',')}
                            target_types = {part.strip() for part in expected.split(',')}
                            if '*' not in source_types | target_types and not source_types & target_types:
                                errors.append(f'Node {ident}: {key} ต้องเป็น {expected} แต่ต่อจาก {actual}')
                    continue
                choices = schema[0] if schema and isinstance(schema[0], list) else None
                if schema and schema[0] == 'COMBO' and len(schema) > 1:
                    choices = schema[1].get('options')
                if choices is not None and value not in choices:
                    errors.append(f'Node {ident}: {key} = {value!s} ไม่มีใน ComfyUI (ตรวจโมเดล/ตัวเลือก)')
        return {'ready': not errors, 'errors': errors,
                'node_count': len(graph), 'note': 'ตรวจ node และตัวเลือก ไม่รับรอง VRAM หรือคุณภาพผลลัพธ์'}

    def capabilities(self):
        info = self.client.object_info()
        stages = {'score': ['SheetSage2AudioToABC'], 'music': ['YuE2GenerateMusic'],
                  'storyboard': ['TextEncodeQwenImage21'], 'character': ['TextEncodeQwenImage21'],
                  'video': ['MiniMaxH3ImageToVideo', 'MiniMaxH3ReferenceToVideo']}
        models = {}
        for loader, field in [('UNETLoader', 'unet_name'), ('CLIPLoader', 'clip_name'), ('VAELoader', 'vae_name')]:
            schema = info.get(loader, {}).get('input', {}).get('required', {}).get(field, [])
            models[loader] = schema[0] if schema and isinstance(schema[0], list) else []
        return {'stages': {key: [{'name': name, 'installed': name in info} for name in names] for key, names in stages.items()},
                'models': models, 'note': 'มี node ไม่ได้หมายความว่ามีโมเดลครบ ต้องตรวจ workflow จริงก่อนสั่งงาน'}

    def run(self, request):
        request_data = request.model_dump()
        fingerprint = hashlib.sha256(json.dumps(request_data, sort_keys=True).encode()).hexdigest()
        ident = hashlib.sha256(request.request_id.encode()).hexdigest()[:32]
        with self.lock:
            path = self._path('jobs', ident)
            if path.exists():
                existing = self._read('jobs', ident)
                if existing['fingerprint'] != fingerprint:
                    raise ValueError('request_id นี้ใช้กับงานอื่นแล้ว กรุณาเริ่มคำสั่งใหม่')
                return existing
            profile = self._read('profiles', request.profile_id)
            graph = json.loads(json.dumps(profile['workflow']))
            h3_nodes = [node for node in graph.values() if node['class_type'].startswith('MiniMaxH3')]
            if profile['stage'] == 'video' and not h3_nodes:
                raise ValueError('Use Generator or ShortFilm for unsupported video workflows')
            from app.services.workflow_service import compose_generation_prompt
            for node in h3_nodes:
                prompt = node.get('inputs', {}).get('prompt')
                if not isinstance(prompt, str):
                    raise ValueError('Use Generator or ShortFilm for linked H3 prompts')
                node['inputs']['prompt'] = compose_generation_prompt(prompt, dialogue=[line.model_dump() for line in request.dialogue])
            result = self.preflight(graph)
            if not result['ready']:
                raise ValueError('\n'.join(result['errors']))
            job = dict(id=ident, profile_id=profile['id'], stage=profile['stage'], name=profile['name'],
                       label=request.label, fingerprint=fingerprint, status='uncertain',
                       created_at=self._now(), updated_at=self._now(), prompt_id=None,
                       error='กำลังส่งงาน หากการเชื่อมต่อขาดให้ตรวจคิว ComfyUI ก่อนส่งใหม่', warnings=[], assets=[])
            self._write(path, job)
            try:
                prompt_id, _, response = self.client.submit_prompt(graph)
                job.update(prompt_id=prompt_id, status='queued', error=None)
                if response.get('node_errors'):
                    job['warnings'] = ['ComfyUI รับบางส่วนของ workflow: ' + json.dumps(response['node_errors'], ensure_ascii=False)[:4000]]
            except Exception as exc:
                job['error'] = f'ไม่ทราบว่า ComfyUI รับงานหรือยัง: {exc} — ตรวจคิว ComfyUI ก่อนส่งใหม่'
            self._write(path, job)
            return job

    def get_job(self, ident):
        with self.lock:
            return self._read('jobs', ident)

    def list_jobs(self):
        with self.lock:
            return self._list('jobs')[:200]

    def refresh(self, ident):
        with self.lock:
            # A slow media transfer must not block history/profile reads.
            # Serialize collectors for this job only, avoiding duplicate writes.
            self._path('jobs', ident)
            job_lock = self._refresh_locks.setdefault(ident, threading.Lock())
        with job_lock:
            job = self._read('jobs', ident)
            if job['status'] in {'completed', 'failed', 'uncertain'}:
                return job
            try:
                entry = self.client.get_history(job['prompt_id']).get(job['prompt_id'])
                if not entry:
                    job.update(status='queued', error=None)
                else:
                    status = entry.get('status', {})
                    if status.get('status_str') == 'error':
                        job.update(status='failed', error=json.dumps(status, ensure_ascii=False)[:4000])
                    elif status.get('completed'):
                        files = comfyui_client.extract_output_files(entry)
                        if not files:
                            job.update(status='failed', error='งานจบแล้วแต่ไม่มีไฟล์ผลลัพธ์: เพิ่ม node บันทึกไฟล์ใน workflow')
                        else:
                            job.update(status='collecting', error=None)
                            assets = []
                            if len(files) > 100:
                                raise ValueError('ผลลัพธ์เกิน 100 ไฟล์ กรุณาลด batch ใน workflow')
                            for index, item in enumerate(files):
                                name = str(item['filename'])
                                folder = str(item.get('subfolder', ''))
                                suffix = Path(name).suffix.lower()
                                if ('\\' in name or '/' in name or ':' in name or name in {'.', '..'}
                                        or suffix not in ASSET_EXTENSIONS
                                        or '\\' in folder or ':' in folder or PurePosixPath(folder).is_absolute()
                                        or '..' in PurePosixPath(folder).parts
                                        or item.get('type', 'output') not in {'output', 'temp'}):
                                    raise ValueError('ชื่อหรือชนิดไฟล์ผลลัพธ์ไม่รองรับ')
                                destination = self.root / 'assets' / ident / f'{index}{suffix}'
                                if not destination.exists():
                                    # Never leave a partial file at the final asset path.
                                    partial = destination.with_suffix(suffix + '.part')
                                    try:
                                        self.client.download_output_file(item, partial)
                                        if not partial.exists() or not partial.stat().st_size:
                                            raise ValueError('ไฟล์ผลลัพธ์ว่างเปล่า')
                                        os.replace(partial, destination)
                                    finally:
                                        partial.unlink(missing_ok=True)
                                assets.append(dict(index=index, filename=name, path=destination.relative_to(self.outputs_root).as_posix()))
                            job.update(status='completed', assets=assets)
            except Exception as exc:
                job['error'] = str(exc)[:4000]
            job['updated_at'] = self._now()
            self._write(self._path('jobs', ident), job)
            return job

    def asset(self, ident, index):
        job = self.get_job(ident)
        if index < 0 or index >= len(job['assets']):
            raise ValueError('ไม่พบไฟล์ผลลัพธ์')
        path = (self.outputs_root / job['assets'][index]['path']).resolve()
        allowed = (self.root / 'assets' / ident).resolve()
        if not path.is_relative_to(allowed) or not path.is_file():
            raise ValueError('ไม่พบไฟล์ผลลัพธ์')
        return path

    def create_pair(self, video_path):
        source = (self.outputs_root / video_path).resolve()
        allowed = ((self.outputs_root / 'videos').resolve(), (self.root / 'assets').resolve())
        if not any(source.is_relative_to(base) for base in allowed) or not source.is_file() or source.suffix.lower() not in {'.mp4', '.webm', '.mov', '.mkv'}:
            raise ValueError('เลือกวิดีโอในคลัง H3 หรือผลลัพธ์ Production เท่านั้น')
        ident = uuid.uuid4().hex
        directory = self.root / 'pairs' / ident
        directory.mkdir(parents=True)
        record = dict(id=ident, created_at=self._now(), source=source.relative_to(self.outputs_root).as_posix(),
                      frames=['first.jpg', 'last.jpg'],
                      instruction='อ่านภาพ first.jpg และ last.jpg เป็นคู่เฟรมต้น–ท้ายของช็อตเดียวกัน '
                      'อธิบายตัวละคร เสื้อผ้า ฉาก แสง กล้อง และสิ่งที่เปลี่ยนไป '
                      'แยกสิ่งที่เห็นจริงออกจากสิ่งที่คาดเดาระหว่างเฟรม '
                      'เสนอ prompt สำหรับช็อตถัดไปและข้อควรแก้เพื่อรักษาความต่อเนื่อง '
                      'ห้ามสรุปการเคลื่อนไหวตลอดคลิปจากสองภาพนี้เพียงอย่างเดียว')
        try:
            for position in ('first', 'last'):
                destination = directory / f'{position}.jpg'
                result = media_processor.extract_frame(video_path=source, destination=destination, position=position)
                if not result.get('created') or not destination.is_file():
                    raise ValueError(result.get('error') or 'ดึงเฟรมไม่สำเร็จ')
            (directory / 'review.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
            (directory / 'instructions.txt').write_text(record['instruction'], encoding='utf-8')
            with zipfile.ZipFile(directory / 'review.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
                for name in ('first.jpg', 'last.jpg', 'review.json', 'instructions.txt'):
                    archive.write(directory / name, name)
            self._write(self._path('pairs', ident), record)
            return record
        except Exception:
            for path in directory.iterdir():
                if path.is_file():
                    path.unlink()
            directory.rmdir()
            raise

    def pair_archive(self, ident):
        self._read('pairs', ident)
        path = self.root / 'pairs' / ident / 'review.zip'
        if not path.is_file():
            raise ValueError('ไม่พบชุดเฟรม')
        return path

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()
