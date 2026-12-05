"""Play a video file (or a cut of a remote one) as scene frames: vertical crop or contained over a blurred copy."""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Iterator

from PIL import Image

from ..ffmpeg import ffmpeg_exe
from .base import SceneCtx


def probe_duration(src: str) -> float | None:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", src], capture_output=True, text=True, timeout=90)
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if not m:
        return None
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def cut_clip(src: str, start: float, dur: float, cache: Path) -> Path:
    """Copy just [start, start+dur] of a (possibly remote) video into the cache, re-encoded small and fast."""
    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{src}|{start:.2f}|{dur:.2f}".encode()).hexdigest()[:16]
    out = cache / f"cut_{key}.mp4"
    if out.exists() and out.stat().st_size > 0:
        return out
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.2f}", "-i", src,
           "-t", f"{dur:.2f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        raise RuntimeError(f"video cut failed: {r.stderr[-300:]}")
    return out


def video_frames(ctx: SceneCtx, path: Path, fit: str = "cover") -> Iterator[Image.Image]:
    W, H, fps = ctx.w, ctx.h, ctx.fps
    grade = "eq=brightness=-0.04:saturation=1.15:contrast=1.06"
    # slow push-in so even calm footage keeps moving
    zoom = f"scale=w='trunc(iw*(1+0.08*t/{max(ctx.duration, 0.5):.2f})/2)*2':h=-2:eval=frame,crop={W}:{H}"
    if fit == "contain":
        vf = (f"[0:v]fps={fps},split[a][b];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:2,eq=brightness=-0.28[bg];"
              f"[b]scale={W}:-2,{grade}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2*0.92")
        args = ["-filter_complex", vf]
    else:
        vf = f"fps={fps},scale={int(W * 1.02)}:{int(H * 1.02)}:force_original_aspect_ratio=increase,{zoom},{grade}"
        args = ["-vf", vf]
    cmd = [ffmpeg_exe(), "-v", "error", "-stream_loop", "-1", "-i", str(path), "-t", f"{ctx.duration + 0.5:.3f}",
           *args, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = W * H * 3
    last = None
    try:
        for _ in range(ctx.n_frames):
            buf = proc.stdout.read(size) if proc.stdout else b""
            if len(buf) == size:
                last = Image.frombytes("RGB", (W, H), buf)
            if last is None:
                last = Image.new("RGB", (W, H))
            yield last.copy()
    finally:
        proc.kill()
        proc.wait()
