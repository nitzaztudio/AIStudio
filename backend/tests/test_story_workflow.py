import copy
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from pydantic import ValidationError
from app.services.story_models import StoryPlan
from app.services.story_service import StoryService, StoryError, compose_prompt, shots


def generate(instruction):
    data=json.loads(instruction.split('\n',1)[1]);n=data['count']
    if instruction.startswith('TASK:outline'):
        return {'title':'เรื่องทดสอบ','synopsis':'เริ่ม ปัญหา และคลี่คลาย','bible':'ตัวเอกชื่อมะลิ เสื้อผ้าใช้กำหนดภาพเท่านั้น','chapters':[{'title':f'ตอน {i+1}','summary':'ตัวเอกแก้ปัญหา'} for i in range(n)]}
    if instruction.startswith('TASK:chapter'):
        return {'scenes':[{'title':f'ฉาก {i+1}','summary':'เดินเข้าห้อง','location':'office','time_of_day':'morning','continuity_in':'door closed','continuity_out':'door open'} for i in range(n)]}
    return {'shots':[{'title':f'Shot {data["context"]["offset"]+i+1}','action':'เดินเข้าห้อง','camera':'medium shot','prompt':'A woman enters the office.','negative_prompt':'','dialogue':[],'character_ids':[],'continuity_in':'door closed','continuity_out':'door open'} for i in range(n)]}


class StoryWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.produced=[];self.queue={}
        def produce(payload):
            self.produced.append(payload);job={'id':uuid.uuid4().hex,'status':'PENDING','prompt':payload['prompt']};self.queue[job['id']]=job;return job
        self.store=StoryService(self.root,generator=generate,producer=produce,job_lookup=self.queue.get)
        self.addCleanup(self.store.stop)
    def plan(self,**changes):
        return self.store.save_plan({'premise':'A woman solves a mystery','target_minutes':1,'shot_seconds':8,**changes})
    def run_kind(self,p,kind,**values):
        job=self.store.enqueue(p['id'],{'kind':kind,'revision':p['revision'],**values});self.store.run_job(job['id'])
        self.assertEqual(self.store.get_job(job['id'])['status'],'completed',self.store.get_job(job['id']).get('error'))
        return self.store.get_plan(p['id'])
    def ready(self):
        p=self.run_kind(self.plan(),'all');s=shots(p)[0];s.update(approved=True,review_token=uuid.uuid4().hex)
        return self.store.save_plan(p,p['id'])
    def test_planning_never_produces_video_and_batches_are_bounded(self):
        p=self.run_kind(self.plan(target_minutes=3,shot_seconds=3),'outline')
        p=self.run_kind(p,'chapter',chapter_id=p['chapters'][0]['id']);scene=p['chapters'][0]['scenes'][0]
        p=self.run_kind(p,'shots',scene_id=scene['id']);self.assertEqual(len(shots(p)),12)
        p=self.run_kind(p,'all');self.assertEqual(sum(s['duration_seconds'] for s in shots(p)),180)
        self.assertEqual(self.produced,[]);self.assertTrue(all(not s['approved'] for s in shots(p)))
    def test_fractional_minutes_plan_with_integer_second_budgets(self):
        p=self.run_kind(self.plan(target_minutes=0.5),'all')
        self.assertEqual(sum(s['duration_seconds'] for s in shots(p)),30)
    def test_story_sends_only_dialogue_field_as_authoritative_speech(self):
        p=self.ready();s=shots(p)[0]
        s.update(dialogue=[{'speaker':'มีนา','text':'ตกหนักจัง'}],negative_prompt='do not read this')
        s.update(approved=True,review_token=uuid.uuid4().hex)
        p=self.store.save_plan(p,p['id'])
        self.store.produce(p['id'],s['id'],p['revision'])
        self.assertEqual(self.produced[-1]['dialogue'],s['dialogue'])
        self.assertNotIn('ตกหนักจัง',self.produced[-1]['prompt'])
    def test_cancel_after_batch_preserves_outline_and_resumes(self):
        p=self.plan();job=self.store.enqueue(p['id'],{'kind':'all','revision':p['revision']})
        calls=[]
        def cancel_after(instruction):
            calls.append(instruction);self.store.cancel(job['id']);return generate(instruction)
        self.store.generator=cancel_after;self.store.run_job(job['id'])
        self.assertEqual(self.store.get_job(job['id'])['status'],'cancelled')
        partial=self.store.get_plan(p['id']);self.assertTrue(partial['chapters']);self.assertFalse(shots(partial))
        self.store.generator=generate;complete=self.run_kind(partial,'all')
        self.assertEqual(sum(s['duration_seconds'] for s in shots(complete)),60)
    def test_review_is_required_and_uppercase_active_job_is_idempotent(self):
        p=self.run_kind(self.plan(),'all');s=shots(p)[0]
        with self.assertRaises(StoryError):self.store.produce(p['id'],s['id'],p['revision'])
        s.update(approved=True,review_token=uuid.uuid4().hex);p=self.store.save_plan(p,p['id'])
        result=self.store.produce(p['id'],s['id'],p['revision'])
        second=self.store.produce(p['id'],s['id'],result['plan']['revision'])
        self.assertEqual(result['job']['id'],second['job']['id']);self.assertEqual(len(self.produced),1)
    def test_edited_content_requires_a_fresh_review_but_can_be_reviewed_in_one_save(self):
        p=self.ready();s=shots(p)[0];s['prompt']='A woman sits down.'
        p=self.store.save_plan(p,p['id']);self.assertFalse(shots(p)[0]['approved'])
        shots(p)[0].update(prompt='A woman stands.',approved=True,review_token=uuid.uuid4().hex)
        p=self.store.save_plan(p,p['id']);self.assertTrue(shots(p)[0]['approved'])
        p['chapters'][0]['scenes'][0]['location']='garden';p=self.store.save_plan(p,p['id'])
        self.assertFalse(shots(p)[0]['approved'])
    def test_submission_retains_edits_and_authoritative_metadata(self):
        p=self.ready();s=shots(p)[0]
        def producer(payload):
            latest=self.store.get_plan(p['id']);shots(latest)[0]['prompt']='Changed during upload'
            self.store.save_plan(latest,p['id']);return {'id':'generated-job','status':'PENDING'}
        self.store.producer=producer
        result=self.store.produce(p['id'],s['id'],p['revision']);updated=shots(result['plan'])[0]
        self.assertEqual(updated['prompt'],'Changed during upload');self.assertFalse(updated['approved'])
        self.assertEqual(updated['job_id'],'generated-job')
        data=copy.deepcopy(result['plan']);shots(data)[0]['job_id']='forged'
        self.assertEqual(shots(self.store.save_plan(data,p['id']))[0]['job_id'],'generated-job')
    def test_dialogue_is_separate_and_outfit_alias_is_not_in_prompt(self):
        p=self.ready();s=shots(p)[0];s['dialogue']=[{'speaker':'มะลิ','text':'สวัสดีค่ะ'}]
        s['characters']=[{'id':'a'*32,'outfit':'Office (ชุดทำงานหลัก)'}]
        prompt=compose_prompt(p,s)
        self.assertNotIn('สวัสดีค่ะ',prompt);self.assertNotIn('ชุดทำงานหลัก',prompt)
        self.assertIn('never speak',prompt);self.assertIn('office',prompt)
    def test_restart_and_malformed_ai_preserve_saved_work(self):
        p=self.plan();job=self.store.enqueue(p['id'],{'kind':'outline','revision':p['revision']})
        self.store._write('jobs',{**job,'status':'running'})
        restarted=StoryService(self.root,generator=generate)
        self.assertEqual(restarted.get_job(job['id'])['status'],'interrupted')
        self.store.generator=lambda _: {'chapters':[]}
        failed=self.store.enqueue(p['id'],{'kind':'outline','revision':p['revision']});self.store.run_job(failed['id'])
        self.assertEqual(self.store.get_job(failed['id'])['status'],'failed')
        self.assertEqual(self.store.get_plan(p['id'])['revision'],p['revision'])
    def test_active_writing_locks_saves_and_stale_revisions_are_rejected(self):
        p=self.plan();job=self.store.enqueue(p['id'],{'kind':'outline','revision':p['revision']})
        with self.assertRaises(StoryError):self.store.save_plan(p,p['id'])
        self.store.cancel(job['id']);changed=self.store.save_plan(p,p['id'])
        with self.assertRaises(StoryError):self.store.save_plan(p,p['id'])
        self.assertGreater(changed['revision'],p['revision'])
    def test_validation(self):
        for fields in ({'target_minutes':0},{'target_minutes':721},{'shot_seconds':0},{'shot_seconds':16}):
            with self.assertRaises(ValidationError):StoryPlan(**fields)
