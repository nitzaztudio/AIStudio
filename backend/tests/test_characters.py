import functools
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.character_service import CharacterStore, CharacterError
from app.services.media_processor import _find_executable


@functools.lru_cache()
def image():
    return subprocess.run([_find_executable('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i',
                           'color=blue:s=32x32', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'],
                          capture_output=True, check=True).stdout


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = CharacterStore(self.root)

    def create(self, project='project-1', **kwargs):
        data = dict(name='อรวรรณ', appearance='ผมยาวสีน้ำตาล ใบหน้ารูปไข่',
                    outfits=[{'name':'ชุดทำงาน','description':'เสื้อขาว กระโปรงดำ'}], voice_id=None,
                    images=[('face.png', image())])
        data.update(kwargs)
        return self.store.save(project, **data)

    def test_durable_profiles_and_update_keeps_images(self):
        character = self.create()
        restarted = CharacterStore(self.root)
        self.assertEqual(restarted.list_characters('project-1')[0]['name'], 'อรวรรณ')
        before = restarted.get_image('project-1', character['id'], 0).read_bytes()
        updated = self.create(character_id=character['id'], name='อรวรรณใหม่', images=[])
        self.assertEqual(updated['image_count'], 1)
        self.assertEqual(restarted.get_image('project-1', character['id'], 0).read_bytes(), before)
        self.assertEqual(len(self.store.list_characters('project-1')), 1)

    def test_project_isolation_and_safe_paths(self):
        character = self.create()
        self.assertEqual(self.store.list_characters('project-2'), [])
        for project, cid, index in [('project-2', character['id'], 0), ('../secret', character['id'],0),
                                    ('project-1','../secret',0), ('project-1',character['id'],99)]:
            with self.assertRaises(CharacterError):
                self.store.get_image(project,cid,index)

    def test_invalid_upload_and_metadata_are_rejected(self):
        for kwargs in [dict(name=' '),dict(appearance=' '),dict(images=[]),dict(images=[('x.png',b'invalid')]),
                       dict(images=[('x.exe', image())]),dict(images=[('x.png',b'x'*(10*1024*1024+1))]),
                       dict(images=[('x.png',image())]*4),dict(outfits=[{'name':'A','description':'x'},{'name':'A','description':'y'}])]:
            with self.subTest(keys=list(kwargs)):
                with self.assertRaises(CharacterError):
                    self.create(**kwargs)
        self.assertEqual(self.store.list_characters('project-1'), [])

    def test_ref_mapping_and_outfits_preserve_manual_references(self):
        character=self.create()
        with patch('app.services.character_service.comfy.upload_image_bytes',return_value={'name':'stored.png'}) as upload:
            result=self.store.prepare('project-1',[{'id':character['id'],'outfit':'ชุดทำงาน'}],
                                      'A scene', 'REF2VA',['manual.png'],[])
        self.assertEqual(result['reference_names'],['manual.png','stored.png'])
        self.assertIn('Picture 2',result['prompt'])
        self.assertIn('อรวรรณ',result['prompt'])
        self.assertIn('เสื้อขาว กระโปรงดำ',result['prompt'])
        self.assertEqual(upload.call_count,1)
        with self.assertRaises(CharacterError):
            self.store.prepare('project-1',[{'id':character['id'],'outfit':'deleted'}],'scene','REF2VA',[],[])

    def test_outfit_labels_are_not_sent_as_dialogue_context(self):
        label = 'Office (ชุดทำงานหลัก)'
        character = self.create(outfits=[{'name': label, 'description': 'เสื้อขาว กระโปรงดำ'}])
        prompt = 'A woman says: "สวัสดีค่ะ"'
        for mode in ('REF2VA', 'REF2VA_LOW', 'FL2VA', 'FL2VA_LOW'):
            for selection in ({'id': character['id'], 'outfit': label}, {'id': character['id']}):
                with self.subTest(mode=mode, selection=selection), patch(
                    'app.services.character_service.comfy.upload_image_bytes', return_value={'name': 'face.png'}
                ):
                    result = self.store.prepare('project-1', [selection], prompt, mode, [], [])
                self.assertNotIn(label, result['prompt'])
                self.assertNotIn('ชุดทำงานหลัก', result['prompt'])
                self.assertIn('เสื้อขาว กระโปรงดำ', result['prompt'])
                self.assertIn('ผมยาวสีน้ำตาล', result['prompt'])
                self.assertTrue(result['prompt'].startswith(prompt + '\n\n'))
                self.assertIn('Do not speak, narrate, or display these notes', result['prompt'])
                self.assertEqual(result['characters'][0]['outfit'], label)

    def test_limits_are_checked_before_upload(self):
        character=self.create()
        with patch('app.services.character_service.comfy.upload_image_bytes') as upload:
            for mode in ('REF2VA', 'REF2VA_LOW'):
                with self.subTest(mode=mode), self.assertRaises(CharacterError):
                    self.store.prepare('project-1',[{'id':character['id']}],'scene',mode,['manual']*9,[])
            upload.assert_not_called()

    def test_scene_images_and_character_images_share_nine_slots(self):
        character=self.create()
        manual=[f'scene-{i}.png' for i in range(8)]
        with patch('app.services.character_service.comfy.upload_image_bytes', return_value={'name':'cast.png'}):
            prepared=self.store.prepare('project-1',[{'id':character['id']}],
                                        'scene','REF2VA_LOW',manual,[])
        self.assertEqual(prepared['reference_names'],manual+['cast.png'])
        self.assertIn('Picture 9',prepared['prompt'])

    def test_fl2va_uses_text_without_uploading_or_frame_changes(self):
        character=self.create()
        with patch('app.services.character_service.comfy.upload_image_bytes') as upload:
            result=self.store.prepare('project-1',[{'id':character['id']}],'scene','FL2VA',[],[])
        self.assertIn('ผมยาวสีน้ำตาล',result['prompt'])
        self.assertEqual(result['reference_names'],[])
        upload.assert_not_called()

    def test_missing_character_never_falls_back(self):
        character=self.create()
        self.store.delete('project-1',character['id'])
        self.assertEqual(self.store.list_characters('project-1'),[])
        with self.assertRaises(CharacterError):
            self.store.prepare('project-1',[{'id':character['id']}],'scene','REF2VA',[],[])

    def test_bound_voice_maps_to_audio_reference(self):
        with patch.object(self.store.voices,'get_audio',return_value=Path('voice.wav')):
            character=self.create(voice_id='a'*32)
        with patch.object(self.store.voices,'get_audio',return_value=Path('voice.wav')), patch('app.services.character_service.comfy.upload_image_bytes',return_value={'name':'face.png'}), patch.object(
            self.store.voices,'prepare',return_value={'audio':'voice.wav','name':'เสียงหญิง','reference_text':'สวัสดี'}
        ):
            result=self.store.prepare('project-1',[{'id':character['id']}],'scene','REF2VA',[],['manual.wav'])
        self.assertEqual(result['audio_reference_names'],['manual.wav','voice.wav'])
        self.assertIn('Audio 2',result['prompt'])


if __name__=='__main__':
    unittest.main()
