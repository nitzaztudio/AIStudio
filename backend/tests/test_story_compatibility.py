import json
import unittest
from pydantic import ValidationError
from app.services.story_models import StoryPlan
from app.services.story_import import parse_story_import


class StoryCompatibilityTests(unittest.TestCase):
    def test_fractional_minutes_and_bounds(self):
        for minutes in (0.5, 1.25, 720):
            self.assertEqual(StoryPlan(target_minutes=minutes).target_minutes, minutes)
        for minutes in (0, -0.5, 720.1):
            with self.assertRaises(ValidationError):
                StoryPlan(target_minutes=minutes)

    def test_ratio_aliases_import_as_canonical_portrait(self):
        for ratio in ('9:16 (Vertical)', '9:16', '9:16 (Portrait Widescreen)'):
            result = parse_story_import(json.dumps({'premise': 'Test', 'aspect_ratio': ratio}))
            self.assertEqual(result['plan']['aspect_ratio'], '9:16 (Portrait)')

    def test_actual_character_ids_and_selection_aliases(self):
        cid = 'a' * 32
        for selection in (cid, {'character_id': cid, 'outfit_name': 'Travel'}, {'id': cid, 'outfit': 'Travel'}):
            expected_outfit = '' if isinstance(selection, str) else 'Travel'
            data = {'premise': 'Test', 'characters': [selection], 'chapters': [{'scenes': [{'shots': [
                {'characters': [selection], 'prompt': 'A traveler'}]}]}]}
            result = parse_story_import(json.dumps(data), 'project', lambda _: [{'id': cid}])
            self.assertEqual(result['plan']['characters'], [{'id': cid, 'outfit': expected_outfit}])
            self.assertEqual(result['plan']['chapters'][0]['scenes'][0]['shots'][0]['characters'], result['plan']['characters'])

    def test_descriptions_and_unknown_character_fields_are_actionable_errors(self):
        for character in ({'name': 'Traveler', 'appearance': 'Red coat'}, {'id': 'a' * 32, 'description': 'Red coat'}):
            with self.assertRaisesRegex(ValueError, 'characters|ตัวละคร'):
                parse_story_import(json.dumps({'premise': 'Test', 'characters': [character]}), 'project', lambda _: [{'id': 'a' * 32}])

    def test_conflicting_selection_aliases_are_rejected(self):
        with self.assertRaises(ValidationError):
            StoryPlan(characters=[{'id': 'a' * 32, 'character_id': 'b' * 32}])
