"""Predict one video using an ordered list of categories."""
from concurrent.futures import CancelledError
from pathlib import Path

from timeline import Timeline, categories as normalize, load_config
from .decoder import decode_spans
from .model import DecisionModel, build_question
from .sampler import sample


def segment_video(video, categories, *, open_start=False, progress=None,
                  cancelled=None, model=None):
    """Use the same classifier and decoder for names, category objects and YAML files."""
    steps = load_config(categories) if isinstance(categories, (str, Path)) else normalize(categories)
    cancelled = cancelled or (lambda: False)
    model = model or DecisionModel()
    classify = model.classifier(build_question(steps))
    rows = []

    def consume(image, timestamp, duration):
        if cancelled():
            raise CancelledError()
        rows.append(classify(image))
        if progress:
            progress(timestamp, duration)

    duration = sample(video, consume, cancelled)
    names = {f'step_{i}': step['name'] for i, step in enumerate(steps)}
    spans = decode_spans(rows, list(names), open_start)
    names['idle'] = 'Idle'
    segments = []
    for i, row in enumerate(spans):
        end = spans[i+1]['start'] if i+1 < len(spans) else duration
        segments.append(dict(start_ms=row['start'], end_ms=end, cycle=row['cycle'],
                             label=names[row['label']], keep=row['label'] != 'idle'))
    filename = Path(video).name if isinstance(video, (str, Path)) else None
    return Timeline(kind='prediction', video=filename, model=getattr(type(model), 'name', type(model).__name__),
                    duration_ms=duration, categories=steps, segments=segments).validate()
