import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.production_models import WorkflowProfile, RunRequest
from app.services.production_service import ComfyProductionClient, ProductionStore, validate_graph


GRAPH = {
    '1': {'class_type': 'Text', 'inputs': {'text': 'hello'}},
    '2': {'class_type': 'Save', 'inputs': {'value': ['1', 0], 'model': 'installed.safetensors'}},
}
INFO = {
    'Text': {'input': {'required': {'text': ['STRING', {}]}}},
    'Save': {'input': {'required': {'value': ['STRING', {}], 'model': [['installed.safetensors'], {}]}}},
}


class FakeComfy:
    def __init__(self):
        self.submissions = 0
        self.entry = {}
        self.fail_download = False

    def object_info(self):
        return INFO

    def submit_prompt(self, graph):
        self.submissions += 1
        return 'prompt-1', 'client', {}

    def get_history(self, ident):
        return {ident: self.entry} if self.entry else {}

    def download_output_file(self, info, destination):
        if self.fail_download:
            raise RuntimeError('download interrupted')
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b'output')


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.comfy = FakeComfy()
        self.store = ProductionStore(self.root, self.comfy)
        self.profile = WorkflowProfile(name='Qwen storyboard', stage='storyboard', workflow=GRAPH)

    def tearDown(self):
        self.tmp.cleanup()

    def save_run(self):
        profile = self.store.save_profile(self.profile)
        return self.store.run(RunRequest(profile_id=profile['id'], request_id='request-1'))

    def complete(self, filename='frame.png'):
        self.comfy.entry = {'status': {'completed': True, 'status_str': 'success'},
                            'outputs': {'2': {'images': [{'filename': filename, 'type': 'output'}]}}}

    def test_bad_graphs_rejected(self):
        for graph in ({'nodes': []}, {'1': {'class_type': 'X', 'inputs': {'a': ['missing', 0]}}},
                      {'1': {'class_type': 'X', 'inputs': {'a': ['1', 0]}}}):
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                validate_graph(graph)

    def test_h3_submission_uses_explicit_dialogue_without_editing_profile(self):
        graph = {'1': {'class_type': 'MiniMaxH3ImageToVideo', 'inputs': {'prompt': 'Visual notes only'}}}
        profile = self.store.save_profile(WorkflowProfile(name='H3', stage='video', workflow=graph))
        request = RunRequest(profile_id=profile['id'], request_id='speech-1',
                             dialogue=[{'speaker': 'Actor', 'text': 'Hello'}])
        with patch.object(self.comfy, 'object_info', return_value={'MiniMaxH3ImageToVideo': {'input': {}}}), \
                patch.object(self.comfy, 'submit_prompt', return_value=('id', 'client', {})) as submit:
            self.store.run(request)
        prompt = submit.call_args.args[0]['1']['inputs']['prompt']
        self.assertIn('<spoken_dialogue>', prompt)
        self.assertIn('Hello', prompt)
        self.assertEqual(self.store.list_profiles()[0]['workflow'], graph)

    def test_h3_defaults_to_no_speech_even_with_nonvideo_stage_label(self):
        graph = {'1': {'class_type': 'MiniMaxH3ReferenceToVideo', 'inputs': {'prompt': 'say something'}}}
        profile = self.store.save_profile(WorkflowProfile(name='H3', stage='character', workflow=graph))
        with patch.object(self.comfy, 'object_info', return_value={'MiniMaxH3ReferenceToVideo': {'input': {}}}), \
                patch.object(self.comfy, 'submit_prompt', return_value=('id', 'client', {})) as submit:
            self.store.run(RunRequest(profile_id=profile['id'], request_id='silent-1'))
        self.assertIn('No spoken words', submit.call_args.args[0]['1']['inputs']['prompt'])

    def test_unsupported_video_and_linked_h3_prompt_rejected_before_submit(self):
        graphs = [GRAPH, {'1': {'class_type': 'Text', 'inputs': {'text': 'visual'}},
                         '2': {'class_type': 'MiniMaxH3ImageToVideo', 'inputs': {'prompt': ['1', 0]}}}]
        for index, graph in enumerate(graphs):
            profile = self.store.save_profile(WorkflowProfile(name='Custom', stage='video', workflow=graph))
            with self.assertRaisesRegex(ValueError, 'Generator|ShortFilm'):
                self.store.run(RunRequest(profile_id=profile['id'], request_id=f'blocked-{index}'))
        self.assertEqual(self.comfy.submissions, 0)

    def test_preflight_detects_missing_nodes_and_models(self):
        graph = json.loads(json.dumps(GRAPH))
        graph['2']['inputs']['model'] = 'absent.safetensors'
        result = self.store.preflight(graph)
        self.assertFalse(result['ready'])
        self.assertIn('model', ' '.join(result['errors']))
        graph['2']['class_type'] = 'Missing'
        self.assertIn('Missing', ' '.join(self.store.preflight(graph)['errors']))

    def test_modern_combo_options_and_optional_autogrow(self):
        graph = {'1': {'class_type': 'Modern', 'inputs': {'mode': 'missing'}}}
        info = {'Modern': {'input': {'required': {'mode': ['COMBO', {'options': ['melody', 'full']}],
                                                  'images': ['COMFY_AUTOGROW_V3', {'min': 0}]}}}}
        with patch.object(self.comfy, 'object_info', return_value=info):
            self.assertFalse(self.store.preflight(graph)['ready'])
            graph['1']['inputs']['mode'] = 'melody'
            self.assertTrue(self.store.preflight(graph)['ready'])

    def test_connection_type_mismatch_fails_preflight(self):
        info = {'Image': {'input': {}, 'output': ['IMAGE']},
                'UseModel': {'input': {'required': {'model': ['MODEL', {}]}}}}
        graph = {'1': {'class_type': 'Image', 'inputs': {}},
                 '2': {'class_type': 'UseModel', 'inputs': {'model': ['1', 0]}}}
        with patch.object(self.comfy, 'object_info', return_value=info):
            self.assertFalse(self.store.preflight(graph)['ready'])
            info['UseModel']['input']['required']['model'][0] = 'MODEL, IMAGE'
            self.assertTrue(self.store.preflight(graph)['ready'])

    def test_accepted_prompt_id_retained_with_partial_node_errors(self):
        response = {'prompt_id': 'accepted-id', 'node_errors': {'3': {'errors': ['bad branch']}}}
        with patch('app.services.production_service.comfyui_client._http_request', return_value=response):
            ident, _, returned = ComfyProductionClient().submit_prompt(GRAPH)
        self.assertEqual(ident, 'accepted-id')
        self.assertEqual(returned['node_errors'], response['node_errors'])

    def test_unconfigured_stages_not_ready(self):
        self.assertEqual(self.store.list_profiles(), [])
        with self.assertRaises(ValueError):
            self.store.run(RunRequest(profile_id='missing', request_id='request-1'))
        self.assertEqual(self.comfy.submissions, 0)

    def test_duplicate_run_persists_across_restart(self):
        job = self.save_run()
        restarted = ProductionStore(self.root, self.comfy)
        again = restarted.run(RunRequest(profile_id=job['profile_id'], request_id='request-1'))
        self.assertEqual(job['id'], again['id'])
        self.assertEqual(self.comfy.submissions, 1)
        with self.assertRaises(ValueError):
            restarted.run(RunRequest(profile_id=job['profile_id'], request_id='request-1', label='changed'))

    def test_execution_error_not_success(self):
        job = self.save_run()
        self.comfy.entry = {'status': {'status_str': 'error', 'messages': [['execution_error', {'exception_message': 'OOM'}]]}}
        result = self.store.refresh(job['id'])
        self.assertEqual(result['status'], 'failed')
        self.assertIn('OOM', result['error'])

    def test_completion_requires_output_and_download_can_retry(self):
        job = self.save_run()
        self.complete()
        self.comfy.fail_download = True
        self.assertEqual(self.store.refresh(job['id'])['status'], 'collecting')
        self.comfy.fail_download = False
        result = self.store.refresh(job['id'])
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(self.store.asset(job['id'], 0).read_bytes(), b'output')
        self.assertEqual(self.comfy.submissions, 1)

    def test_listing_jobs_does_not_wait_for_asset_download(self):
        job = self.save_run()
        self.complete()
        entered, release, listed = threading.Event(), threading.Event(), threading.Event()
        original = self.comfy.download_output_file

        def download(info, destination):
            entered.set()
            release.wait(4)
            original(info, destination)

        with patch.object(self.comfy, 'download_output_file', side_effect=download):
            collector = threading.Thread(target=self.store.refresh, args=(job['id'],))
            collector.start()
            try:
                self.assertTrue(entered.wait(2))
                reader = threading.Thread(target=lambda: (self.store.list_jobs(), listed.set()))
                reader.start()
                try:
                    self.assertTrue(listed.wait(1), 'Listing blocked by a large output download')
                finally:
                    release.set()
                    reader.join(3)
            finally:
                release.set()
                collector.join(3)

    def test_outputs_are_bounded_and_paths_cannot_escape(self):
        job = self.save_run()
        self.complete('../../secret.png')
        result = self.store.refresh(job['id'])
        self.assertEqual(result['status'], 'collecting')
        self.assertFalse((self.root / 'secret.png').exists())
        with self.assertRaises(ValueError):
            self.store.get_job('../outside')
        with self.assertRaises(ValueError):
            self.store.asset(job['id'], -1)

    def test_uncertain_submission_never_auto_retries(self):
        profile = self.store.save_profile(self.profile)
        with patch.object(self.comfy, 'submit_prompt', side_effect=TimeoutError('lost response')):
            job = self.store.run(RunRequest(profile_id=profile['id'], request_id='request-1'))
        self.assertEqual(job['status'], 'uncertain')
        again = self.store.run(RunRequest(profile_id=profile['id'], request_id='request-1'))
        self.assertEqual(again['id'], job['id'])
        self.assertEqual(self.comfy.submissions, 0)

    def test_empty_completed_history_is_failure(self):
        job = self.save_run()
        self.comfy.entry = {'status': {'completed': True, 'status_str': 'success'}, 'outputs': {}}
        self.assertEqual(self.store.refresh(job['id'])['status'], 'failed')

    def test_frame_pair_uses_both_ends_and_rejects_outside_source(self):
        source = self.root / 'videos' / 'clip.mp4'
        source.parent.mkdir()
        source.write_bytes(b'video')
        positions = []

        def extract(**kwargs):
            positions.append(kwargs['position'])
            kwargs['destination'].write_bytes(b'jpeg')
            return {'created': True}

        with patch('app.services.production_service.media_processor.extract_frame', side_effect=extract):
            pair = self.store.create_pair('videos/clip.mp4')
            self.assertEqual(positions, ['first', 'last'])
            self.assertTrue(self.store.pair_archive(pair['id']).is_file())
            self.assertEqual(len(pair['frames']), 2)
            with self.assertRaises(ValueError):
                self.store.create_pair('../clip.mp4')


if __name__ == '__main__':
    unittest.main()
