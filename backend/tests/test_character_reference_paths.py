import unittest
from types import SimpleNamespace
from unittest.mock import patch
from app.services import workflow_service as workflows
from app.services.h3_service import _select_reference_images, _select_audio_references


class CharacterReferencePathTests(unittest.TestCase):
    def test_job_selection_preserves_relative_subfolders(self):
        job=SimpleNamespace(reference_names=['cast/face.png'],audio_reference_names=['voices/actor.wav'])
        self.assertEqual(_select_reference_images(job),['cast/face.png'])
        self.assertEqual(_select_audio_references(job),['voices/actor.wav'])

    def test_remote_validation_preserves_subfolders(self):
        with patch.object(workflows.config,'COMFYUI_IS_REMOTE',True):
            self.assertEqual(workflows.validate_reference_files(['cast/face.png'])['checked'][0]['filename'],'cast/face.png')

    def test_standard_and_low_vram_workflows_preserve_reference_paths(self):
        with patch.object(workflows.config,'COMFYUI_IS_REMOTE',True):
            for builder in (workflows.build_ref2va_workflow,workflows.build_ref2va_gguf_workflow):
                graph=builder('scene',['cast/face.png'],audio_reference_filenames=['voices/actor.wav'])
                image_inputs=[node['inputs']['image'] for node in graph.values() if node.get('class_type')=='LoadImage']
                self.assertIn('cast/face.png',image_inputs)
                audio_inputs=[node['inputs']['audio'] for node in graph.values() if node.get('class_type')=='LoadAudio']
                self.assertIn('voices/actor.wav',audio_inputs)

    def test_unsafe_relative_paths_are_rejected(self):
        for name in ['../face.png','cast/../../face.png','C:/secret.png','/secret.png']:
            with self.subTest(name=name),self.assertRaises(workflows.WorkflowValidationError):
                workflows._prepare_reference_filenames([name])


if __name__=='__main__':
    unittest.main()
