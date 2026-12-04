"""Shared, non-generative import format for external AI scripts."""
import json
import math
import re
from copy import deepcopy

from pydantic import BaseModel, Field, ValidationError
from app.services.story_models import StoryPlan, Chapter, Scene, Shot

MAX_IMPORT_BYTES = 2_000_000


class StoryImportRequest(BaseModel):
    content: str = Field(min_length=1, max_length=MAX_IMPORT_BYTES)
    project_id: str | None = Field(default=None, pattern=r'^[A-Za-z0-9_-]{1,100}$')


EXAMPLE = {
    'title': 'ชื่อเรื่อง', 'premise': 'ตัวเอก เป้าหมาย และความขัดแย้ง',
    'genre': 'Drama', 'style': 'Cinematic, natural light', 'target_minutes': 1,
    'shot_seconds': 8, 'aspect_ratio': '16:9 (Widescreen)',
    'synopsis': 'เรื่องย่อ', 'bible': 'กฎความต่อเนื่องและบุคลิกตัวละคร',
    'chapters': [{'title': 'ตอนที่ 1', 'summary': 'เนื้อหาตอน', 'scenes': [
        {'title': 'ฉากที่ 1', 'location': 'บ้าน', 'time_of_day': 'เช้า',
         'shots': [{'title': 'ช็อตที่ 1', 'action': 'เปิดประตู', 'camera': 'Medium shot',
                    'prompt': 'A person opens a wooden door, soft morning light.',
                    'negative_prompt': 'blurry, text, watermark', 'duration_seconds': 8,
                    'dialogue': [{'speaker': 'ตัวเอก', 'text': 'กลับมาแล้ว'}],
                    'characters': [], 'continuity_in': '', 'continuity_out': 'ประตูเปิด'}]}]}],
}


def import_template():
    instruction = (
        'เขียนบทสำหรับ H3 Story ตามโจทย์ของฉัน ส่ง JSON object เดียวตามตัวอย่างด้านล่าง '
        'ใช้ chapters > scenes > shots แต่ละช็อตมีการกระทำที่ถ่ายทำได้หนึ่งเหตุการณ์ '
        'เขียนบทและบทสนทนาเป็นภาษาไทย prompt ภาพเป็นภาษาอังกฤษ '
        'บทสนทนาอยู่ใน dialogue เท่านั้น ช็อตยาว 1–30 วินาที '
        'shot_seconds เริ่มต้น 3–15 วินาที target_minutes มากกว่า 0 ถึง 720 นาที (เช่น 0.5 = 30 วินาที) '
        'characters แต่ละรายการใช้ id ของตัวละครจริงจาก H3 และ outfit เป็นชื่อชุด ไม่ใช้ name หรือ appearance แทน id '
        'ใช้ characters: [] ถ้าไม่มีรหัสจริง และเก็บคำอธิบายตัวละครใน bible '
        'ไม่ใส่ id ของเรื่อง/ตอน/ฉาก/ช็อต, project_id, approved, review_token หรือข้อมูลการผลิต '
        'ปรับจำนวนตอน ฉาก ช็อตตามเรื่องจริง หากระบุ duration_seconds ของตอน/ฉากให้รวมเวลาช็อตถูกต้อง\n\n'
    )
    return {'instructions': instruction + json.dumps(EXAMPLE, ensure_ascii=False, indent=2),
            'example': deepcopy(EXAMPLE), 'max_bytes': MAX_IMPORT_BYTES}


def _object(value, label):
    if not isinstance(value, dict):
        raise ValueError(f'{label}: ต้องเป็น JSON object')
    return value


def _items(record, key, limit):
    values = record.get(key, [])
    if not isinstance(values, list) or len(values) > limit:
        raise ValueError(f'{key}: ต้องเป็นรายการและมีไม่เกิน {limit} รายการ')
    return values


def _fields(record, model, extra=()):
    # Ignore saved internal metadata, but catch misspelled content keys.
    internal = {'id', 'revision', 'created_at', 'updated_at', 'approved',
                'review_token', 'job_id', 'produced_fingerprint', 'project_id', 'takes', 'selected_take_id'}
    unknown = set(record) - set(model.model_fields) - internal - set(extra)
    if unknown:
        raise ValueError('ไม่รู้จักฟิลด์: ' + ', '.join(sorted(unknown)))
    # Parsed JSON is owned by this import; Pydantic validates/copies nested fields.
    return {key: value for key, value in record.items()
            if key in model.model_fields and key not in internal and key not in extra}


def parse_story_import(content: str, project_id=None, cast_lookup=None):
    if len(content.encode('utf-8')) > MAX_IMPORT_BYTES:
        raise ValueError('ข้อมูลนำเข้าใหญ่เกิน 2 MB')
    text = content.lstrip('\ufeff').strip()
    if not text:
        raise ValueError('กรุณาวางข้อความหรือ JSON')
    fenced = text.startswith('```')
    if fenced:
        match = re.fullmatch(r'```(?:json)?\s*\n?([\s\S]*?)\s*```', text, re.IGNORECASE)
        if not match:
            raise ValueError('กรุณาวาง JSON code block ให้ครบ')
        text = match[1].strip()
    if fenced or text.startswith(('{', '[')):
        try:
            data = _object(json.loads(text), 'เรื่อง')
        except (json.JSONDecodeError, RecursionError) as exc:
            raise ValueError('JSON ไม่ถูกต้อง กรุณาคัดลอก JSON ให้ครบทั้งก้อน') from exc
    else:
        data = {'title': text.splitlines()[0][:200], 'premise': text}
    if not data:
        raise ValueError('JSON ไม่มีเนื้อหาเรื่อง')
    try:
        clean = _fields(data, StoryPlan, ('chapters',))
        chapters = []
        total_shots = 0
        for chapter in _items(data, 'chapters', 72):
            chapter = _object(chapter, 'ตอน')
            c = _fields(chapter, Chapter, ('scenes',))
            scenes = []
            for scene in _items(chapter, 'scenes', 120):
                scene = _object(scene, 'ฉาก')
                sc = _fields(scene, Scene, ('shots',))
                imported_shots = []
                for shot in _items(scene, 'shots', 600):
                    shot = _object(shot, 'ช็อต')
                    imported_shots.append(Shot(**_fields(shot, Shot)).model_dump())
                    total_shots += 1
                    if total_shots > 20000:
                        raise ValueError('เรื่องหนึ่งมีช็อตได้ไม่เกิน 20,000 ช็อต')
                sc['shots'] = imported_shots
                if imported_shots and 'duration_seconds' not in sc:
                    sc['duration_seconds'] = math.ceil(sum(s['duration_seconds'] for s in imported_shots))
                scenes.append(Scene(**sc).model_dump())
            c['scenes'] = scenes
            if scenes and 'duration_seconds' not in c:
                c['duration_seconds'] = sum(sc['duration_seconds'] for sc in scenes)
            chapters.append(Chapter(**c).model_dump())
        clean.update(chapters=chapters, project_id=project_id, revision=0)
        plan = StoryPlan(**clean).model_dump()
    except ValidationError as exc:
        details = '; '.join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors(include_input=False)[:8])
        raise ValueError('ข้อมูลเรื่องไม่ถูกต้อง: ' + details) from exc
    all_shots = [s for c in plan['chapters'] for sc in c['scenes'] for s in sc['shots']]
    if not any((plan['premise'].strip(), plan['synopsis'].strip(), all_shots,
                any(c['summary'].strip() or c['scenes'] for c in plan['chapters']))):
        raise ValueError('กรุณาระบุโจทย์ เรื่องย่อ หรือเนื้อหาตอน/ฉาก/ช็อต')
    selected = {c['id'] for c in plan['characters']}
    if len(selected) != len(plan['characters']):
        raise ValueError('มีตัวละครซ้ำในเรื่อง')
    if selected:
        if not project_id or cast_lookup is None:
            raise ValueError('กรุณาเลือกโปรเจกต์เพื่อยืนยันรหัสตัวละคร หรือใช้ characters: []')
        if not selected <= {c['id'] for c in cast_lookup(project_id)}:
            raise ValueError('รหัสตัวละครไม่อยู่ในโปรเจกต์ที่เลือก')
    for shot in all_shots:
        ids = [c['id'] for c in shot['characters']]
        if len(ids) != len(set(ids)) or not set(ids) <= selected:
            raise ValueError('ตัวละครในช็อตต้องอยู่ใน characters ของเรื่องและไม่ซ้ำกัน')
    if plan['resolution'] not in ('0.5 MP', '1 MP', '2 MP') or plan['aspect_ratio'] not in (
            '16:9 (Widescreen)', '9:16 (Portrait)', '1:1 (Square)'):
        raise ValueError('ขนาดผลิตหรืออัตราส่วนภาพไม่รองรับ')
    warnings = []
    if not plan['premise'].strip():
        warnings.append('ยังไม่มีโจทย์เรื่อง เติมก่อนให้ AI เขียนต่อ')
    if any(not s['prompt'].strip() for s in all_shots):
        warnings.append('บางช็อตยังไม่มี prompt ภาพ กรุณาเติมก่อนผลิต')
    return {'plan': plan, 'counts': {'chapters': len(plan['chapters']),
            'scenes': sum(len(c['scenes']) for c in plan['chapters']), 'shots': len(all_shots)},
            'warnings': warnings}
