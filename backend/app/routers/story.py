"""Durable writing jobs and explicitly requested individual video shots."""
from fastapi import APIRouter, HTTPException
from app.core import config
from app.services.story_models import StoryPlan, WriteRequest, ProduceRequest, TakeSelection, TakeReview
from app.services.story_service import StoryService, StoryError
from app.services.story_text import generate_json
from app.services.story_import import StoryImportRequest, parse_story_import, import_template
from app.services.character_service import character_store
from app.services.queue_service import queue_service
from app.routers.generations import CreateGenerationRequest, create_generation

router=APIRouter()
story_service=StoryService(config.OUTPUTS_DIR,generator=generate_json,
    producer=lambda payload:create_generation(CreateGenerationRequest(**payload)),
    job_lookup=queue_service.get_job,cast_lookup=character_store.list_characters)
queue_service.result_listeners.append(story_service.capture_result)

def call(fn,*args):
    try: return fn(*args)
    except StoryError as exc: raise HTTPException(exc.status,str(exc)) from exc
    except ValueError as exc: raise HTTPException(400,str(exc)[:1200]) from exc

@router.get('/')
def plans(): return story_service.list_plans()

@router.post('/',status_code=201)
def create_plan(payload:StoryPlan): return call(story_service.save_plan,payload)

@router.get('/import/template')
def story_import_template(): return import_template()

@router.post('/import/preview')
def preview_import(payload:StoryImportRequest):
    return call(parse_story_import,payload.content,payload.project_id,story_service.cast_lookup)

@router.post('/import',status_code=201)
def import_story(payload:StoryImportRequest):
    preview=call(parse_story_import,payload.content,payload.project_id,story_service.cast_lookup)
    return call(story_service.save_plan,preview['plan'])

@router.get('/{id}')
def get_plan(id:str): return call(story_service.get_plan,id)

@router.put('/{id}')
def save_plan(id:str,payload:StoryPlan): return call(story_service.save_plan,payload,id)

@router.post('/{id}/write',status_code=202)
def write_plan(id:str,payload:WriteRequest): return call(story_service.enqueue,id,payload)

@router.get('/{id}/jobs')
def jobs(id:str):
    call(story_service.get_plan,id)
    return story_service.list_jobs(id)

@router.post('/jobs/{id}/cancel')
def cancel_job(id:str): return call(story_service.cancel,id)

@router.post('/{id}/shots/{shot_id}/produce',status_code=202)
def produce(id:str,shot_id:str,payload:ProduceRequest): return call(story_service.produce,id,shot_id,payload.revision,payload.seed_mode)

@router.post('/{id}/shots/{shot_id}/select-take')
def select_take(id:str,shot_id:str,payload:TakeSelection):
    return call(story_service.select_take,id,shot_id,payload.revision,payload.job_id)

@router.post('/{id}/shots/{shot_id}/review-take')
def review_take(id:str,shot_id:str,payload:TakeReview):
    return call(story_service.review_take,id,shot_id,payload.revision,payload.job_id,payload.status,payload.note)

@router.post('/{id}/editor-input')
def editor_input(id:str,payload:ProduceRequest):
    return call(story_service.editor_input,id,payload.revision)
