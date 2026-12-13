import unittest
from concurrent.futures import CancelledError

from segmentation import segment_video
from segmentation.decoder import decode_spans
from tests.fixtures import certain, clip
from timeline import categories


class TestSegmentation(unittest.TestCase):
    def test_validation(self):
        for names in ([], [''], ['Idle'], ['fold', ' FOLD ']):
            with self.assertRaises(ValueError):
                categories([dict(name=n) for n in names])

    def test_pause_and_repetition(self):
        labels = ['idle','step_0','idle','step_0','step_1','idle','step_0','step_1']
        rows = decode_spans(list(map(certain, labels)), ['step_0', 'step_1'], False)
        self.assertEqual([r['cycle'] for r in rows], [0,1,1,1,1,1,2,2])
        self.assertEqual([r['label'] for r in rows], labels)

    def test_mid_cycle(self):
        rows = decode_spans([certain('step_1'),certain('step_0')], ['step_0', 'step_1'], True)
        self.assertEqual([r['cycle'] for r in rows], [1,2])

    def test_vfr_and_custom_question(self):
        questions = []
        class FakeModel:
            def classifier(self, question):
                questions.append(question)
                answers = iter(['step_0', 'step_1', 'step_0'])
                def classify(image):
                    assert image.height > image.width
                    return certain(next(answers))
                return classify

        source = clip([0, 6, 12, 15, 22, 30, 38, 45, 50, 61, 71])
        result = segment_video(source, [dict(name='Cut'), dict(name='Stack')], model=FakeModel())
        self.assertEqual(len(questions), 1)
        self.assertIn('Stack', questions[0]['criteria'].values())
        self.assertEqual([r['label'] for r in result['segments']], ['Cut','Stack','Cut'])
        self.assertEqual(result['duration_ms'], 3000)
        self.assertEqual(result['segments'][-1]['end_ms'], 3000)

    def test_short_clip(self):
        class FakeModel:
            def classifier(self, question):
                return lambda image: certain('idle')
        data = segment_video(clip([0,1,2]), [dict(name='Fold')], model=FakeModel())
        self.assertEqual(data['segments'], [dict(start_ms=0, end_ms=125, label='Idle',
                                                 cycle=0, keep=False)])
        with self.assertRaises(CancelledError):
            segment_video(clip([0,1,2]), ['Fold'], model=FakeModel(), cancelled=lambda:True)
