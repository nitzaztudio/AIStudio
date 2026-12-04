import unittest
from unittest.mock import patch
import story_server as s

ID="a"*32
SHOT="b"*32
PLAN={"revision":3,"chapters":[{"id":"c"*32,"scenes":[{"id":"d"*32,"shots":[{"id":SHOT,"prompt":"old","approved":True,"review_token":"e"*32}]}]}]}

class StoryTests(unittest.TestCase):
    def test_preview_no_write(self):
        with patch.object(s,"get",return_value=PLAN),patch.object(s,"request") as write:
            result=s.h3_story_edit_shot(ID,SHOT,3,{"prompt":"new"})
            self.assertFalse(result["saved"])
            self.assertFalse(result["after"]["approved"])
            self.assertEqual(PLAN["chapters"][0]["scenes"][0]["shots"][0]["prompt"],"old")
            write.assert_not_called()
    def test_conflict(self):
        with patch.object(s,"get",return_value=PLAN),patch.object(s,"request") as write:
            with self.assertRaises(ValueError):
                s.h3_story_edit_shot(ID,SHOT,2,{"prompt":"new"},True)
            write.assert_not_called()
    def test_forbidden_fields(self):
        with self.assertRaises(ValueError):
            s.edit_shot(PLAN,SHOT,{"approved":True})
    def test_no_generation(self):
        with self.assertRaises(ValueError):
            s.request("POST","/api/story/"+ID+"/shots/"+SHOT+"/produce",{})
    def test_confirmed_save_mock(self):
        with patch.object(s,"get",return_value=PLAN),patch.object(s,"request",return_value={"revision":4}) as write:
            self.assertEqual(s.h3_story_edit_shot(ID,SHOT,3,{"prompt":"new"},True)["revision"],4)
            write.assert_called_once()
    def test_append_preview(self):
        with patch.object(s,"get",return_value=PLAN),patch.object(s,"request") as write:
            result=s.h3_story_add_item(ID,3,"shot","Next",10,"d"*32)
            self.assertFalse(result["preview"]["approved"])
            write.assert_not_called()
if __name__=="__main__":
    unittest.main()
