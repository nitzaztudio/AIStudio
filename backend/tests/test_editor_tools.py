import tempfile
import unittest
import uuid
from pathlib import Path
from pydantic import ValidationError
from app.services.editor_models import EditorDraft, timeline_key
from app.services.editor_pipeline import EditorPipeline


class EditorToolContracts(unittest.TestCase):
    def test_edit_fields_survive_validation_and_change_subtitle_identity(self):
        base = EditorDraft(shots=[{'path': 'videos/a.mp4'}])
        key = timeline_key(base)
        edited = EditorDraft(shots=[{'path': 'videos/a.mp4', 'trim_start': .2, 'trim_end': 2, 'speed': 2}])
        self.assertEqual(edited.shots[0].model_dump()['speed'], 2)
        self.assertNotEqual(timeline_key(edited), key)
        self.assertNotEqual(timeline_key(base), timeline_key(base.model_copy(update={'fps': 60})))
        edited.shots[0].volume = 0
        edited.shots[0].fade_in = .1
        self.assertEqual(timeline_key(edited), timeline_key(edited.model_dump()))

    def test_invalid_edit_ranges(self):
        for fields in ({'trim_start': -1}, {'trim_start': 2, 'trim_end': 1}, {'speed': 0}, {'speed': 5},
                       {'crop': {'x': .8, 'y': 0, 'width': .5, 'height': 1}},
                       {'trim_start': 0, 'trim_end': .05, 'speed': 4}):
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                EditorDraft(shots=[{'path': 'videos/a.mp4', **fields}])

    def test_music_paths_and_output_contract(self):
        draft = EditorDraft(music=[{'path': 'editor/audio/' + 'a' * 32 + '.m4a', 'start': 2, 'volume': .2}], aspect_ratio='9:16', fps=60)
        self.assertEqual(draft.model_dump()['music'][0]['start'], 2)
        for path in ('../secret', 'editor/audio/../../secret', 'https://host/a.mp3'):
            with self.assertRaises(ValidationError):
                EditorDraft(music=[{'path': path}])


if __name__ == '__main__':
    unittest.main()
