"""File contract shared by prediction, manual annotation and evaluation."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
CONFIGS = ROOT / 'configs'


def categories(items):
    """Return a normalized copy of a list of names or name/description objects."""
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 253:
        raise ValueError('Enter 1 to 253 categories.')
    clean, seen = [], {'idle'}
    for item in items:
        if isinstance(item, str):
            item = {'name': item}
        if not isinstance(item, dict):
            raise ValueError('Invalid category.')
        name, cue = item.get('name'), item.get('description', '')
        if not isinstance(name, str) or not name.strip() or len(name) > 128:
            raise ValueError('Each step needs a name of 1 to 128 characters.')
        if not isinstance(cue, str) or len(cue) > 1000:
            raise ValueError('Keep each visual description within 1,000 characters.')
        key = name.strip().casefold()
        if key in seen:
            raise ValueError('Use distinct names. Idle is already included.')
        seen.add(key)
        clean.append(dict(name=name.strip(), description=cue.strip()))
    return clean


def read_preset(path):
    import yaml
    data = yaml.safe_load(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict) or 'categories' not in data:
        raise ValueError('Expected a YAML mapping with a categories list.')
    data['categories'] = categories(data['categories'])
    return data


def load_config(path):
    return read_preset(path)['categories']


class Timeline(dict):
    """JSON-compatible timeline with inclusive starts and exclusive ends in ms."""

    @property
    def segments(self):
        return self['segments']

    def validate(self):
        if self.get('kind') not in ('prediction', 'ground_truth'):
            raise ValueError('Choose a prediction or ground-truth JSON file.')
        duration = self.get('duration_ms')
        if type(duration) is not int or duration < 1:
            raise ValueError('Expected a positive integer duration_ms.')
        if self.get('video') is not None and not isinstance(self['video'], str):
            raise ValueError('Invalid video filename.')
        self['categories'] = categories(self.get('categories'))
        names = {step['name'] for step in self['categories']} | {'Idle'}
        if not isinstance(self.get('segments'), list):
            raise ValueError('Missing segments.')
        cursor = 0
        for i, row in enumerate(self.segments, 1):
            if not isinstance(row, dict):
                raise ValueError(f'Invalid segment {i}.')
            a, b, label = row.get('start_ms'), row.get('end_ms'), row.get('label')
            if type(a) is not int or type(b) is not int or cursor != a or not a < b <= duration:
                raise ValueError(f'Gap, overlap or invalid time in segment {i}.')
            if not isinstance(label, str) or label not in names or row.get('keep') is not (label != 'Idle'):
                raise ValueError(f'Invalid label or keep flag in segment {i}.')
            if type(row.get('cycle')) is not int or row['cycle'] < 0:
                raise ValueError(f'Invalid cycle in segment {i}.')
            cursor = b
        if cursor != duration:
            raise ValueError('The timeline must cover the complete video.')
        return self

    def save(self, path):
        self.validate()
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
        return target

    @classmethod
    def load(cls, source):
        if isinstance(source, (str, Path)):
            source = json.loads(Path(source).read_text(encoding='utf-8'))
        if not isinstance(source, dict):
            raise ValueError('Expected a timeline object.')
        return cls(source).validate()
