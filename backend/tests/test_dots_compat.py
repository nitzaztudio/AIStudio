import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('dots_compat', Path(__file__).resolve().parents[2] / 'scripts/patch-dots-tts.py')
compat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compat)


class DotsCompatibilityTests(unittest.TestCase):
    def test_missing_prompt_field_is_added_once(self):
        source = '''try:
    class DotsTTSPatcher:
        def _ensure_dynamic_state(self, device):
            self.pins = {
                    "active": False,
            }
except Exception:
    pass
'''
        patched = compat.patch_source(source)
        self.assertIn('"current_prompt": False', patched)
        self.assertEqual(compat.patch_source(patched), patched)
        compile(patched, '<patched>', 'exec')

    def test_unknown_layout_is_not_modified(self):
        with self.assertRaises(ValueError):
            compat.patch_source('class DifferentPatcher: pass')
