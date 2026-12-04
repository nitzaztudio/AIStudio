import copy
import tempfile
import unittest
import uuid

from pydantic import ValidationError
from app.services.story_models import StoryPlan
from app.services.story_service import StoryService, shots
from app.services import workflow_service


class StoryReferenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.payloads = []
        def produce(payload):
            self.payloads.append(payload)
            return {'id': uuid.uuid4().hex, 'status': 'COMPLETED'}
        self.store = StoryService(directory.name, producer=produce)
        self.plan = self.store.save_plan({'premise': 'Rainy evening', 'chapters': [{
            'title': 'Episode', 'reference_names': ['episode.png'], 'scenes': [
                {'title': 'First', 'reference_names': ['scene.png'], 'shots': [{'prompt': 'A person.'}]},
                {'title': 'Second', 'shots': [{'prompt': 'A street.'}]},
            ]}]})

    def approve(self, plan):
        for shot in shots(plan):
            shot.update(approved=True, review_token=uuid.uuid4().hex)
        return self.store.save_plan(plan, plan['id'])

    def test_persistence_scene_override_and_chapter_fallback_reach_workflow(self):
        p = self.approve(self.plan)
        self.assertEqual(p['chapters'][0]['reference_names'], ['episode.png'])
        for index, expected in ((0, ['scene.png']), (1, ['episode.png'])):
            p = self.store.produce(p['id'], shots(p)[index]['id'], p['revision'])['plan']
            self.assertEqual(self.payloads[-1]['type'], 'REF2VA_LOW')
            self.assertEqual(self.payloads[-1]['reference_names'], expected)

    def test_reference_changes_invalidate_only_affected_shots(self):
        p = self.approve(self.plan)
        p['chapters'][0]['reference_names'] = ['replacement.png']
        p = self.store.save_plan(p, p['id'])
        self.assertTrue(shots(p)[0]['approved'])
        self.assertFalse(shots(p)[1]['approved'])
        p = self.approve(p)
        p['chapters'][0]['scenes'][0]['reference_names'] = []
        p = self.store.save_plan(p, p['id'])
        self.assertFalse(shots(p)[0]['approved'])
        self.assertTrue(shots(p)[1]['approved'])

    def test_nine_effective_images_are_all_wired_into_ref2va_workflow(self):
        p = self.plan
        names = [f'images/{i}.png' for i in range(9)]
        p['chapters'][0]['scenes'][0]['reference_names'] = names
        p = self.approve(p)
        self.store.produce(p['id'], shots(p)[0]['id'], p['revision'])
        payload = self.payloads[-1]
        workflow = workflow_service.build_ref2va_gguf_workflow(
            prompt=payload['prompt'], reference_filenames=payload['reference_names'],
            aspect_ratio=payload['aspect_ratio'])
        inputs = workflow[workflow_service.NODE_GGUF_REF2VA_NODE]['inputs']
        links = [value for key, value in inputs.items() if key.startswith('ref_images.ref_image_')]
        self.assertEqual(len(links), 9)
        self.assertEqual([workflow[link[0]]['inputs']['image'] for link in links], names)

    def test_empty_lists_keep_text_to_video_and_legacy_drafts_load(self):
        p = copy.deepcopy(self.plan)
        p['chapters'][0].pop('reference_names', None)
        for scene in p['chapters'][0]['scenes']:
            scene.pop('reference_names', None)
        p = self.approve(p)
        self.store.produce(p['id'], shots(p)[0]['id'], p['revision'])
        self.assertEqual(self.payloads[-1]['type'], 'T2V_LOW')
        self.assertEqual(self.payloads[-1]['reference_names'], [])

    def test_limits_types_paths_and_duplicates_are_validated_for_both_scopes(self):
        invalid = [['a.png'] * 10, ['../a.png'], ['/a.png'], ['C:/a.png'],
                   ['a.mp4'], ['a.svg'], ['a.png', 'a.png']]
        for scope in ('chapter', 'scene'):
            for names in invalid:
                with self.subTest(scope=scope, names=names):
                    p = copy.deepcopy(self.plan)
                    target = p['chapters'][0] if scope == 'chapter' else p['chapters'][0]['scenes'][0]
                    target['reference_names'] = names
                    with self.assertRaises(ValidationError):
                        StoryPlan.model_validate(p)
        p = copy.deepcopy(self.plan)
        p['chapters'][0]['reference_names'] = [f'images/{i}.png' for i in range(9)]
        self.assertEqual(len(StoryPlan.model_validate(p).chapters[0].reference_names), 9)
