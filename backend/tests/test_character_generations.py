import unittest
from unittest.mock import patch
from fastapi import HTTPException
from app.routers.generations import CreateGenerationRequest, create_generation
from app.services.queue_service import QueueService


class CharacterGenerationTests(unittest.TestCase):
    def test_selected_cast_upgrades_t2v_low_and_snapshots_project(self):
        request=CreateGenerationRequest(prompt='scene',type='T2V_LOW',project_id='project-1',characters=[{'id':'a'*32,'outfit':'Work'}])
        prepared={'prompt':'scene with cast','reference_names':['face.png'],'audio_reference_names':[],
                  'characters':[{'id':'a'*32,'name':'Actor','outfit':'Work'}]}
        with patch('app.routers.generations.character_store.prepare',return_value=prepared) as prepare, patch(
            'app.routers.generations.queue_service',QueueService()
        ):
            result=create_generation(request)
        self.assertEqual(result['type'],'REF2VA_LOW')
        self.assertEqual(result['project_id'],'project-1')
        self.assertEqual(result['characters'][0]['name'],'Actor')
        self.assertEqual(result['reference_names'],['face.png'])
        self.assertEqual(prepare.call_args.args[3],'REF2VA_LOW')

    def test_default_job_does_not_read_character_store(self):
        with patch('app.routers.generations.character_store.prepare') as prepare, patch(
            'app.routers.generations.queue_service',QueueService()
        ):
            result=create_generation(CreateGenerationRequest(prompt='scene',type='T2V'))
        prepare.assert_not_called()
        self.assertEqual(result['characters'],[])
        self.assertEqual(result['type'],'T2V')

    def test_cast_requires_project_and_fl2va_still_requires_frame(self):
        with self.assertRaises(HTTPException):
            create_generation(CreateGenerationRequest(prompt='scene',characters=[{'id':'a'*32}]))
        with patch('app.routers.generations.character_store.prepare',return_value={
            'prompt':'scene with cast','reference_names':[],'audio_reference_names':[],'characters':[]
        }):
            with self.assertRaises(HTTPException):
                create_generation(CreateGenerationRequest(prompt='scene',type='FL2VA',project_id='project-1',characters=[{'id':'a'*32}]))


if __name__=='__main__':
    unittest.main()
