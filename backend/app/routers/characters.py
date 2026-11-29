"""Project-scoped character profiles and durable reference images."""
import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.services.character_service import CharacterError, MAX_IMAGE_BYTES, character_store

router = APIRouter()


@router.get('/{project_id}')
def list_characters(project_id: str):
    try:
        return character_store.list_characters(project_id)
    except CharacterError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


async def save_character(project_id, character_id, name, appearance, outfits, voice_id, files):
    images = []
    try:
        if len(files) > 3:
            raise CharacterError('แนบรูปตัวละครได้สูงสุด 3 รูป')
        try:
            parsed = json.loads(outfits)
        except ValueError as exc:
            raise CharacterError('ข้อมูลชุดไม่ถูกต้อง') from exc
        for file in files:
            content = bytearray()
            while chunk := await file.read(1024 * 1024):
                if len(content) + len(chunk) > MAX_IMAGE_BYTES:
                    raise HTTPException(413, detail='รูปแต่ละไฟล์ต้องไม่เกิน 10 MB')
                content.extend(chunk)
            images.append((file.filename or '', bytes(content)))
        return await run_in_threadpool(character_store.save, project_id, name, appearance,
                                      parsed, voice_id or None, images, character_id)
    except CharacterError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    finally:
        for file in files:
            await file.close()


@router.post('/{project_id}', status_code=201)
async def create_character(project_id: str, name: str = Form(..., max_length=80),
                           appearance: str = Form(..., max_length=4000), outfits: str = Form('[]', max_length=15000),
                           voice_id: str = Form(''), files: list[UploadFile] = File(default=[])):
    return await save_character(project_id, None, name, appearance, outfits, voice_id, files)


@router.put('/{project_id}/{character_id}')
async def update_character(project_id: str, character_id: str, name: str = Form(..., max_length=80),
                           appearance: str = Form(..., max_length=4000), outfits: str = Form('[]', max_length=15000),
                           voice_id: str = Form(''), files: list[UploadFile] = File(default=[])):
    return await save_character(project_id, character_id, name, appearance, outfits, voice_id, files)


@router.get('/{project_id}/{character_id}/images/{index}')
def preview_image(project_id: str, character_id: str, index: int):
    try:
        return FileResponse(character_store.get_image(project_id, character_id, index), media_type='image/png')
    except CharacterError as exc:
        raise HTTPException(404, detail=str(exc)) from exc


@router.delete('/{project_id}/{character_id}', status_code=204)
def delete_character(project_id: str, character_id: str):
    try:
        character_store.delete(project_id, character_id)
    except CharacterError as exc:
        raise HTTPException(404, detail=str(exc)) from exc
