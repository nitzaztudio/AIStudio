import tempfile
import unittest
from pathlib import Path
from pydantic import ValidationError
from app.services.editor_models import EditorDraft, timeline_key
from app.services.editor_service import EditorService


class EditorCaptionPreservationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);(root/'videos').mkdir();(root/'videos/a.mp4').write_bytes(b'fixture')
        self.service=EditorService(root)

    def payload(self):
        return {'shots':[{'path':'videos/a.mp4','trim_end':10}],
            'subtitles':[{'start':2,'end':5,'text':'สวัสดี'}], 'subtitle_duration':10,
            'subtitle_key':None,'burn_subtitles':True,
            'subtitle_backup':{'subtitles':[{'start':2,'end':5,'text':'ต้นฉบับ'}],'duration':10,'key':'old'}}

    def test_stale_text_and_backup_survive_save_but_cannot_burn(self):
        saved=self.service.save_draft(EditorDraft(**self.payload()))
        self.assertEqual(saved['subtitles'][0]['text'],'สวัสดี')
        self.assertFalse(saved['burn_subtitles'])
        self.assertEqual(saved['subtitle_backup']['subtitles'][0]['text'],'ต้นฉบับ')
        loaded=self.service.get_draft(saved['id'])
        self.assertEqual(loaded['subtitle_backup'],saved['subtitle_backup'])

    def test_retimed_marker_becomes_current_fingerprint(self):
        data=self.payload();data['subtitle_key']='retimed-v1'
        saved=self.service.save_draft(EditorDraft(**data))
        self.assertEqual(saved['subtitle_key'],timeline_key(saved))
        self.assertTrue(saved['burn_subtitles'])

    def test_invalid_backup_rejected(self):
        data=self.payload();data['subtitle_backup']['subtitles'][0]['end']=20
        with self.assertRaises(ValidationError):EditorDraft(**data)
