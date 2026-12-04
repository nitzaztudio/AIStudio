import unittest

from app.services import workflow_service as workflow


class WorkflowAspectRatioTests(unittest.TestCase):
    def test_story_portrait_label_is_normalized_for_all_low_vram_workflows(self):
        cases = (
            (workflow.build_t2v_gguf_workflow, {}, workflow.NODE_GGUF_T2V_RESOLUTION),
            (workflow.build_fl2va_gguf_workflow, {'first_frame_filename': 'frame.png'}, workflow.NODE_GGUF_FL2VA_RESOLUTION),
            (workflow.build_ref2va_gguf_workflow, {'reference_filenames': ['frame.png']}, workflow.NODE_GGUF_REF2VA_RESOLUTION),
        )
        for builder, kwargs, node in cases:
            with self.subTest(builder=builder.__name__):
                result = builder(prompt='A rainy evening.', aspect_ratio='9:16 (Portrait)', **kwargs)
                self.assertEqual(result[node]['inputs']['aspect_ratio'], '9:16 (Portrait Widescreen)')

    def test_shared_validator_accepts_legacy_story_label(self):
        self.assertEqual(workflow._validate_aspect_ratio('9:16 (Portrait)'), '9:16 (Portrait Widescreen)')
        with self.assertRaises(workflow.WorkflowValidationError):
            workflow._validate_aspect_ratio('invalid')
