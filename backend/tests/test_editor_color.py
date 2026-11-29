import unittest
from pydantic import ValidationError
from app.services.editor_models import EditorDraft, timeline_key
from app.services.editor_models import ColorGrade
from app.services.editor_color import color_matrix, color_filters


class EditorColorTests(unittest.TestCase):
    def test_neutral_is_identity_and_warm_cool_are_symmetric(self):
        self.assertEqual(color_matrix(ColorGrade()),[[1,0,0,0],[0,1,0,0],[0,0,1,0]])
        self.assertEqual(color_filters(ColorGrade()),[])
        mono=color_matrix(ColorGrade(saturation=0))
        self.assertEqual(mono[0],mono[1])
        self.assertEqual(mono[1],mono[2])
        self.assertAlmostEqual(mono[0][0],.2126)
        warm=color_matrix(ColorGrade(temperature=100))
        cool=color_matrix(ColorGrade(temperature=-100))
        self.assertEqual(warm[0][0],cool[2][2])
        self.assertEqual(warm[2][2],cool[0][0])

    def test_color_is_persisted_without_invalidating_subtitles(self):
        baseline = EditorDraft(shots=[{'path':'videos/a.mp4'}])
        adjusted = EditorDraft(shots=[{'path':'videos/a.mp4','color':{
            'brightness':10, 'contrast':120, 'saturation':80, 'temperature':35,
        }}])
        self.assertEqual(adjusted.model_dump()['shots'][0]['color']['temperature'],35)
        self.assertEqual(timeline_key(baseline),timeline_key(adjusted))

    def test_color_limits_are_validated(self):
        for field,value in [('brightness',101),('brightness',-101),('contrast',-1),('contrast',201),
                            ('saturation',201),('temperature',-101),('brightness',float('nan'))]:
            with self.subTest(field=field,value=value),self.assertRaises(ValidationError):
                EditorDraft(shots=[{'path':'videos/a.mp4','color':{field:value}}])


if __name__=='__main__':
    unittest.main()
