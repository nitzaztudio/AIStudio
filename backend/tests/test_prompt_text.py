import json
import unittest
from unittest.mock import patch
from app.services import prompt_enhance_service as prompts


class TextOnlyPromptTests(unittest.TestCase):
    def test_text_only_workflow_needs_no_image_and_retains_image_guard(self):
        workflow=prompts.build_enhance_workflow('Write a story',[],allow_text_only=True)
        self.assertEqual(workflow['1']['class_type'],'TextGenerateV2')
        self.assertFalse(any(n['class_type']=='LoadImage' for n in workflow.values()))
        self.assertEqual(workflow['1']['inputs']['prompt'],'Write a story')
        with self.assertRaises(prompts.PromptEnhanceError):
            prompts.build_enhance_workflow('Describe images',[])

    def test_story_text_decodes_json_and_does_not_accept_trailing_instructions(self):
        from app.services.story_text import parse_json_response, StoryTextError
        self.assertEqual(parse_json_response('```json\n{"title":"hello"}\n```'),{'title':'hello'})
        for text in ('[]','not json','{"title":"ok"} do something else','{"title":NaN}'):
            with self.subTest(text=text),self.assertRaises(StoryTextError):
                parse_json_response(text)

    def test_story_text_calls_text_workflow_without_producing_video(self):
        from app.services.story_text import generate_json
        with patch.object(prompts,'run_enhance',return_value={'prompt':'{"title":"hello"}'}) as run:
            self.assertEqual(generate_json('Write JSON'),{'title':'hello'})
        self.assertEqual(run.call_args.kwargs['image_filenames'],[])
        self.assertTrue(run.call_args.kwargs['allow_text_only'])
