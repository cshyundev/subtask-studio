"""Local, single-user frontend. Run from the repository root with python -m gui.app."""
import argparse
import asyncio
import json
import logging
import threading
import webbrowser
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path

import av
import uvicorn
import yaml
from starlette.applications import Starlette
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from annotation import ground_truth
from evaluation.visualization import render_report
from segmentation import segment_video
from timeline import categories, read_preset, CONFIGS, DATA

STATIC = Path(__file__).parent/'static'
worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='imajev')
busy = threading.Lock()


def page(name):
    def serve(request):
        return FileResponse(STATIC / f'{name}.html', headers={'Cache-Control': 'no-store'})
    return serve


def discover_presets(folder, videos):
    """Read task definitions independently of ground truth or predictions."""
    presets, sample = [], None
    for path in sorted(folder.glob('*.yaml')):
        try:
            task = read_preset(path)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            logging.warning('Skipping invalid preset %s: %s', path.name, exc)
            continue
        key = path.name
        presets.append(dict(key=key, title=task.get('title') or path.stem,
                            categories=task['categories']))
        name = task.get('sample')
        if sample is None and isinstance(name, str) and Path(name).name == name:
            video = videos / name
            if video.suffix.lower() == '.mp4' and video.is_file() and not video.is_symlink():
                sample = dict(preset=key, filename=name)
    return dict(presets=presets, sample=sample)


CONFIG = discover_presets(CONFIGS, DATA/'videos')
SAMPLE = DATA/'videos'/CONFIG['sample']['filename'] if CONFIG['sample'] else None


def config(request):
    return JSONResponse(CONFIG)


def example(request):
    if SAMPLE is None or not SAMPLE.is_file():
        return JSONResponse({'error': 'Sample missing'}, 404)
    return FileResponse(SAMPLE)


def process(source, steps, partial, report, stop, filename):
    # The worker owns the spooled upload until inference completes, even on disconnect.
    try:
        report(dict(status='Loading decision model'))
        data = segment_video(video=source, categories=steps, open_start=partial,
                             cancelled=stop.is_set,
                             progress=lambda t,d: report(dict(status='Analyzing video', time=t, duration=d)))
        data["video"] = filename
        report(dict(result=data))
    except CancelledError:
        pass
    except av.error.FFmpegError:
        report(dict(error='Could not decode the video. Try an H.264 MP4 file.'))
    except ValueError as exc:
        report(dict(error=str(exc)))
    except Exception:
        logging.exception('Segmentation failed')
        report(dict(error='Local inference failed. Check the model installation and server log.'))
    finally:
        if source != SAMPLE:
            source.close()
        busy.release()
        report(None)


def local_only(endpoint):
    async def handle(request):
        origin = request.headers.get('origin')
        if origin and origin != f'{request.url.scheme}://{request.headers["host"]}':
            return JSONResponse({'error': 'Use the local application page.'}, 403)
        return await endpoint(request)
    return handle


async def analyze(request):
    if not busy.acquire(blocking=False):
        return JSONResponse({'error': 'A video is still processing. Wait a moment and try again.'}, 409)
    form = None
    handed_off = False
    try:
        form = await request.form(max_files=1, max_fields=3)
        steps = categories(json.loads(form.get('steps', '[]')))
        partial = form.get('partial') == 'true'
        upload = form.get('video')
        if form.get('sample') == 'true' and SAMPLE is not None and SAMPLE.is_file() and upload is None:
            source = SAMPLE
        elif isinstance(upload, UploadFile) and upload.size:
            source = upload.file
        else:
            raise ValueError('Choose one nonempty video.')
        queue = asyncio.Queue()
        loop = asyncio.get_running_loop()
        stop = threading.Event()

        def report(message):
            if not stop.is_set():
                loop.call_soon_threadsafe(queue.put_nowait, message)

        async def stream():
            try:
                yield b'{"status":"Preparing video"}\n'
                while (message := await queue.get()) is not None:
                    yield (json.dumps(message)+'\n').encode()
            finally:
                stop.set()

        response = StreamingResponse(stream(), media_type='application/x-ndjson')
        filename = SAMPLE.name if upload is None else Path(upload.filename or 'video').name
        worker.submit(process, source, steps, partial, report, stop, filename)
        handed_off = True
        return response
    except (TypeError, ValueError) as exc:
        return JSONResponse({'error': str(exc)}, 400)
    finally:
        if not handed_off:
            busy.release()
            if form is not None:
                await form.close()


async def export_ground_truth(request):
    try:
        doc = await request.json()
        result = ground_truth(doc['video'], doc['duration_ms'], doc['categories'], doc['cuts'])
        return JSONResponse(result)
    except (TypeError, ValueError, KeyError) as exc:
        return JSONResponse({'error': str(exc)}, 400)


async def compare(request):
    try:
        doc = await request.json()
        if not isinstance(doc, dict):
            raise ValueError('Expected a pair of JSON timelines.')
        reference, prediction = doc.get('reference'), doc.get('prediction')
        if not isinstance(reference, dict) or not isinstance(prediction, dict):
            raise ValueError('Choose two JSON timeline files.')
        html = await asyncio.to_thread(render_report, reference, prediction)
        return HTMLResponse(html)
    except (TypeError, ValueError, KeyError, FileNotFoundError) as exc:
        return JSONResponse({'error': str(exc)}, 400)


app = Starlette(routes=[
    Route('/', page('segment')),
    Route('/annotate', page('annotate')),
    Route('/evaluate', page('evaluate')),
    Route('/api/config', config),
    Route('/sample.mp4', example),
    Route('/api/analyze', local_only(analyze), methods=['POST']),
    Route('/api/ground-truth', local_only(export_ground_truth), methods=['POST']),
    Route('/api/evaluate', local_only(compare), methods=['POST']),
])
app.mount('/static', StaticFiles(directory=STATIC))
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1','localhost'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--port', default=8765, type=int)
    args = parser.parse_args()
    if args.open:
        threading.Timer(1.2, webbrowser.open, args=(f'http://127.0.0.1:{args.port}/',)).start()
    uvicorn.run(app, host='127.0.0.1', port=args.port)
