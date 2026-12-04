"""Auto Video Editor endpoints. Run one Uvicorn process for the durable queue."""
from fastapi import APIRouter, File, HTTPException, UploadFile, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from typing import Literal

from app.core import config
from app.services.editor_models import EditorDraft, Shot, srt_text, timeline_key
from app.services.editor_pipeline import EditorPipeline
from app.services.editor_service import EditorError, EditorService
from app.services.editor_media import EditorMedia
from app.services.editor_upload import BoundedMediaParser, UploadTooLarge

router = APIRouter()
pipeline = EditorPipeline(config.OUTPUTS_DIR)
editor_service = EditorService(config.OUTPUTS_DIR, pipeline)
media_service = EditorMedia(pipeline)


def call(fn, *args):
    try:
        return fn(*args)
    except EditorError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get('/status')
def status():
    return pipeline.capabilities()


@router.get('/media')
def imported_media():
    return call(media_service.list_media)


@router.post('/media', status_code=201)
async def import_media(request: Request):
    from starlette.concurrency import run_in_threadpool
    from starlette.datastructures import UploadFile as StarletteUploadFile
    from starlette.formparsers import MultiPartException
    from python_multipart.exceptions import MultipartParseError
    try:
        if not request.headers.get('content-type', '').lower().startswith('multipart/form-data;'):
            raise HTTPException(400, 'ต้องส่งไฟล์แบบ multipart/form-data')
        form = await BoundedMediaParser(request.headers, request.stream()).parse()
    except UploadTooLarge as exc:
        raise HTTPException(413, exc.message) from exc
    except (MultiPartException, MultipartParseError) as exc:
        raise HTTPException(400, getattr(exc, 'message', str(exc))) from exc
    try:
        file = form.get('file')
        if not isinstance(file, StarletteUploadFile):
            raise HTTPException(422, 'ต้องระบุ file')
        try:
            image_seconds = float(form.get('image_seconds', 5))
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, 'image_seconds ต้องเป็นตัวเลข 1–30') from exc
        if not 1 <= image_seconds <= 30:
            raise HTTPException(422, 'image_seconds ต้องเป็นตัวเลข 1–30')
        return await run_in_threadpool(call, media_service.import_file, file.filename or '', file.file, image_seconds)
    finally:
        await form.close()


@router.get('/waveform')
def waveform(path: str = Query(..., max_length=500)):
    return call(media_service.waveform, path)


@router.post('/preflight')
def preflight(payload: EditorDraft):
    return call(media_service.preflight, payload)


@router.get('/fonts/{key}')
def layer_font(key: Literal['thai', 'sans']):
    path, _ = pipeline.layer_font(key)
    if not path or not path.is_file():
        raise HTTPException(404, 'ไม่พบฟอนต์สำหรับข้อความ')
    return FileResponse(path, media_type='font/ttf')


@router.get('/drafts')
def drafts():
    return editor_service.list_drafts()


@router.post('/drafts', status_code=201)
def create_draft(payload: EditorDraft):
    return call(editor_service.save_draft, payload)


@router.get('/drafts/{id}')
def get_draft(id: str):
    return call(editor_service.get_draft, id)


@router.delete('/drafts/{id}')
def delete_draft(id: str, revision: int = Query(..., ge=1)):
    return call(editor_service.delete_draft, id, revision)


@router.put('/drafts/{id}')
def update_draft(id: str, payload: EditorDraft):
    return call(editor_service.save_draft, payload, id)


@router.post('/drafts/{id}/duplicate', status_code=201)
def duplicate_draft(id: str):
    return call(editor_service.duplicate, id)


@router.get('/drafts/{id}/subtitles')
def draft_subtitles(id: str):
    draft = call(editor_service.get_draft, id)
    if draft['subtitle_key'] != timeline_key(draft):
        raise HTTPException(409, 'ยังไม่มีซับสำหรับ Shot ชุดนี้')
    return Response(srt_text(draft['subtitles']), media_type='application/x-subrip; charset=utf-8',
                    headers={'Content-Disposition': 'attachment; filename="subtitles.srt"'})


@router.post('/end-cards', status_code=201)
async def upload_end_card(file: UploadFile = File(...)):
    # Bound memory before dispatching validation/decoding off the event loop.
    from starlette.concurrency import run_in_threadpool
    data = await file.read(10 * 1024 * 1024 + 1)
    await file.close()
    return await run_in_threadpool(call, pipeline.save_end_card, file.filename or '', data)


@router.get('/end-cards/{name}')
def end_card(name: str):
    return FileResponse(call(editor_service.end_card_path, name), media_type='image/png')


@router.post('/audio', status_code=201)
async def upload_audio(file: UploadFile = File(...)):
    from starlette.concurrency import run_in_threadpool
    data = await file.read(100 * 1024 * 1024 + 1)
    await file.close()
    return await run_in_threadpool(call, pipeline.save_audio, file.filename or '', data)


@router.get('/audio/{name}')
def audio_file(name: str):
    return FileResponse(call(pipeline.audio_source, 'editor/audio/' + name), media_type='audio/mp4')


@router.post('/audio/extract', status_code=201)
def extract_audio(payload: Shot):
    return call(pipeline.extract_audio, payload.path)


class JobPayload(BaseModel):
    draft_id: str
    kind: Literal['transcribe', 'export']


@router.get('/jobs')
def jobs():
    return editor_service.list_jobs()


@router.post('/jobs', status_code=202)
def create_job(payload: JobPayload):
    if payload.kind == 'export':
        saved = call(editor_service.get_draft, payload.draft_id)
        result = call(media_service.preflight, EditorDraft.model_validate(saved))
        if not result['ok']:
            raise HTTPException(400, '\n'.join(result['errors']))
    return call(editor_service.submit, payload.draft_id, payload.kind)


@router.get('/jobs/{id}')
def job(id: str):
    return call(editor_service.get_job, id)


@router.post('/jobs/{id}/cancel')
def cancel_job(id: str):
    return call(editor_service.cancel, id)


@router.post('/jobs/{id}/retry', status_code=202)
def retry_job(id: str):
    return call(editor_service.retry, id)


@router.post('/jobs/{id}/history-synced')
def history_synced(id: str):
    return call(editor_service.mark_history_synced, id)


@router.get('/jobs/{id}/download/{kind}')
def download(id: str, kind: Literal['video', 'subtitles']):
    job = call(editor_service.get_job, id)
    if job['status'] != 'completed' or job['kind'] != 'export':
        raise HTTPException(409, 'ยังไม่มีไฟล์ส่งออก')
    relative = (job.get('result') or {}).get('video_path' if kind == 'video' else 'subtitle_path')
    if not relative:
        raise HTTPException(404, 'ไม่พบไฟล์')
    target = (editor_service.root / relative).resolve()
    if not target.is_relative_to(editor_service.root) or not target.is_file():
        raise HTTPException(404, 'ไม่พบไฟล์')
    return FileResponse(target, media_type='video/mp4' if kind == 'video' else 'application/x-subrip',
                        filename=f'episode-{id[:8]}.mp4' if kind == 'video' else f'episode-{id[:8]}.srt')
