# Set up Subtask Studio

On a configured Mac, launch [Start.command](Start.command). Run the commands below from the repository root when setting up a new machine.

## Fresh installation on Apple Silicon

Use the commands below only when setting up a new checkout with `uv` and `curl`. Allow about 4.6 GB for model weights plus space for the Python environment.

```sh
set -e
mkdir -p .local/imajev
revision=318e8dad55c12a1c6faddbec5f30489d2ee529ff
curl -fsSL "https://codeload.github.com/mohit67890/imajev/tar.gz/$revision" -o .local/imajev.tgz
echo '25b851d27feee0ee45698d7923aa62ce6602b52ca636da3e28a6b3d50f428a0b  .local/imajev.tgz' | shasum -a 256 -c -
tar -xzf .local/imajev.tgz --strip-components=1 -C .local/imajev
uv venv --python 3.11 .venv
uv pip install -r requirements.txt './.local/imajev[mlx]' mlx==0.32.5 transformers==5.27.1 huggingface-hub==2.7.0
export HF_HOME="${HF_HOME:-$HOME/.cache/huggingface}"
export HF_HUB_DISABLE_XET=1
(
  cd .local/imajev
  ../../.venv/bin/python scripts/download_model.py --model 2b
  ../../.venv/bin/hf download mohit67890/imajev-2b --revision e8cb9fc6e054a61ee3fdcff3cd20005ea6194588 --include 'mlx/*' --include 'calibration.json' --local-dir adapters/imajev-2b
)
```

The upstream downloader pins [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc) and records an absolute cache path. Rerun it after moving the cache. The [Imajev adapter](https://huggingface.co/mohit67890/imajev-2b/tree/e8cb9fc6e054a61ee3fdcff3cd20005ea6194588) supplies the decision head. The model files, local checkout, virtual environment and MP4s are Git-ignored.

## Launch and test

```sh
.venv/bin/python -m unittest discover
.venv/bin/python -m gui.app --open
```

## Optional parcel packing video

The single example comes from the [Axis Robotics industrial samples](https://huggingface.co/datasets/axisrobotics/axis-ego-centric-data-industrial-samples). The [reference](data/ground_truth/packing_full.json) uses the publisher's [event cues](https://huggingface.co/datasets/axisrobotics/axis-ego-centric-data-industrial-samples/resolve/b249d792d994b6c4d06b6596f39d2dd09ed3e2ab/logistics/8852b914eb67c3c05bca237cf5b03d19/%E6%89%93%E5%8C%85%E5%BF%AB%E9%80%92%E8%B4%A7%E5%93%81_semantic.json) plus visual review. It covers all 39,616 frames at 60,000/1,001 fps, rounded to millisecond boundaries. Treat transitions as provisional.

The video stays local. To recreate the sample on a new checkout, run the following from the repository root with FFmpeg installed. It verifies the original 1.23 GB download and creates an H.264 review copy with the same frame order and timing. The temporary source is removed automatically. An existing sample is preserved.

```sh
(
  set -e
  target=data/videos/packing_full.mp4
  if [ -e "$target" ]; then
    echo "Already present at $target"
    exit 0
  fi
  mkdir -p data/videos
  tmp=$(mktemp -d data/videos/.download.XXXXXX)
  trap 'rm -f "$tmp/source.mp4" "$tmp/review.mp4" && rmdir "$tmp"' EXIT
  curl -fLsS --retry 3 'https://huggingface.co/datasets/axisrobotics/axis-ego-centric-data-industrial-samples/resolve/b249d792d994b6c4d06b6596f39d2dd09ed3e2ab/logistics/8852b914eb67c3c05bca237cf5b03d19/%E6%89%93%E5%8C%85%E5%BF%AB%E9%80%92%E8%B4%A7%E5%93%81_raw_video.MP4' -o "$tmp/source.mp4"
  echo "b13cc4ab359788b30191d3243924e0a28979fe652e87205ea3ec9d10354b4b94  $tmp/source.mp4" | shasum -a 256 -c -
  ffmpeg -v error -i "$tmp/source.mp4" -map 0:v:0 -vf scale=960:540 -fps_mode passthrough \
    -c:v libx264 -preset veryfast -crf 18 -g 30 -bf 0 -pix_fmt yuv420p -movflags +faststart "$tmp/review.mp4"
  mv -n "$tmp/review.mp4" "$target"
)
```

Restart the app after downloading the sample or editing presets. For a new preset, copy the [YAML structure](configs/packing.yaml), change the title and ordered categories, and omit `sample` unless you have a local MP4 in `data/videos/`. The app offers the first available sample in alphabetical preset order.
