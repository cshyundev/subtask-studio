"""Tiny in-memory videos and deterministic model responses for offline tests."""
import io
from fractions import Fraction

import av
from PIL import Image


def clip(timestamps, rate=24):
    buffer = io.BytesIO()
    with av.open(buffer, 'w', format='mp4') as dest:
        video = dest.add_stream('libx264', rate=rate)
        video.options = {"bf": "0"}
        video.width, video.height, video.pix_fmt = 80, 120, 'yuv420p'
        for tick in timestamps:
            frame = av.VideoFrame.from_image(Image.new('RGB', (80,120), 'navy'))
            frame.pts, frame.time_base = tick, Fraction(1, rate)
            dest.mux(video.encode(frame))
        dest.mux(video.encode(None))
    buffer.seek(0)
    return buffer


def certain(label):
    return dict(p={k: float(k == label) for k in ('step_0','step_1','idle')}, unknown=0.)
