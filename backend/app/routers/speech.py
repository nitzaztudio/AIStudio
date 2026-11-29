"""Speech generation endpoints; all GPU execution remains inside ComfyUI."""
from fastapi import APIRouter, HTTPException, Query, UploadFile, File, Form
from starlette.concurrency import run_in_threadpool
from app.services.speech_voice_service import MAX_VOICE_BYTES
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.services.speech_service import DEFAULT_MODEL, SpeechError, speech_service

router = APIRouter()


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    model: str = Field(default=DEFAULT_MODEL, max_length=200)
    seed: int = Field(default=-1, ge=-1, le=2147483647)
    format: str = Field(default='mp3', pattern='^(mp3|flac)$')
    voice_id: str | None = Field(default=None, pattern='^[a-f0-9]{32}$')


@router.get('/status')
def status():
    return speech_service.status()


@router.get('/jobs')
def list_jobs():
    return speech_service.list_jobs()


@router.post('/jobs', status_code=201)
def create_job(request: SpeechRequest):
    try:
        return speech_service.create(**request.model_dump())
    except SpeechError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get('/jobs/{job_id}/audio')
def get_audio(job_id: str, download: bool = Query(default=False)):
    try:
        target = speech_service.get_audio(job_id)
    except SpeechError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(target, media_type='audio/mpeg' if target.suffix == '.mp3' else 'audio/flac',
                        filename=target.name, content_disposition_type='attachment' if download else 'inline')


@router.get('/voices')
def list_voices():
    return speech_service.voices.list_voices()


@router.post('/voices', status_code=201)
async def create_voice(name: str = Form(..., min_length=1, max_length=80),
                       gender: str = Form(..., pattern='^(male|female|other)$'),
                       reference_text: str = Form(..., min_length=1, max_length=2000),
                       file: UploadFile = File(...)):
    data = bytearray()
    try:
        while chunk := await file.read(1024 * 1024):
            if len(data) + len(chunk) > MAX_VOICE_BYTES:
                raise HTTPException(status_code=413, detail='ไฟล์เสียงต้องมีขนาดไม่เกิน 20 MB')
            data.extend(chunk)
        return await run_in_threadpool(speech_service.voices.create, name, gender,
                                      reference_text, file.filename or '', bytes(data))
    except SpeechError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        await file.close()


@router.get('/voices/{voice_id}/audio')
def preview_voice(voice_id: str):
    try:
        target = speech_service.voices.get_audio(voice_id)
    except SpeechError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(target, media_type='audio/wav')


@router.delete('/voices/{voice_id}', status_code=204)
def delete_voice(voice_id: str):
    try:
        speech_service.voices.delete(voice_id)
    except SpeechError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
