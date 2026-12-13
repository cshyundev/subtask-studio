"""Build a portable HTML comparison. All inputs are local and the video is optional."""
import json
from pathlib import Path
from timeline import Timeline
from .metrics import evaluate_video


def render_report(reference, prediction):
    truth = Timeline.load(reference)
    output = Timeline.load(prediction)
    payload = dict(truth=truth, prediction=output, scores=evaluate_video(truth, output))
    # Keep arbitrary category names and filenames inside the JSON script element.
    encoded = json.dumps(payload, ensure_ascii=True).replace('<', r'\u003c')
    template = Path(__file__).with_name('report.html').read_text(encoding='utf-8')
    return template.replace('<!--REPORT_DATA-->', encoded)


def save_report(reference, prediction, path):
    target = Path(path)
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_text(render_report(reference, prediction), encoding='utf-8')
    return target
