import json
import unittest
from unittest.mock import patch

from app.services import h3_service
from app.services.queue_service import QueueJob, QueueService
from app.services.workflow_service import compose_generation_prompt
from app.routers.generations import CreateGenerationRequest, create_generation


class DialogueOnlyTests(unittest.TestCase):
    def test_only_structured_dialogue_is_in_the_speech_section(self):
        lines = [{'speaker': 'ธันวา', 'text': 'ไปด้วยกันไหมครับ'}]
        result = compose_generation_prompt('Visual note: say camera settings.', 'never read negative-marker', dialogue=lines)
        visual, speech = result.split('<spoken_dialogue>', 1)
        self.assertIn('negative-marker', visual)
        self.assertNotIn('negative-marker', speech)
        self.assertNotIn('camera settings', speech)
        self.assertIn(json.dumps(lines, ensure_ascii=False), speech)
        self.assertIn('Only the text values', speech)
        self.assertTrue(result.endswith('</spoken_dialogue>'))

    def test_explicit_empty_dialogue_forbids_speech_even_with_quotes_in_visuals(self):
        result = compose_generation_prompt('A sign says "hello". A person says "wrong".', 'narration', dialogue=[])
        speech = result.split('<spoken_dialogue>', 1)[1]
        self.assertIn('No spoken words', speech)
        self.assertNotIn('hello', speech)
        self.assertNotIn('wrong', speech)

    def test_omitted_or_null_dialogue_never_extracts_speech_from_prompts(self):
        for dialogue in (None, []):
            result = compose_generation_prompt('A person says "not authorized".', 'read this', dialogue=dialogue)
            speech = result.split('<spoken_dialogue>', 1)[1]
            self.assertIn('No spoken words', speech)
            self.assertNotIn('not authorized', speech)
        queue = QueueService()
        for supplied in ({}, {'dialogue': None}):
            with patch('app.routers.generations.queue_service', queue):
                job = create_generation(CreateGenerationRequest(prompt='Do not read this', type='T2V_LOW', **supplied))
            self.assertEqual(job['dialogue'], [])

    def test_speech_policy_does_not_fill_video_duration_by_repeating_or_improvising(self):
        result = compose_generation_prompt('A 30 second shot', dialogue=[{'speaker':'A','text':'Hello'}])
        speech = result.split('<spoken_dialogue>', 1)[1]
        self.assertIn('Do not loop', speech)
        self.assertIn('remain silent for the rest of the video', speech)
        self.assertIn('Do not stretch', speech)

    def test_api_and_queue_preserve_exact_dialogue_separate_from_prompt(self):
        lines = [{'speaker': 'มีนา', 'text': 'ตกหนักจัง!'}]
        queue = QueueService()
        with patch('app.routers.generations.queue_service', queue):
            result = create_generation(CreateGenerationRequest(prompt='A rainy street', type='T2V_LOW', dialogue=lines))
        self.assertEqual(result['dialogue'], lines)
        self.assertEqual(result['prompt'], 'A rainy street')

    def test_final_workflow_keeps_negative_and_cast_notes_out_of_dialogue(self):
        class StopBeforeExecution(RuntimeError):
            pass
        lines = [{'speaker': 'ธันวา', 'text': 'ไปด้วยกันไหมครับ'}]
        for mode in ('T2V', 'FL2VA', 'REF2VA', 'T2V_LOW', 'FL2VA_LOW', 'REF2VA_LOW'):
            with self.subTest(mode=mode):
                job = QueueJob(id='dialogue-test', prompt='Cast notes: white shirt. Visual text: hello.',
                    type=mode, resolution='0.5 MP', steps=6, seed=1, dialogue=lines,
                    negative_prompt='negative-marker', first_frame_name='frame.png', reference_names=['frame.png'])
                with patch.object(h3_service.config, 'COMFYUI_IS_REMOTE', True), patch(
                    'app.services.h3_service.comfyui_client.get_system_stats', return_value={}
                ), patch('app.services.h3_service.comfyui_client.submit_prompt', side_effect=StopBeforeExecution) as submit:
                    with self.assertRaises(StopBeforeExecution):
                        h3_service.process_job(job)
                graph = submit.call_args.args[0]
                prompts = [value for node in graph.values() for value in node.get('inputs', {}).values()
                           if isinstance(value, str) and '<spoken_dialogue>' in value]
                self.assertEqual(len(prompts), 1)
                speech = prompts[0].split('<spoken_dialogue>', 1)[1]
                self.assertNotIn('negative-marker', speech)
                self.assertNotIn('white shirt', speech)
                self.assertIn(lines[0]['text'], speech)
