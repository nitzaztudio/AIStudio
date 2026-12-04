"""Public review and handoff contract, without GPU work."""
import tempfile
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import story
from app.services.story_service import StoryService


class StoryTakeApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.jobs={}
        def producer(payload):
            job=dict(payload,id='test-job',status='PENDING')
            self.jobs[job['id']]=job
            return job
        self.service=StoryService(self.tmp.name,producer=producer,job_lookup=self.jobs.get)
        patcher=patch.object(story,'story_service',self.service)
        patcher.start(); self.addCleanup(patcher.stop)
        app=FastAPI(); app.include_router(story.router,prefix='/api/story')
        self.client=TestClient(app)
        self.plan=self.client.post('/api/story/',json={'title':'Demo','chapters':[{'scenes':[{'shots':[
            {'prompt':'A garden','approved':True,'review_token':'a'*32}]}]}]}).json()
        self.sid=self.plan['chapters'][0]['scenes'][0]['shots'][0]['id']
        self.base=f"/api/story/{self.plan['id']}"

    def test_produce_review_conflicts_and_editor_handoff(self):
        value=self.client.post(f'{self.base}/shots/{self.sid}/produce',json={'revision':self.plan['revision'],'seed_mode':'new'})
        self.assertEqual(value.status_code,202)
        self.plan=value.json()['plan']
        self.jobs['test-job'].update(status='DONE',video_path='videos/demo.mp4')
        path=f'{self.base}/shots/{self.sid}/review-take'
        payload=dict(revision=self.plan['revision'],job_id='test-job',status='passed',note='Good')
        self.assertEqual(self.client.post(path,json={**payload,'status':'invented'}).status_code,422)
        response=self.client.post(path,json=payload)
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.post(path,json=payload).status_code,409)
        revision=response.json()['revision']
        value=self.client.post(f'{self.base}/editor-input',json={'revision':revision})
        self.assertEqual(value.status_code,200)
        self.assertEqual(value.json()['shots'][0]['path'],'videos/demo.mp4')
        self.assertEqual(self.client.post(f'{self.base}/shots/{self.sid}/select-take',json={
            'revision':revision,'job_id':'foreign'}).status_code,404)

    def test_generation_result_listener_runs_without_polling(self):
        from app.services.queue_service import QueueService
        queue=QueueService()
        results=[]
        queue.result_listeners.append(results.append)
        queue.create_job(prompt='visual',type_='T2V_LOW',resolution='0.5 MP',steps=6,seed=123)
        def complete(job):
            job.status='DONE'; job.video_path='videos/test.mp4'
            queue._stop_event.set()
        with patch('app.services.queue_service.process_job',side_effect=complete):
            queue._worker_loop()
        self.assertEqual(results[0]['video_path'],'videos/test.mp4')
