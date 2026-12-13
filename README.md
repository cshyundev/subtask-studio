# Subtask Studio

Split a continuous video of a repeated task into steps and idle periods on an Apple Silicon Mac. Define the steps of one cycle in order. A frozen Imajev-2B model scores the choices about once per second, and a cyclic decoder estimates when each step starts and ends.

## Run locally

Follow [SETUP.md](SETUP.md) once. Then double-click [Start.command](Start.command) or run `.venv/bin/python -m gui.app --open` from the repository root. Keep the terminal open while using the app.

**For a prediction, use [Segment](http://127.0.0.1:8765/) alone.** Drop one video or browse for it. Enter the step names or select a preset. Add visual descriptions if helpful. Select **Video starts mid-cycle** when appropriate, then **Run segmentation**. Download the prediction as JSON or CSV before leaving the page.

```text
Video + ordered steps  →  Segment   →  prediction.json
Video + manual cuts    →  Annotate  →  ground-truth.json

prediction.json + ground-truth.json  →  Evaluate  →  scores and visual comparison
```

- [Annotate](http://127.0.0.1:8765/annotate) lets you create a reference independently. Use the same video and category names. Label the first interval at 00:00 and click the next label at each transition. Download the ground truth JSON.
- [Evaluate](http://127.0.0.1:8765/evaluate) compares the two JSON files. Select a red interval to inspect a disagreement. Attach the original video for synchronized playback. The downloadable HTML report contains the scores and timelines.

Processing runs locally. **Skip idle** changes playback only. Review intervals before discarding footage. Short actions can be missed, and visually similar steps can be confused. Try a short representative clip first.

## Python API

```python
from segmentation import segment_video

result = segment_video(
    video="recording.mp4",
    categories=["Pick up", "Inspect", "Place"],
)
result.save("outputs/prediction.json")
```

Pass a list of names, a list of objects with `name` and `description`, or a YAML file path. Idle is automatic. Use `open_start=True` for a partial first cycle. The GUI discovers YAML files in [configs/](configs/) at startup. Every task uses the same inference path.

## Parcel packing example

The [provisional ground truth](data/ground_truth/packing_full.json) covers 58 intervals and eight cycles in one recording. [Download the matching video](SETUP.md#optional-parcel-packing-video) to enable the sample button. Choosing the sample loads its [category preset](configs/packing.yaml). **Run segmentation** performs fresh inference on the whole 11-minute recording.

To compare a downloaded prediction with the reference, substitute your prediction path in this command.

```sh
.venv/bin/python -m evaluation data/ground_truth/packing_full.json \
  outputs/prediction.json --html outputs/comparison.html
```

## Code map

| Module | Responsibility |
|---|---|
| [segmentation/pipeline.py](segmentation/pipeline.py) | Sample frames, score categories and decode the repeating sequence |
| [annotation/cuts.py](annotation/cuts.py) | Turn manual cuts into ground truth |
| [evaluation/](evaluation/) | Score intervals and generate an interactive report |
| [gui/app.py](gui/app.py) | Connect the three [browser pages](gui/static/) to Python |
| [timeline.py](timeline.py) | Validate and save both kinds of timeline |

Each interval includes `start_ms` (inclusive), `end_ms` (exclusive), `label`, `cycle` and `keep`. The segments cover the recording exactly once. Idle segments have `keep=false`. Evaluation reports time accuracy, boundary F1 within one second, segment F1 at 50% overlap and work time labeled idle.

Run `.venv/bin/python -m unittest discover` to test the workflows without model weights or video downloads.
