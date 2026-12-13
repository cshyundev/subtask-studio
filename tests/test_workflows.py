import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from starlette.testclient import TestClient

from annotation import ground_truth
from evaluation import evaluate_video, save_report
from gui.app import app, discover_presets
from segmentation import segment_video
from tests.fixtures import certain, clip
from timeline import Timeline


class Workflows(unittest.TestCase):
    def setUp(self):
        self.steps = ['Lift', 'Place']
        self.cuts = [dict(start_ms=i*1000, label=name)
                     for i, name in enumerate(['Idle','Lift','Idle','Lift','Place','Lift'])]
        self.args = dict(video='demo.mp4', duration_ms=6000, cuts=self.cuts)
        self.gt = ground_truth(categories_list=self.steps, **self.args)

    def test_api_roundtrip(self):
        model = Mock()
        model.classifier.return_value.side_effect = [certain('step_0'), certain('step_1')]
        with TemporaryDirectory() as folder:
            path = Path(folder)/'demo.mp4'
            path.write_bytes(clip(range(48)).getvalue())
            result = segment_video(video=path, categories=self.steps, model=model)
            self.assertEqual(result['video'], path.name)
            self.assertEqual([r['label'] for r in result.segments], self.steps)
            self.assertEqual(Timeline.load(result.save(path.with_suffix('.json'))), result)

    def test_invalid_intervals(self):
        for change in [dict(label='unknown'), dict(start_ms=999), dict(start_ms=1001),
                       dict(keep=False), dict(end_ms=1000)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                rows = self.gt.segments.copy()
                rows[1] = dict(rows[1], **change)
                Timeline.load(dict(self.gt, segments=rows))

    def test_mismatched_pair(self):
        pred = dict(self.gt, kind='prediction')
        longer = pred['segments'][:-1] + [dict(pred['segments'][-1], end_ms=7000)]
        for change in [dict(video='other.mp4'), dict(kind='ground_truth'),
                       dict(duration_ms=7000, segments=longer), dict(categories=self.steps+['Drop'])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate_video(self.gt, dict(pred, **change))

    def test_portable_report(self):
        gt = dict(self.gt, video='x</script><p>oops.mp4')
        with TemporaryDirectory() as folder:
            path = save_report(gt, dict(gt, kind='prediction'), Path(folder)/'report.html')
            html = path.read_text()
            self.assertNotIn(gt['video'], html)
            self.assertIn('\\u003c/script>', html)
            self.assertIn('"time_accuracy": 1.0', html)

    def test_manual_workflow(self):
        with TestClient(app, base_url='http://localhost') as client:
            doc = client.post('/api/ground-truth',json=dict(self.args, categories=self.steps)).json()
            self.assertEqual(doc, self.gt)
            self.assertEqual([r['cycle'] for r in doc['segments']], [0,1,1,1,1,2])
            pair = dict(reference=doc, prediction=dict(doc, kind='prediction'))
            self.assertIn('"time_accuracy": 1.0', client.post('/api/evaluate',json=pair).text)
            for invalid in [dict(pair, reference='bad.json'), dict(pair, prediction=doc), []]:
                self.assertEqual(client.post('/api/evaluate',json=invalid).status_code,400)
            for route in ['/api/evaluate','/api/ground-truth']:
                self.assertEqual(client.post(route, headers={'origin':'https://example.org'}).status_code,403)

    def test_arbitrary_preset_matches_list(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(discover_presets(root, root), dict(presets=[], sample=None))
            path = root/'assembly.yaml'
            path.write_text('title: Build\nsample: item.mp4\ncategories: [Lift, Place]\n')
            self.assertIsNone(discover_presets(root, root)['sample'])
            video = root/'item.mp4'
            video.write_bytes(clip(range(48)).getvalue())
            config = discover_presets(root, root)
            self.assertEqual(config['sample'], dict(preset=path.name, filename=video.name))
            self.assertEqual(config['presets'][0]['title'], 'Build')
            results = []
            for categories in (path, self.steps, config['presets'][0]['categories']):
                model = Mock()
                model.classifier.return_value.side_effect = [certain('step_0'), certain('step_1')]
                results.append(segment_video(video, categories, model=model))
                model.classifier.assert_called_once()
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[1], results[2])

    def test_sample_is_confined_to_video_directory(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            videos = root/'videos'
            videos.mkdir()
            (root/'other.mp4').touch()
            (root/'test.yaml').write_text('sample: ../other.mp4\ncategories: [Lift]\n')
            self.assertIsNone(discover_presets(root, videos)['sample'])
