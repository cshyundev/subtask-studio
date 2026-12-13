"""Lazy offline Imajev runtime, shared by the CLI and single-video worker."""
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1] / '.local/imajev'
ADAPTER = REPO / 'adapters/imajev-2b'


class DecisionModel:
    name = "Imajev-2B"

    def __init__(self):
        os.environ['HF_HUB_OFFLINE'] = '1'
        from vision_decision.backend import MLXDirect
        from vision_decision.calibration import TemperatureCalibrator
        self.model = MLXDirect(str(REPO/'artifacts/model.json'), adapter=str(ADAPTER/'mlx'))
        self.cal = TemperatureCalibrator.load(ADAPTER/'calibration.json')

    def classifier(self, question):
        from vision_decision.jev_api import to_request, to_response
        request = to_request({'questions': {'action': question}})

        def classify(image):
            answers, _ = self.model.score_request(
                [image], request.fields, request.state, rotations=1)
            answer = self.cal.calibrate_result(answers[0], 'choice', len(question['criteria']),
                                               image=True, photo_only=True)
            result = to_response(request, [answer])['answers']['action']
            return dict(p=result['probabilities'], unknown=result['unknown_probability'])

        return classify


def build_question(steps):
    criteria = {f'step_{i}': item['name'] + (' — '+item['description'] if item['description'] else '')
                for i, item in enumerate(steps)}
    criteria['idle'] = 'Waiting, resting or doing an unrelated action outside the listed work.'
    return dict(type='choice', instructions='Which step of this repetitive task is happening now? '
                'Focus on the visible action, objects being handled and their current state.', criteria=criteria)
