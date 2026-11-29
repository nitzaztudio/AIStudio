import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import story
from app.services.story_service import StoryService, shots
from test_story_workflow import generate


class StoryApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.calls=[]
        def produce(payload):self.calls.append(payload);return {'id':'video-job','status':'PENDING','progress':0}
        self.service=StoryService(Path(self.temp.name),generator=generate,producer=produce)
        patcher=patch.object(story,'story_service',self.service);patcher.start();self.addCleanup(patcher.stop)
        app=FastAPI();app.include_router(story.router,prefix='/api/story');self.client=TestClient(app)
    def test_edit_plan_review_and_only_explicit_individual_production(self):
        response=self.client.post('/api/story/',json={'premise':'A film','target_minutes':1,'shot_seconds':8})
        self.assertEqual(response.status_code,201);p=response.json()
        job=self.client.post(f'/api/story/{p["id"]}/write',json={'kind':'all','revision':p['revision']})
        self.assertEqual(job.status_code,202);self.service.run_job(job.json()['id'])
        p=self.client.get(f'/api/story/{p["id"]}').json();shot=shots(p)[0]
        self.assertFalse(self.calls)
        endpoint=f'/api/story/{p["id"]}/shots/{shot["id"]}/produce'
        self.assertEqual(self.client.post(endpoint,json={'revision':p['revision']}).status_code,409)
        shot.update(prompt='A revised visual.',approved=True,review_token=uuid.uuid4().hex)
        p=self.client.put(f'/api/story/{p["id"]}',json=p).json()
        result=self.client.post(endpoint,json={'revision':p['revision']})
        self.assertEqual(result.status_code,202);self.assertEqual(len(self.calls),1)
        self.assertIn('A revised visual.',self.calls[0]['prompt']);self.assertEqual(self.calls[0]['type'],'T2V_LOW')
        self.assertEqual(shots(result.json()['plan'])[0]['job_id'],'video-job')
        self.assertEqual(self.client.get(f'/api/story/{p["id"]}/jobs').json()[0]['status'],'completed')
    def test_invalid_requests_and_cancelled_queue(self):
        self.assertEqual(self.client.post('/api/story/',json={'target_minutes':721}).status_code,422)
        self.assertEqual(self.client.get('/api/story/../../secret').status_code,404)
        p=self.client.post('/api/story/',json={'premise':'Story'}).json()
        job=self.client.post(f'/api/story/{p["id"]}/write',json={'kind':'outline','revision':p['revision']}).json()
        self.assertEqual(self.client.put(f'/api/story/{p["id"]}',json=p).status_code,409)
        self.assertEqual(self.client.post(f'/api/story/jobs/{job["id"]}/cancel').json()['status'],'cancelled')
        self.assertEqual(self.client.put(f'/api/story/{p["id"]}',json=p).status_code,200)
