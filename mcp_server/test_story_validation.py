import unittest
from story_validation import validate_story

class ValidationTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(validate_story({})["errors"],1)
    def test_valid_shot(self):
        shot=dict(id="a",prompt="Wide shot",duration_seconds=10,characters=[],dialogue=[],approved=True,review_token="b")
        plan=dict(chapters=[dict(duration_seconds=10,scenes=[dict(duration_seconds=10,shots=[shot])])])
        result=validate_story(plan)
        self.assertEqual(result["errors"],0)
        self.assertEqual(result["warnings"],0)
        self.assertEqual(result["duration_seconds"],10)
    def test_missing_prompt_and_cast(self):
        shot=dict(id="a",duration_seconds=10,characters=[{"id":"unknown"}])
        plan=dict(chapters=[dict(duration_seconds=10,scenes=[dict(duration_seconds=10,shots=[shot])])])
        self.assertEqual(validate_story(plan)["errors"],2)
if __name__=="__main__":
    unittest.main()
