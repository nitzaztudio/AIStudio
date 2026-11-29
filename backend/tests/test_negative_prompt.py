import unittest
import json
from unittest.mock import patch
from app.services.queue_service import QueueJob
from app.services import h3_service
from app.services.workflow_service import compose_generation_prompt

class NegativePromptTests(unittest.TestCase):
    def test_empty_negative_preserves_original_prompt(self):
        for negative in (None,'','   '):
            self.assertEqual(compose_generation_prompt('A scene',negative),'A scene')

    def test_negative_is_forwarded_as_explicit_avoidance_instructions(self):
        result=compose_generation_prompt('Continue the scene','  blurry, subtitles, face changes  ')
        self.assertTrue(result.startswith('Continue the scene'))
        self.assertIn('Avoid',result)
        self.assertIn('blurry, subtitles, face changes',result)

    def test_fl2va_variants_send_avoidance_text_to_comfyui(self):
        class StopBeforeExecution(RuntimeError):
            pass
        for mode in ('FL2VA','FL2VA_LOW'):
            with self.subTest(mode=mode):
                job=QueueJob(id='negative-test',prompt='Continue walking',type=mode,resolution='0.1 MP',
                             steps=6,seed=42,negative_prompt='blurry, subtitles',first_frame_name='frame.png')
                with patch.object(h3_service.config,'COMFYUI_IS_REMOTE',True), patch(
                    'app.services.h3_service.comfyui_client.get_system_stats',return_value={}
                ), patch('app.services.h3_service.comfyui_client.submit_prompt',side_effect=StopBeforeExecution) as submit:
                    with self.assertRaises(StopBeforeExecution):
                        h3_service.process_job(job)
                graph=submit.call_args.args[0]
                self.assertIn('blurry, subtitles',json.dumps(graph))
                self.assertEqual(job.negative_prompt,'blurry, subtitles')

if __name__=='__main__':
    unittest.main()
