import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from starlette.testclient import TestClient
from gui.app import app
from tests.fixtures import clip, certain
from evaluation.metrics import evaluate_video


class TestApp(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url='http://127.0.0.1')
        self.addCleanup(self.client.close)
        self.steps = json.dumps([dict(name='Lift'),dict(name='Place')])

    def test_pages_and_assets(self):
        for route, page in [('/', 'segment'), ('/annotate', 'annotate'), ('/evaluate', 'evaluate')]:
            with self.subTest(page=page):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                for name in ['style.css', 'navigation.js', f'{page}.js']:
                    url = f'/static/{name}'
                    self.assertIn(url, response.text)
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_upload(self):
        with patch('segmentation.pipeline.DecisionModel') as model:
            model.return_value.classifier.return_value.side_effect = [certain('step_0'), certain('step_1')]
            response = self.client.post('/api/analyze', data={'steps':self.steps},
                                        files={'video':('other.mp4',clip(range(48)))})
        result = json.loads(response.text.splitlines()[-1])['result']
        model.return_value.classifier.assert_called_once()
        self.assertEqual([r['label'] for r in result['segments']], ['Lift','Place'])
        truth = dict(result, kind='ground_truth')
        self.assertEqual(evaluate_video(truth, result)['time_accuracy'], 1)
        with self.assertRaises(ValueError):
            evaluate_video(truth, dict(result, segments=result['segments'][:1]))

    def test_local_only(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/data/ground_truth/reference.json').status_code, 404)
        response = self.client.post('/api/analyze', headers={'origin':'https://example.org'})
        self.assertEqual(response.status_code, 403)
        response = self.client.post('/api/analyze', data={'steps':self.steps})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.post('/api/analyze', data={'steps':'[]'}).status_code, 400)

    def test_local_example_runs_inference(self):
        with TemporaryDirectory() as folder:
            source = Path(folder)/'test.mp4'
            source.write_bytes(clip(range(48)).getvalue())
            with patch('gui.app.SAMPLE', source), patch('segmentation.pipeline.DecisionModel') as model:
                model.return_value.classifier.return_value.side_effect = [certain('step_0'), certain('step_1')]
                response = self.client.post('/api/analyze', data={'steps': self.steps, 'sample':'true'})
            result = json.loads(response.text.splitlines()[-1])['result']
            model.return_value.classifier.assert_called_once()
            self.assertEqual(result['video'], source.name)
            self.assertEqual(len(result['segments']), 2)
