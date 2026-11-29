import tempfile
import unittest
from pathlib import Path
from app.services.story_service import StoryService, StoryError, budgets

class StoryTests(unittest.TestCase):
    def test_budget(self):
        for minutes in (1, 11, 720):
            chapters = budgets(minutes * 60, min(48, (minutes + 9)//10))
            self.assertEqual(sum(chapters), minutes * 60)
            for seconds in chapters:
                scenes = budgets(seconds, (seconds + 119)//120)
                self.assertEqual(sum(scenes), seconds)
    def test_save_review_and_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            s = StoryService(Path(root))
            p = s.save_plan({'title':'A','premise':'B'})
            p['chapters']=[{'title':'C','duration_seconds':60,'scenes':[{'title':'S','duration_seconds':60,'shots':[{'title':'One','prompt':'visual','duration_seconds':5}]}]}]
            p = s.save_plan(p,p['id'])
            shot = p['chapters'][0]['scenes'][0]['shots'][0]
            shot['approved']=True
            p = s.save_plan(p,p['id'])
            self.assertTrue(p['chapters'][0]['scenes'][0]['shots'][0]['review_token'])
            p['chapters'][0]['scenes'][0]['shots'][0]['prompt']='changed'
            p = s.save_plan(p,p['id'])
            self.assertFalse(p['chapters'][0]['scenes'][0]['shots'][0]['approved'])
            with self.assertRaises(StoryError): s.save_plan({**p,'revision':1},p['id'])
    def test_all_batches_durable(self):
        calls=[]
        def generate(instruction):
            import json
            data=json.loads(instruction.split('\n',1)[1]); count=data['count']
            calls.append(data)
            if instruction.startswith('TASK:outline'): return {'title':'A','synopsis':'B','bible':'C','chapters':[{'title':'C','summary':'S'} for _ in range(count)]}
            if instruction.startswith('TASK:chapter'): return {'scenes':[{'title':'S','summary':'S'} for _ in range(count)]}
            return {'shots':[{'title':'X','prompt':'visual','character_ids':[]} for _ in range(count)]}
        with tempfile.TemporaryDirectory() as root:
            s=StoryService(Path(root),generator=generate)
            p=s.save_plan({'title':'A','premise':'B','target_minutes':3,'shot_seconds':3})
            j=s.enqueue(p['id'],{'kind':'all','revision':p['revision']})
            s.run_job(j['id'])
            self.assertEqual(s.get_job(j['id'])['status'],'completed')
            p=s.get_plan(p['id'])
            shots=[x for c in p['chapters'] for sc in c['scenes'] for x in sc['shots']]
            self.assertEqual(sum(x['duration_seconds'] for x in shots),180)
            self.assertTrue(all(x['count']<=12 for x in calls if x['schema'].startswith('shots')))
            self.assertEqual(StoryService(Path(root)).get_plan(p['id']),p)
