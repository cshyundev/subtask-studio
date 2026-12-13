"""Build a reference timeline from manually labeled transitions."""
from pathlib import Path

from timeline import Timeline, categories


def ground_truth(video, duration_ms, categories_list, cuts):
    """Close the intervals at the next cut and derive cycle IDs from the step order."""
    steps = categories(categories_list)
    names = [s['name'] for s in steps]
    if not isinstance(cuts, list) or not cuts or not all(isinstance(c, dict) for c in cuts):
        raise ValueError('Label the first interval at 00:00.')
    rows, previous, cycle = [], None, 0
    for i, cut in enumerate(cuts):
        label = cut.get('label')
        if label != 'Idle':
            if label not in names:
                raise ValueError(f'Unknown category at cut {i+1}.')
            if previous is None or (label == names[0] and previous != label):
                cycle += 1
            previous = label
        end = cuts[i+1].get('start_ms') if i+1 < len(cuts) else duration_ms
        rows.append(dict(start_ms=cut.get('start_ms'), end_ms=end, label=label,
                         cycle=cycle, keep=label != 'Idle'))
    return Timeline(kind='ground_truth', video=Path(video).name, categories=steps,
                    duration_ms=duration_ms, segments=rows).validate()
