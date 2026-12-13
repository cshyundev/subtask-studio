"""Interval overlap and one-to-one matching for any ordered video task."""


def spans(segments, frames):
    return [(s['start'], nxt['start'], s['label']) for s, nxt in
            zip(segments, segments[1:]+[{'start':frames}])]


def boundary_matches(a, b, tolerance):
    # Both lists are sorted. Earliest feasible pairing maximizes match count.
    i = 0
    matches = 0
    for x in a:
        while i < len(b) and b[i] < x - tolerance:
            i += 1
        if i < len(b) and b[i] <= x + tolerance:
            matches += 1
            i += 1
    return matches


def score_intervals(truth, pred, frames, rate, labels, idle_label):
    gt, hyp = spans(truth, frames), spans(pred, frames)
    hits = missed_work = caught_idle = idle = 0
    used = set()
    per_class = {}
    for a, b, label in gt:
        matched = False
        if label == idle_label:
            idle += b-a
        for j, (x, y, guess) in enumerate(hyp):
            overlap = max(0, min(b,y)-max(a,x))
            if not overlap:
                continue
            if guess == label:
                hits += overlap
                if label == idle_label:
                    caught_idle += overlap
                if not matched and j not in used and 2*overlap >= max(b,y)-min(a,x):
                    used.add(j)
                    matched = True
            elif guess == idle_label:
                missed_work += overlap
    for label in labels:
        total = sum(b-a for a,b,k in gt if k == label)
        if total:
            correct = sum(max(0,min(b,y)-max(a,x)) for a,b,k in gt for x,y,p in hyp
                          if k == p == label)
            per_class[label] = round(correct/total, 4)
    cuts = boundary_matches([s[0] for s in gt[1:]], [s[0] for s in hyp[1:]], rate)
    denom = len(gt)+len(hyp)-2
    return dict(segments=len(hyp), frame_accuracy=round(hits/frames,4),
                matched_cuts=cuts, boundary_f1_1s=round(2*cuts/denom,4) if denom else 1,
                segment_f1_iou50=round(2*len(used)/(len(gt)+len(hyp)),4),
                idle_seconds=round(float(idle/rate),3),
                idle_detected_seconds=round(float(caught_idle/rate),3),
                work_seconds_at_risk=round(float(missed_work/rate),3),
                frame_recall=per_class)


def evaluate_video(reference, output):
    """Evaluate two timelines or paths, with one-second boundary tolerance."""
    from timeline import Timeline

    truth = Timeline.load(reference)
    prediction = Timeline.load(output)
    if truth['kind'] != 'ground_truth' or prediction['kind'] != 'prediction':
        raise ValueError('Pass ground truth first and predictions second.')
    if truth['duration_ms'] != prediction['duration_ms']:
        raise ValueError('The video durations do not match.')
    if truth.get('video') and prediction.get('video') and truth['video'] != prediction['video']:
        raise ValueError('The source filenames do not match.')
    if {s['name'] for s in truth['categories']} != {s['name'] for s in prediction['categories']}:
        raise ValueError('The files must use the same category names.')

    def unpack(doc):
        return [dict(start=r['start_ms'], label=r['label']) for r in doc.segments]

    labels = [s['name'] for s in truth['categories']] + ['Idle']
    scores = score_intervals(unpack(truth), unpack(prediction), truth['duration_ms'], 1000, labels, 'Idle')
    scores['time_accuracy'] = scores.pop('frame_accuracy')
    scores['time_recall'] = scores.pop('frame_recall')
    return scores
