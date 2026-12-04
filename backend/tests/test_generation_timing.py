import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from app.services.queue_service import QueueService


class GenerationTimingTests(unittest.TestCase):
    def setUp(self):
        self.service=QueueService()
        self.origin=datetime(2026,11,29,0,0,tzinfo=timezone.utc)
        self.clock=self.origin
        self.patcher=patch('app.services.queue_service.utc_now',side_effect=lambda:self.clock)
        self.patcher.start();self.addCleanup(self.patcher.stop)
        result=self.service.create_job(prompt='test',type_='T2V',resolution='0.1 MP',steps=6,seed=1)
        self.id=result['id'];self.job=self.service._jobs[self.id]
        self.job.created_at=self.origin;self.job.updated_at=self.origin

    def tick(self,seconds):self.clock=self.origin+timedelta(seconds=seconds)

    def test_pending_and_running_then_done_freeze_without_counting_queue_twice(self):
        self.tick(10)
        pending=self.service.get_job(self.id)
        self.assertEqual(pending['queue_seconds'],10)
        self.assertIsNone(pending['processing_seconds'])
        def engine(job):
            self.assertEqual(job.started_at,self.clock)
            self.tick(40)
            running=self.service.get_job(job.id)
            self.assertEqual(running['queue_seconds'],10)
            self.assertEqual(running['processing_seconds'],30)
            job.status='DONE';job.duration=5
            self.service._stop_event.set()
        with patch('app.services.queue_service.process_job',side_effect=engine):self.service._worker_loop()
        self.assertEqual(self.job.finished_at,self.clock)
        done=self.service.get_job(self.id)
        self.assertEqual(done['total_seconds'],40)
        self.assertEqual(done['duration'],5)
        self.assertEqual(done['finished_at'],self.clock)
        self.tick(100)
        self.assertEqual(self.service.get_job(self.id)['total_seconds'],40)

    def test_cancel_before_start_is_all_wait_and_is_idempotent(self):
        self.tick(12);cancelled=self.service.cancel_job(self.id)
        self.assertEqual(cancelled['queue_seconds'],12)
        self.assertEqual(cancelled['processing_seconds'],0)
        self.assertIsNone(cancelled['started_at'])
        self.tick(80)
        self.assertEqual(self.service.cancel_job(self.id)['total_seconds'],12)

    def test_failed_and_cancelled_worker_paths_freeze(self):
        for cancel in (False,True):
            self.service._stop_event.clear();self.job.status='PENDING'
            self.job.started_at=None;self.job.finished_at=None;self.tick(3)
            def engine(job):
                self.tick(20)
                if cancel:self.service.cancel_job(job.id)
                self.service._stop_event.set()
                raise RuntimeError('fixture failure')
            with patch('app.services.queue_service.process_job',side_effect=engine),patch('traceback.print_exc'):
                self.service._worker_loop()
            result=self.service.get_job(self.id)
            self.assertEqual(result['status'],'CANCELLED' if cancel else 'FAILED')
            self.assertEqual(result['queue_seconds'],3)
            self.assertEqual(result['processing_seconds'],17)
            self.tick(90)
            self.assertEqual(self.service.get_job(self.id)['total_seconds'],20)

    def test_shutdown_and_engine_without_final_status_are_timed(self):
        self.job.status='RUNNING';self.job.started_at=self.origin+timedelta(seconds=2)
        self.tick(8);self.service.stop_worker()
        self.assertEqual(self.job.finished_at,self.clock)
        self.tick(50)
        self.assertEqual(self.service.get_job(self.id)['processing_seconds'],6)
        self.service._stop_event.clear();self.job.status='PENDING';self.job.started_at=None;self.job.finished_at=None
        def engine(job):self.tick(60);self.service._stop_event.set()
        with patch('app.services.queue_service.process_job',side_effect=engine):self.service._worker_loop()
        self.assertEqual(self.job.finished_at,self.clock)

    def test_api_serializes_fixed_timestamps(self):
        from fastapi.encoders import jsonable_encoder
        self.tick(4);snapshot=jsonable_encoder(self.service.cancel_job(self.id))
        self.assertEqual(snapshot['timing_version'],1)
        self.assertTrue(snapshot['finished_at'].endswith('+00:00'))
        self.assertEqual(snapshot['total_seconds'],4)
