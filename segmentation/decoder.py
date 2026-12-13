"""Task-independent cyclic Viterbi decoding."""
import math


def decode(rows, steps, *, open_start=False):
    """Infer an ordered, repeated sequence with an idle state at every step."""
    if not rows or not steps:
        raise ValueError('Both samples and steps are required')
    next_step = dict(zip(steps, steps[1:] + steps[:1]))
    next_step['start'] = steps[0]

    def edges(state):
        step, paused = state
        yield state, 0
        if step != 'start':
            yield (step, not paused), 1.5
        yield (next_step[step], False), 0.85

    # A pause retains the last active step so work can resume or advance.
    scores = {('start', True): 0.0}
    if open_start:
        scores.update({(step, False): 0.0 for step in steps})
    history = []
    for row in rows:
        new, prev = {}, {}
        for before, score in scores.items():
            for state, cost in edges(before):
                step, paused = state
                label = 'idle' if paused else step
                # Uncertain samples contribute weaker evidence to the path.
                u = row['unknown']
                prob = (1-u)*row['p'][label] + u/(len(steps)+1)
                value = score - cost + math.log(max(1e-9, prob))
                if value > new.get(state, -math.inf):
                    new[state], prev[state] = value, before
        history.append(prev)
        scores = new
    state = max(scores, key=scores.get)
    best = []
    for prev in reversed(history):
        best.append('idle' if state[1] else state[0])
        state = prev[state]
    return best[::-1]


def decode_spans(samples, ids, open_start):
    """Collapse consecutive 1 Hz predictions into cycle-labeled intervals."""
    labels = decode(samples, ids, open_start=open_start)
    spans, cycle, last = [], 0, None
    for i, label in enumerate(labels):
        if spans and label == spans[-1]['label']:
            continue
        if label != 'idle':
            if last is None or (label == ids[0] and last == ids[-1] and len(ids) > 1):
                cycle += 1
            last = label
        spans.append(dict(start=i*1000, cycle=cycle, label=label))
    return spans
