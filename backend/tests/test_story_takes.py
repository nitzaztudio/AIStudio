import copy
import tempfile
import unittest
from pathlib import Path

from app.services.story_service import StoryService, StoryError, fingerprint


class StoryTakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.jobs = {}
        self.payloads = []

        def producer(payload):
            self.payloads.append(copy.deepcopy(payload))
            job = dict(payload, id=f'job-{len(self.payloads)}', status='PENDING')
            self.jobs[job['id']] = job
            return job

        self.service = StoryService(Path(self.tmp.name), producer=producer, job_lookup=self.jobs.get)
        self.plan = self.service.save_plan({'title': 'Film', 'chapters': [{'scenes': [{'shots': [
            {'title': 'One', 'prompt': 'A garden', 'approved': True, 'review_token': 'a'*32}
        ]}]}]})
        self.sid = self.shot(self.plan)['id']

    def shot(self, plan):
        return plan['chapters'][0]['scenes'][0]['shots'][0]

    def produce(self, mode='new'):
        result = self.service.produce(self.plan['id'], self.sid, self.plan['revision'], mode)
        self.plan = result['plan']
        return result['job']

    def done(self, job):
        self.jobs[job['id']].update(status='DONE', video_path=f"videos/{job['id']}.mp4", seed=1234)
        self.plan = self.service.get_plan(self.plan['id'])

    def review(self, job_id, status='passed', note='Good'):
        self.plan = self.service.review_take(self.plan['id'], self.sid, self.plan['revision'], job_id, status, note)

    def test_multiple_takes_seed_reuse_and_persistence(self):
        first = self.produce()
        self.assertLessEqual(self.payloads[0]['seed'],2**31-1)
        self.done(first)
        self.review(first['id'])
        second = self.produce('same')
        self.assertEqual(self.payloads[1]['seed'], 1234)
        self.assertEqual(self.shot(self.plan)['selected_take_id'], first['id'])
        self.assertEqual(len(self.shot(self.plan)['takes']), 2)
        self.done(second)
        self.plan = self.service.select_take(self.plan['id'], self.sid, self.plan['revision'], second['id'])
        self.assertEqual(self.shot(self.plan)['takes'][1]['review_status'], 'pending')
        restored = StoryService(Path(self.tmp.name)).get_plan(self.plan['id'])
        self.assertEqual(self.shot(restored)['takes'][0]['video_path'], 'videos/job-1.mp4')
        self.assertEqual(self.shot(restored)['takes'][0]['review_note'], 'Good')

    def test_no_duplicate_active_take_and_cannot_select_pending(self):
        job = self.produce()
        self.produce()
        self.assertEqual(len(self.payloads), 1)
        with self.assertRaises(StoryError):
            self.service.select_take(self.plan['id'], self.sid, self.plan['revision'], job['id'])
        with self.assertRaises(StoryError):
            self.review(job['id'])

    def test_editor_only_passed_selected_current_takes(self):
        job = self.produce()
        self.done(job)
        with self.assertRaises(StoryError):
            self.service.editor_input(self.plan['id'], self.plan['revision'])
        self.review(job['id'])
        value = self.service.editor_input(self.plan['id'], self.plan['revision'])
        self.assertEqual(value['shots'][0]['path'], 'videos/job-1.mp4')
        self.shot(self.plan)['prompt'] = 'A different garden'
        self.plan = self.service.save_plan(self.plan, self.plan['id'])
        with self.assertRaises(StoryError):
            self.service.editor_input(self.plan['id'], self.plan['revision'])

    def test_metadata_server_owned_and_notes_do_not_invalidate_script(self):
        job = self.produce()
        self.done(job)
        self.review(job['id'], 'changes_requested', 'Change the camera')
        self.assertTrue(self.shot(self.plan)['approved'])
        self.shot(self.plan)['takes'] = []
        self.shot(self.plan)['selected_take_id'] = 'forged'
        self.plan = self.service.save_plan(self.plan, self.plan['id'])
        self.assertEqual(len(self.shot(self.plan)['takes']), 1)
        self.assertEqual(self.shot(self.plan)['selected_take_id'], job['id'])
        self.assertEqual(self.shot(self.plan)['takes'][0]['review_status'], 'changes_requested')
        with self.assertRaises(StoryError):
            self.service.review_take(self.plan['id'], self.sid, self.plan['revision']-1, job['id'], 'passed', '')
        with self.assertRaises(StoryError):
            self.service.select_take(self.plan['id'], self.sid, self.plan['revision'], 'foreign-job')

    def test_legacy_job_migrates_without_losing_result(self):
        raw = self.service._read('plans', self.plan['id'])
        shot = self.shot(raw)
        shot.pop('takes', None)
        shot.pop('selected_take_id', None)
        shot.update(job_id='legacy', produced_fingerprint='old')
        self.jobs['legacy'] = dict(id='legacy', status='DONE', video_path='videos/old.mp4', seed=99)
        self.service._write('plans', raw)
        migrated = self.service.get_plan(raw['id'])
        self.assertEqual(self.shot(migrated)['takes'][0]['job_id'], 'legacy')
        self.assertEqual(self.shot(migrated)['selected_take_id'], 'legacy')

    def test_legacy_capture_keeps_original_job_id_without_duplicate_takes(self):
        raw=self.service._read('plans',self.plan['id'])
        shot=self.shot(raw);shot.pop('takes');shot.pop('selected_take_id')
        shot.update(job_id='legacy-callback',produced_fingerprint=fingerprint(raw,shot))
        self.service._write('plans',raw)
        self.service.capture_result(dict(id='legacy-callback',status='DONE',video_path='videos/legacy.mp4'))
        self.plan=self.service.get_plan(raw['id'])
        self.assertEqual([t['job_id'] for t in self.shot(self.plan)['takes']],['legacy-callback'])

    def test_same_seed_unavailable_is_explicit_error(self):
        with self.assertRaises(StoryError):
            self.produce('same')
        self.assertTrue(self.produce())

    def test_result_without_open_browser_survives_restart(self):
        job=self.produce()
        self.service.capture_result(dict(job, status='DONE', video_path='videos/offline.mp4', seed=55))
        restored=StoryService(Path(self.tmp.name),job_lookup=lambda _:None).get_plan(self.plan['id'])
        self.assertEqual(self.shot(restored)['takes'][0]['video_path'],'videos/offline.mp4')

    def test_review_rejected_while_writer_owns_plan(self):
        job=self.produce(); self.done(job)
        self.service._write('jobs',dict(id='f'*32,plan_id=self.plan['id'],status='running',created_at='now'))
        with self.assertRaises(StoryError): self.review(job['id'])
        with self.assertRaises(StoryError):
            self.service.select_take(self.plan['id'],self.sid,self.plan['revision'],job['id'])

    def test_legacy_fingerprint_without_reference_field_is_translated(self):
        import hashlib,json
        raw=self.service._read('plans',self.plan['id'])
        shot=self.shot(raw)
        content={k:v for k,v in shot.items() if k not in {'takes','selected_take_id','approved','review_token','job_id','produced_fingerprint','id'}}
        content.update({k:raw[k] for k in ('style','project_id','characters','resolution','aspect_ratio','bible')})
        from app.services.story_service import shot_context
        content['scene']=shot_context(raw,shot)
        old=hashlib.sha256(json.dumps(content,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        shot.pop('takes');shot.pop('selected_take_id')
        shot.update(job_id='old-job',produced_fingerprint=old)
        self.jobs['old-job']=dict(id='old-job',status='DONE',video_path='videos/old.mp4')
        self.service._write('plans',raw)
        plan=self.service.get_plan(raw['id'])
        self.assertTrue(self.shot(plan)['takes'][0]['is_current'])

    def test_failed_take_keeps_selected_result(self):
        first = self.produce()
        self.done(first)
        second = self.produce()
        self.jobs[second['id']].update(status='FAILED', message='model error')
        self.plan = self.service.get_plan(self.plan['id'])
        self.assertEqual(self.shot(self.plan)['selected_take_id'], first['id'])
        self.assertEqual(self.shot(self.plan)['takes'][1]['status'], 'FAILED')


if __name__ == '__main__':
    unittest.main()
