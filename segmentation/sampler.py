"""Sample one image per second using presentation timestamps."""
from concurrent.futures import CancelledError
from contextlib import nullcontext
from pathlib import Path

import av
from PIL import ImageOps


def image_for(frame):
    # Respect phone rotation and keep the object proportions for non-16:9 video.
    ratio = min(512/frame.width, 512/frame.height)
    image = frame.reformat(max(1, round(frame.width*ratio)), max(1, round(frame.height*ratio)),
                           format='rgb24').to_image()
    if frame.rotation:
        image = image.rotate(frame.rotation, expand=True)
    return ImageOps.pad(image, (288, 512) if image.height > image.width else (512, 288))


def sample(path, consume, cancelled):
    """Decode once in presentation order, including variable frame rate video."""
    source = nullcontext(path) if hasattr(path, 'read') else Path(path).open('rb')
    with source as file, av.open(file, mode='r', options={'protocol_whitelist': 'file'}) as src:
        if not src.streams.video or not set(src.format.name.split(',')) & {'mov','mp4','matroska','webm','avi'}:
            raise ValueError('Choose an MP4, MOV, WebM, MKV or AVI video.')
        stream = src.streams.video[0]
        stream.thread_type = 'AUTO'
        stream.thread_count = 4
        expected = (float(stream.duration*stream.time_base) if stream.duration
                    else (src.duration or 0)/av.time_base)
        origin = last = None
        target = .5
        period = 1/float(stream.average_rate or 30)
        for i, frame in enumerate(src.decode(stream)):
            if cancelled():
                raise CancelledError()
            pts = frame.time if frame.time is not None else i*period
            if origin is None:
                origin = pts
            t = pts-origin
            while target <= t:
                # For gaps, hold the last frame until the next presentation time.
                chosen = last if last is not None and t-target > period else frame
                consume(image_for(chosen), target, expected)
                target += 1
            last = frame
        if last is None:
            raise ValueError('No video frames could be decoded.')
        duration = t + (float(last.duration*last.time_base) if last.duration else period)
        if target < duration or target == .5:
            consume(image_for(last), min(duration, target), duration)
        return max(1, round(duration*1000))
