import unittest
from unittest.mock import patch
import story_writer_server as w
ID="a"*32
PLAN={"revision":1,"premise":"Test","chapters":[]}
class WriterTests(unittest.TestCase):
    def test_preview(self):
        with patch.object(w,"load",return_value=("/api/story/"+ID,PLAN)),patch.object(w,"job_request") as call:
            result=w.h3_story_write(ID,1,"outline")
            self.assertFalse(result["queued"])
            self.assertFalse(result["preview"]["replace"])
            call.assert_not_called()
    def test_confirm_mock(self):
        with patch.object(w,"load",return_value=("/api/story/"+ID,PLAN)),patch.object(w,"job_request",return_value={"status":"queued"}) as call:
            self.assertEqual(w.h3_story_write(ID,1,"outline",confirm=True)["status"],"queued")
            call.assert_called_once()
    def test_invalid_kind(self):
        with patch.object(w,"load",return_value=("/api/story/"+ID,PLAN)):
            with self.assertRaises(ValueError):
                w.h3_story_write(ID,1,"produce")
    def test_no_video(self):
        with self.assertRaises(ValueError):
            w.job_request("POST","/api/story/"+ID+"/shots/"+ID+"/produce")
    def test_cancel_preview(self):
        with patch.object(w,"h3_story_list_jobs",return_value=[{"id":ID,"status":"running"}]),patch.object(w,"job_request") as call:
            self.assertFalse(w.h3_story_cancel_job(ID,ID)["cancelled"])
            call.assert_not_called()
    def test_validation(self):
        with patch.object(w,"get",return_value=PLAN):
            self.assertEqual(w.h3_story_validate(ID)["errors"],1)
if __name__=="__main__":
    unittest.main()
