"""Configurable local image/music/score/video workflows. One backend process."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core import config
from app.services.production_models import EditorTransfer, PairRequest, PreflightRequest, RunRequest, WorkflowProfile
from app.services.production_service import ProductionStore

router = APIRouter()
store = ProductionStore(config.OUTPUTS_DIR)


def call(fn, *args):
    try:
        return fn(*args)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(502, str(exc)) from exc


@router.get('/profiles')
def profiles():
    return call(store.list_profiles)


@router.get('/capabilities')
def capabilities():
    return call(store.capabilities)


@router.post('/profiles', status_code=201)
def save_profile(payload: WorkflowProfile):
    return call(store.save_profile, payload)


@router.post('/preflight')
def preflight(payload: PreflightRequest):
    return call(store.preflight, payload.workflow)


@router.get('/jobs')
def jobs():
    return call(store.list_jobs)


@router.post('/jobs', status_code=202)
def run(payload: RunRequest):
    return call(store.run, payload)


@router.get('/jobs/{ident}')
def job(ident: str):
    return call(store.get_job, ident)


@router.post('/jobs/{ident}/refresh')
def refresh(ident: str):
    return call(store.refresh, ident)


@router.get('/jobs/{ident}/assets/{index}')
def asset(ident: str, index: int):
    path = call(store.asset, ident, index)
    return FileResponse(path, filename=store.get_job(ident)['assets'][index]['filename'])


@router.post('/jobs/{ident}/editor', status_code=201)
def send_to_editor(ident: str, payload: EditorTransfer):
    from app.routers.editor import media_service
    path = call(store.asset, ident, payload.asset_index)
    with path.open('rb') as stream:
        return call(media_service.import_file, path.name, stream, payload.image_seconds)


@router.post('/pairs', status_code=201)
def pair(payload: PairRequest):
    return call(store.create_pair, payload.video_path)


@router.get('/pairs/{ident}/download')
def pair_download(ident: str):
    return FileResponse(call(store.pair_archive, ident), filename=f'frame-review-{ident[:8]}.zip')
