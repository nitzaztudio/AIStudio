"""Durable writing jobs and explicitly requested individual video shots."""
from fastapi import APIRouter, HTTPException
from app.core import config
from app.services.story_models import StoryPlan, WriteRequest, ProduceRequest
from app.services.story_service import StoryService, StoryError
from app.services.story_text import generate_json
from app.services.character_service import character_store
from app.services.queue_service import queue_service
from app.routers.generations import CreateGenerationRequest, create_generation

router=APIRouter()
story_service=StoryService(config.OUTPUTS_DIR,generator=generate_json,
    producer=lambda payload:create_generation(CreateGenerationRequest(**payload)),
    job_lookup=queue_service.get_job,cast_lookup=character_store.list_characters)

def call(fn,*args):
    try: return fn(*args)
    except StoryError as exc: raise HTTPException(exc.status,str(exc)) from exc
    except ValueError as exc: raise HTTPException(400,str(exc)[:1200]) from exc

@router.get('/')
def plans(): return story_service.list_plans()

@router.post('/',status_code=201)
def create_plan(payload:StoryPlan): return call(story_service.save_plan,payload)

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
def produce(id:str,shot_id:str,payload:ProduceRequest): return call(story_service.produce,id,shot_id,payload.revision)
