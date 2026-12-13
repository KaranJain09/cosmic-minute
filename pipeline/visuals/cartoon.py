"""Cartoon characters with faces, drawn by code (no footage, no copyrighted characters).

Set  visual.backend = "cartoon"  and  visual.cartoon = {...}. Keep on_screen_text null on cartoon scenes.

  Characters ("who"): earth, moon, sun, mars, asteroid, saturn, black_hole, alien, astronaut, comet, emoji
  Moods: happy, laugh, shock, angry, love, smug, sad, cool, scared, dizzy

  {"type": "talk", "cast": [{"who": "earth", "mood": "cool", "say": "Main hoon hi aisi"},
                            {"who": "asteroid", "mood": "love", "say": "Haaye!"}]}
      1-2 characters; speech bubbles appear one after another, the speaker's mouth moves with the voice.
      Optional "then": a mood the character switches to half-way (e.g. happy -> shock).

  {"type": "chase", "a": {"who": "asteroid", "mood": "love", "say": "Ruko na jaanu!"},
                    "b": {"who": "earth", "mood": "scared", "say": "Peecha chhod!"}}
      A runs after B in a loop, hopping, with hearts/sweat. Bubbles: A's line, then B's.

  {"type": "boom", "a": {"who": "asteroid", "mood": "angry"}, "b": {"who": "moon", "mood": "happy", "then": "dizzy"},
   "text": "DHISHOOM!", "debris": {"who": "asteroid", "mood": "shock", "say": "Byeee!"}}
      A crashes into B: flash, comic burst word, screen shake, B gets dizzy, a chunk flies off (optional).

  {"type": "reaction", "who": "moon", "mood": "shock", "text": "BRUH"}      (or "say": "..." for a bubble)
      One big character with an expression over anime speed lines, plus a comic word or a bubble.

Bubble lines and comic words: 1-4 words, Roman Hinglish, never a copy of the narration line.
Also used by overlay.py (reaction stickers) and render.py (googly faces on photos, visual.face).
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterator

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..config import hex_rgb
from .base import SceneCtx, VisualBackend
from .common import clamp, ease_out_back, ease_out_cubic, paste_center, render_rich, scaled, space_background

SS = 2                      # supersampling for smooth cartoon lines
INK = (24, 18, 40)
MOUTH = (120, 20, 42)
WHITE = (255, 255, 255)
MOODS = {"happy", "laugh", "shock", "angry", "love", "smug", "sad", "cool", "scared", "dizzy"}
WHO = {
    "earth": ("#2F8FEA", "#1B5FB4"), "moon": ("#D3D7E0", "#9AA1B0"), "sun": ("#FFCE2E", "#FF9A00"),
    "mars": ("#EC6A3F", "#B6431F"), "asteroid": ("#A08E7C", "#6D5C4D"), "saturn": ("#EDC57E", "#BC8C40"),
    "black_hole": ("#2A2238", "#0C0912"), "alien": ("#7EE36E", "#3EA33A"), "astronaut": ("#F4F6FA", "#B9C1CD"),
    "comet": ("#A8ECFF", "#4FC3F7"), "emoji": ("#FFD43B", "#F59F00"),
}
CARTOON_TYPES = {"talk", "chase", "boom", "reaction"}
STICKER_KINDS = MOODS | {"skull", "fire", "eyes"}


# ----------------------------------------------------------------- shapes
def heart(d: ImageDraw.ImageDraw, x: float, y: float, s: float, fill, outline=None, width: int = 0) -> None:
    """Heart centred at (x, y), about 2s wide."""
    r = s * 0.55
    pts = [(x - s * 1.0, y - s * 0.1), (x, y + s * 1.0), (x + s * 1.0, y - s * 0.1)]
    if outline is not None:
        g = width
        d.ellipse([x - s * 1.05 - g, y - s * 0.75 - g, x - s * 1.05 + 2 * r + g, y - s * 0.75 + 2 * r + g], fill=outline)
        d.ellipse([x + s * 1.05 - 2 * r - g, y - s * 0.75 - g, x + s * 1.05 + g, y - s * 0.75 + 2 * r + g], fill=outline)
        d.polygon([(x - s * 1.0 - g * 1.2, y - s * 0.1), (x, y + s * 1.0 + g * 1.6), (x + s * 1.0 + g * 1.2, y - s * 0.1)],
                  fill=outline)
    d.ellipse([x - s * 1.05, y - s * 0.75, x - s * 1.05 + 2 * r, y - s * 0.75 + 2 * r], fill=fill)
    d.ellipse([x + s * 1.05 - 2 * r, y - s * 0.75, x + s * 1.05, y - s * 0.75 + 2 * r], fill=fill)
    d.polygon(pts, fill=fill)


def drop(d: ImageDraw.ImageDraw, x: float, y: float, s: float, fill=(120, 200, 255), outline=INK, width: int = 3) -> None:
    """Tear/sweat drop, round end at (x, y + s*0.4)."""
    d.polygon([(x, y - s), (x - s * 0.62, y + s * 0.15), (x + s * 0.62, y + s * 0.15)], fill=outline)
    d.ellipse([x - s * 0.7, y - s * 0.2, x + s * 0.7, y + s * 1.2], fill=outline)
    k = width
    d.polygon([(x, y - s + k * 1.8), (x - s * 0.62 + k, y + s * 0.15), (x + s * 0.62 - k, y + s * 0.15)], fill=fill)
    d.ellipse([x - s * 0.7 + k, y - s * 0.2 + k, x + s * 0.7 - k, y + s * 1.2 - k], fill=fill)


def _grow(pts, c, g):
    out = []
    for x, y in pts:
        dx, dy = x - c, y - c
        L = math.hypot(dx, dy) or 1
        out.append((c + dx * (L + g) / L, c + dy * (L + g) / L))
    return out


# ----------------------------------------------------------------- bodies
@lru_cache(maxsize=96)
def body_sprite(who: str, r: int, seed: int = 0) -> Image.Image:
    """Character body without face, S x S with the character centred."""
    if who not in WHO:
        who = "emoji"
    S = int(r * 3.0)
    R, C = r * SS, S * SS / 2
    N = S * SS
    rng = np.random.default_rng(seed * 31 + len(who))
    base, shade = hex_rgb(WHO[who][0]), hex_rgb(WHO[who][1])
    ow = max(6, int(R * 0.065))
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if who == "asteroid":
        n = 15
        rad = rng.uniform(0.86, 1.04, n)
        pts = [(C + math.cos(2 * math.pi * k / n) * R * rad[k], C + math.sin(2 * math.pi * k / n) * R * rad[k] * 0.93)
               for k in range(n)]

        def shape(dd, g, fill):
            dd.polygon(_grow(pts, C, g), fill=fill)
    else:
        def shape(dd, g, fill):
            dd.ellipse([C - R - g, C - R - g, C + R + g, C + R + g], fill=fill)

    ring_front = None
    if who in ("saturn", "black_hole"):
        ring = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        rd = ImageDraw.Draw(ring)
        rc = (232, 196, 120) if who == "saturn" else (255, 150, 40)
        box = [C - R * 1.85, C - R * 0.48, C + R * 1.85, C + R * 0.48]
        rd.ellipse(box, outline=INK, width=int(R * 0.2))
        rd.ellipse([box[0] + ow * 0.7, box[1] + ow * 0.7, box[2] - ow * 0.7, box[3] - ow * 0.7], outline=rc,
                   width=int(R * 0.2 - ow * 1.4))
        img.alpha_composite(ring.crop((0, 0, N, int(C))), (0, 0))
        ring_front = ring.crop((0, int(C), N, N))
    if who == "sun":
        for k in range(14):
            a = 2 * math.pi * k / 14
            L = R * (1.5 if k % 2 == 0 else 1.32)
            p = [(C + math.cos(a - 0.17) * R * 0.95, C + math.sin(a - 0.17) * R * 0.95), (C + math.cos(a) * L, C + math.sin(a) * L),
                 (C + math.cos(a + 0.17) * R * 0.95, C + math.sin(a + 0.17) * R * 0.95)]
            d.polygon(_grow(p, C, ow * 0.8), fill=INK)
            d.polygon(p, fill=(255, 168, 0))
    if who == "alien":
        for sx in (-1, 1):
            x0, y0, x1, y1 = C + sx * R * 0.35, C - R * 0.75, C + sx * R * 0.62, C - R * 1.42
            d.line([x0, y0, x1, y1], fill=INK, width=int(ow * 1.6))
            d.ellipse([x1 - R * 0.15, y1 - R * 0.15, x1 + R * 0.15, y1 + R * 0.15], fill=INK)
            d.ellipse([x1 - R * 0.15 + ow, y1 - R * 0.15 + ow, x1 + R * 0.15 - ow, y1 + R * 0.15 - ow], fill=base)
    if who == "comet":
        tail = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        td = ImageDraw.Draw(tail)
        for k, (w, a) in enumerate(((1.0, 90), (0.7, 120), (0.4, 170))):
            td.polygon([(C, C - R * w), (C + R * 1.5, C - R * 0.25 * w), (C + R * 1.5, C + R * 0.25 * w), (C, C + R * w)],
                       fill=(168, 236, 255, a))
        img.alpha_composite(tail.filter(ImageFilter.GaussianBlur(R * 0.06)))
    if who == "astronaut":
        d.rounded_rectangle([C - R * 0.12, C - R * 1.28, C + R * 0.12, C - R * 0.9], radius=int(R * 0.06), fill=INK)
        d.ellipse([C - R * 0.17, C - R * 1.42, C + R * 0.17, C - R * 1.1], fill=INK)
        d.ellipse([C - R * 0.17 + ow, C - R * 1.42 + ow, C + R * 0.17 - ow, C - R * 1.1 - ow], fill=(229, 57, 53))

    shape(d, ow, INK)
    fill = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fill)
    shape(fd, 0, shade)
    if who == "asteroid":
        fd.polygon([(x - R * 0.08, y - R * 0.1) for x, y in _grow(pts, C, -R * 0.06)], fill=base)
    else:
        fd.ellipse([C - R * 1.05, C - R * 1.07, C + R * 0.85, C + R * 0.83], fill=base)
    if who == "earth":
        for _ in range(5):
            cx, cy = C + rng.uniform(-0.9, 0.9) * R, C + rng.uniform(-0.7, 0.8) * R
            for _ in range(3):
                ox, oy = rng.uniform(-0.18, 0.18, 2) * R
                rx, ry = rng.uniform(0.12, 0.26, 2) * R
                fd.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=(76, 186, 80))
        fd.ellipse([C - R * 0.45, C - R * 1.08, C + R * 0.45, C - R * 0.8], fill=(240, 248, 255))
    if who in ("moon", "asteroid"):
        for _ in range(9 if who == "moon" else 6):
            cx, cy = C + rng.uniform(-0.8, 0.8) * R, C + rng.uniform(-0.8, 0.8) * R
            cr = rng.uniform(0.07, 0.18) * R
            fd.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=shade)
            fd.ellipse([cx - cr * 0.8, cy - cr * 0.6, cx + cr * 0.9, cy + cr * 0.9], fill=tuple(int(v * 0.9) for v in base))
    if who == "mars":
        for _ in range(5):
            cx, cy = C + rng.uniform(-0.8, 0.8) * R, C + rng.uniform(-0.6, 0.8) * R
            rx, ry = rng.uniform(0.15, 0.35) * R, rng.uniform(0.07, 0.14) * R
            fd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(186, 70, 36))
        fd.ellipse([C - R * 0.4, C - R * 1.08, C + R * 0.4, C - R * 0.82], fill=(250, 245, 240))
    if who == "saturn":
        for k in (-0.55, -0.15, 0.3, 0.7):
            fd.rectangle([C - R, C + k * R, C + R, C + k * R + R * 0.1], fill=shade)
    if who == "astronaut":
        fd.ellipse([C - R * 0.78, C - R * 0.62, C + R * 0.78, C + R * 0.58], fill=INK)
        fd.ellipse([C - R * 0.72, C - R * 0.56, C + R * 0.72, C + R * 0.52], fill=(34, 46, 92))
    hl = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(hl).ellipse([C - R * 0.62, C - R * 0.72, C - R * 0.18, C - R * 0.42], fill=(255, 255, 255, 110))
    fill.alpha_composite(hl)
    mask = Image.new("L", (N, N), 0)
    shape(ImageDraw.Draw(mask), 0, 255)
    fill.putalpha(Image.fromarray(np.minimum(np.asarray(fill.split()[3]), np.asarray(mask))))
    img.alpha_composite(fill)
    if ring_front is not None:
        img.alpha_composite(ring_front, (0, int(C)))
    return img.reduce(SS)


def face_anchor(who: str, r: float) -> tuple[float, float, float]:
    """(dx, dy, face size) relative to the character centre."""
    if who == "astronaut":
        return 0.0, -0.02 * r, 0.66 * r
    return 0.0, 0.06 * r, 0.92 * r


# ----------------------------------------------------------------- faces
def draw_face(d: ImageDraw.ImageDraw, cx: float, cy: float, fs: float, mood: str, *, t: float = 0.0,
              blink: bool = False, talk: float | None = None, gaze=(0.0, 0.0), lid=(150, 150, 150)) -> None:
    """Cartoon face in the coordinates of d. fs ~ half the face width."""
    lw = max(3, int(fs * 0.05))
    ex, ey, er = fs * 0.36, cy - fs * 0.14, fs * 0.21
    if mood in ("shock", "scared"):
        er *= 1.18
    closed = mood == "laugh" or (blink and mood not in ("cool", "love", "dizzy"))
    # ---- eyes
    if mood == "cool":
        for sx in (-1, 1):
            x = cx + sx * ex
            d.rounded_rectangle([x - er * 1.45, ey - er * 0.95, x + er * 1.45, ey + er * 0.95], radius=int(er * 0.5), fill=INK)
            d.line([x - er * 0.9, ey - er * 0.45, x - er * 0.2, ey - er * 0.45], fill=(120, 130, 160), width=lw)
        d.line([cx - ex + er * 1.4, ey - er * 0.4, cx + ex - er * 1.4, ey - er * 0.4], fill=INK, width=lw * 2)
    for sx in (-1, 1):
        x = cx + sx * ex
        if mood == "cool":
            break
        if mood == "love":
            heart(d, x, ey, er * 1.2 * (1 + 0.1 * math.sin(t * 12)), (235, 40, 70), INK, lw)
            continue
        if mood == "dizzy":
            for k in range(3):
                rr = er * (0.35 + 0.33 * k)
                a0 = (t * 500 + k * 120) % 360
                d.arc([x - rr, ey - rr, x + rr, ey + rr], a0, a0 + 250, fill=INK, width=lw)
            continue
        if closed:
            if mood == "laugh":
                d.arc([x - er, ey - er * 0.7, x + er, ey + er * 1.1], 195, 345, fill=INK, width=int(lw * 1.6))
            else:
                d.arc([x - er, ey - er * 0.6, x + er, ey + er * 0.6], 15, 165, fill=INK, width=int(lw * 1.4))
            continue
        d.ellipse([x - er, ey - er * 1.12, x + er, ey + er * 1.12], fill=WHITE, outline=INK, width=lw)
        pr = er * (0.3 if mood in ("shock", "scared") else 0.5)
        jit = 0.25 * math.sin(t * 70) if mood == "scared" else 0.0
        px = x + (gaze[0] + jit) * er * 0.42
        py = ey + gaze[1] * er * 0.42 + (er * 0.2 if mood == "sad" else 0)
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=INK)
        d.ellipse([px + pr * 0.15, py - pr * 0.65, px + pr * 0.6, py - pr * 0.2], fill=WHITE)
        if mood == "smug":
            d.chord([x - er, ey - er * 1.12, x + er, ey + er * 1.12], 180, 360, fill=lid, outline=INK, width=lw)
            d.line([x - er, ey, x + er, ey], fill=INK, width=lw)
    # ---- brows
    bw = int(lw * 1.6)
    for sx in (-1, 1):
        x = cx + sx * ex
        if mood == "angry":
            d.line([x + sx * er * 1.05, ey - er * 1.85, x - sx * er * 0.95, ey - er * 1.1], fill=INK, width=bw)
        elif mood == "sad":
            d.line([x + sx * er * 1.05, ey - er * 1.3, x - sx * er * 0.9, ey - er * 1.85], fill=INK, width=bw)
        elif mood in ("shock", "scared") or (mood == "smug" and sx == 1):
            d.arc([x - er, ey - er * 2.5, x + er, ey - er * 1.35], 200, 340, fill=INK, width=bw)
    # ---- mouth
    my, mw = cy + fs * 0.4, fs * 0.32
    if mood == "laugh":
        box = [cx - mw * 1.15, my - mw * 0.75, cx + mw * 1.15, my + mw * 1.0]
        d.chord(box, 0, 180, fill=MOUTH)
        d.ellipse([cx - mw * 0.45, my + mw * 0.42, cx + mw * 0.45, my + mw * 0.85], fill=(255, 120, 140))
        d.rectangle([cx - mw * 0.8, my + mw * 0.12, cx + mw * 0.8, my + mw * 0.3], fill=WHITE)
        d.chord(box, 0, 180, outline=INK, width=lw)
    elif talk is not None and talk > 0.12:
        h = fs * 0.17 * talk
        d.ellipse([cx - mw * 0.55, my - h, cx + mw * 0.55, my + h], fill=MOUTH, outline=INK, width=lw)
    elif mood in ("happy", "love"):
        d.arc([cx - mw, my - mw * 0.8, cx + mw, my + mw * 0.5], 20, 160, fill=INK, width=int(lw * 1.4))
    elif mood == "shock":
        d.ellipse([cx - mw * 0.34, my - mw * 0.25, cx + mw * 0.34, my + mw * 0.6], fill=MOUTH, outline=INK, width=lw)
    elif mood in ("scared", "dizzy"):
        pts = [(cx - mw * 0.8 + k * mw * 0.2, my + (mw * 0.12 if k % 2 else -mw * 0.12)) for k in range(9)]
        d.line(pts, fill=INK, width=lw, joint="curve")
    elif mood in ("angry", "sad"):
        d.arc([cx - mw * 0.75, my, cx + mw * 0.75, my + mw * 0.9], 200, 340, fill=INK, width=int(lw * 1.4))
    else:  # smug, cool: one-sided smirk
        d.arc([cx - mw * 0.4, my - mw * 0.7, cx + mw * 0.95, my + mw * 0.35], 25, 115, fill=INK, width=int(lw * 1.4))
    # ---- extras
    if mood in ("happy", "love", "laugh", "smug"):
        for sx in (-1, 1):
            x = cx + sx * fs * 0.62
            d.ellipse([x - fs * 0.15, my - fs * 0.2, x + fs * 0.15, my - fs * 0.06], fill=(255, 110, 140, 150))
    if mood == "laugh":
        for sx in (-1, 1):
            for k in range(2):
                ph = (t * 2.2 + k * 0.5) % 1
                drop(d, cx + sx * (ex + er * (1.2 + ph * 1.4)), ey + er * (ph * 2.2 - 0.3), er * 0.38, width=max(2, lw // 2))
    if mood == "sad":
        ph = (t * 1.3) % 1
        drop(d, cx - ex, ey + er * (1.4 + ph * 2.0), er * 0.38, width=max(2, lw // 2))
    if mood in ("scared", "shock"):
        drop(d, cx + fs * 0.92, cy - fs * 0.62 + 6 * math.sin(t * 6), fs * 0.13, width=max(2, lw // 2))
    if mood == "angry":
        x, y, s = cx + fs * 0.78, cy - fs * 0.85, fs * 0.13
        for a in (45, 135, 225, 315):
            ra = math.radians(a)
            ox, oy = math.cos(ra) * s, math.sin(ra) * s
            d.arc([x + ox - s, y + oy - s, x + ox + s, y + oy + s], a + 90, a + 270, fill=(229, 40, 40), width=lw)


def is_blink(t: float, seed: int) -> bool:
    return (t + seed * 0.37) % 2.7 < 0.11


def character(who: str, r: int, mood: str, t: float, *, talk: float | None = None, gaze=(0.0, 0.0),
              seed: int = 0) -> Image.Image:
    body = body_sprite(who, int(r), seed).copy()
    S = body.width
    layer = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    dx, dy, fs = face_anchor(who, r)
    lid = hex_rgb(WHO.get(who, WHO["emoji"])[1])
    draw_face(ImageDraw.Draw(layer), (S / 2 + dx) * SS, (S / 2 + dy) * SS, fs * SS, mood, t=t,
              blink=is_blink(t, seed), talk=talk, gaze=gaze, lid=lid)
    body.alpha_composite(layer.reduce(SS))
    return body


def photo_face(frame: Image.Image, spec: dict, t: float, talk: float | None) -> None:
    """Googly cartoon face drawn straight onto a photo/video frame (visual.face)."""
    W, H = frame.size
    fs = float(spec.get("size", 0.22)) * W
    cx, cy = float(spec.get("x", 0.5)) * W, float(spec.get("y", 0.5)) * H
    L = int(fs * 2.8)
    layer = Image.new("RGBA", (L * SS, L * SS), (0, 0, 0, 0))
    mood = spec.get("mood", "shock")
    if mood not in MOODS:
        mood = "shock"
    draw_face(ImageDraw.Draw(layer), L * SS / 2, L * SS / 2, fs * SS, mood, t=t, blink=is_blink(t, 3),
              talk=talk if spec.get("talk", True) else None, lid=(120, 120, 120))
    paste_center(frame, layer.reduce(SS), cx, cy)


def talk_level(words, t: float) -> float:
    """Mouth openness 0..1 from the scene's word timings (falls back to a steady flap)."""
    if words:
        if not any(w.start - 0.03 <= t <= w.end + 0.03 for w in words):
            return 0.0
    return 0.4 + 0.6 * abs(math.sin(t * 17))


# ----------------------------------------------------------------- bubbles, bursts, stickers
def bubble(text: str, fspec: dict, max_w: int, tail_x: float = 0.5) -> Image.Image:
    txt = render_rich(text, fspec, 66, max_w - 70, max_lines=2, fill=INK, accent=(229, 57, 53), stroke=0, shadow=False)
    pad = 22
    w, h = txt.width + pad, txt.height + pad // 2
    th = 46
    img = Image.new("RGBA", (w + 16, h + th + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bx = 8 + clamp(tail_x, 0.2, 0.8) * w
    tail = [(bx - 26, h), (bx + 26, h), (bx + (18 if tail_x >= 0.5 else -18), h + th)]
    d.polygon(_grow(tail, 0, 0), fill=INK)
    d.polygon([(bx - 34, h - 4), (bx + 34, h - 4), (tail[2][0], h + th + 9)], fill=INK)
    d.rounded_rectangle([8, 8, 8 + w, 8 + h], radius=40, fill=WHITE, outline=INK, width=7)
    d.polygon([(bx - 26, h + 1), (bx + 26, h + 1), (tail[2][0], h + th - 2)], fill=WHITE)
    img.alpha_composite(txt, (8 + pad // 2, 8 + pad // 4))
    return img


@lru_cache(maxsize=16)
def _burst(text: str, size: int, ffile: str, fvar: str | None) -> Image.Image:
    rng = np.random.default_rng(len(text) * 7 + size)
    S = int(size * 2.4)
    C = S / 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    n = 18
    for k, (ro, ri, col) in enumerate(((1.0, 0.66, (229, 57, 53)), (0.86, 0.56, (255, 212, 0)))):
        pts = []
        for j in range(n * 2):
            a = math.pi * j / n
            rr = (ro if j % 2 == 0 else ri) * size * (1 + (rng.uniform(-0.08, 0.12) if j % 2 == 0 else 0))
            pts.append((C + math.cos(a) * rr, C + math.sin(a) * rr))
        if k == 0:
            d.polygon(_grow(pts, C, 10), fill=INK)
        d.polygon(pts, fill=col)
    txt = render_rich(text, {"file": ffile, "variation": fvar}, int(size * 0.5), int(size * 1.45), max_lines=1,
                      fill=(229, 57, 53), accent=(229, 57, 53), stroke=9, stroke_fill=WHITE, shadow=False)
    img.alpha_composite(txt, (int(C - txt.width / 2), int(C - txt.height / 2)))
    return img.rotate(-8, resample=Image.BICUBIC, expand=False)


def burst(text: str, size: int, fspec: dict) -> Image.Image:
    return _burst(text, size, fspec["file"], fspec.get("variation"))


def action_lines(frame: Image.Image, cx: float, cy: float, t: float, color, alpha: int = 50, n: int = 22) -> None:
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    L = 2400
    for k in range(n):
        a0 = 2 * math.pi * k / n + t * 0.35
        a1 = a0 + math.pi / n * 0.7
        d.polygon([(cx, cy), (cx + math.cos(a0) * L, cy + math.sin(a0) * L), (cx + math.cos(a1) * L, cy + math.sin(a1) * L)],
                  fill=tuple(color) + (alpha,))
    frame.alpha_composite(layer)


def _skull(size: int) -> Image.Image:
    N = size * 2 * SS
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s, c = size * SS, N / 2
    lw = int(s * 0.07)
    d.ellipse([c - s * 0.8 - lw, c - s * 0.9 - lw, c + s * 0.8 + lw, c + s * 0.55 + lw], fill=INK)
    d.rounded_rectangle([c - s * 0.5 - lw, c + s * 0.1, c + s * 0.5 + lw, c + s * 0.85 + lw], radius=int(s * 0.15), fill=INK)
    d.ellipse([c - s * 0.8, c - s * 0.9, c + s * 0.8, c + s * 0.55], fill=(245, 245, 240))
    d.rounded_rectangle([c - s * 0.5, c + s * 0.1, c + s * 0.5, c + s * 0.85], radius=int(s * 0.13), fill=(245, 245, 240))
    for sx in (-1, 1):
        d.ellipse([c + sx * s * 0.36 - s * 0.24, c - s * 0.35, c + sx * s * 0.36 + s * 0.24, c + s * 0.05], fill=INK)
    d.polygon([(c, c + s * 0.12), (c - s * 0.11, c + s * 0.32), (c + s * 0.11, c + s * 0.32)], fill=INK)
    for k in (-1, 0, 1):
        d.line([c + k * s * 0.17, c + s * 0.5, c + k * s * 0.17, c + s * 0.85], fill=INK, width=lw)
    return img.reduce(SS)


def _fire(size: int) -> Image.Image:
    N = size * 2 * SS
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s, c = size * SS, N / 2
    for k, (col, g) in enumerate(((INK, 1.08), ((229, 57, 53), 1.0), ((255, 150, 0), 0.72), ((255, 225, 60), 0.45))):
        sc = s * g
        pts = [(c, c - sc * 1.0), (c + sc * 0.35, c - sc * 0.35), (c + sc * 0.55, c - sc * 0.6), (c + sc * 0.7, c + sc * 0.2),
               (c + sc * 0.5, c + sc * 0.7), (c, c + sc * 0.85), (c - sc * 0.5, c + sc * 0.7), (c - sc * 0.7, c + sc * 0.2),
               (c - sc * 0.45, c - sc * 0.45), (c - sc * 0.2, c - sc * 0.2)]
        pts = [(x, y + (s - sc) * 0.55) for x, y in pts]
        d.polygon(pts, fill=col)
    return img.reduce(SS)


def _eyes(size: int) -> Image.Image:
    N = size * 2 * SS
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s, c = size * SS, N / 2
    lw = int(s * 0.07)
    for sx in (-1, 1):
        x = c + sx * s * 0.42
        d.ellipse([x - s * 0.38, c - s * 0.55, x + s * 0.38, c + s * 0.55], fill=WHITE, outline=INK, width=lw)
        d.ellipse([x - s * 0.36, c - s * 0.12, x - s * 0.02, c + s * 0.22], fill=INK)
    return img.reduce(SS)


def sticker_image(kind: str, text: str | None, fspec_ui: dict, size: int = 120) -> Image.Image:
    """Reaction sticker with a white die-cut border, optional caption pill under it."""
    if kind == "skull":
        art = _skull(size)
    elif kind == "fire":
        art = _fire(size)
    elif kind == "eyes":
        art = _eyes(size)
    else:
        art = character("emoji", size, kind if kind in MOODS else "laugh", 0.35, seed=5)
    if text:
        from .common import pill

        lab = pill(str(text).upper(), fspec_ui, 48, (229, 57, 53, 255), (255, 255, 255, 255), 30, 14)
        bbox = art.getbbox() or (0, 0, art.width, art.height)
        art = art.crop(bbox)
        out = Image.new("RGBA", (max(art.width, lab.width) + 20, art.height + lab.height - 6), (0, 0, 0, 0))
        out.alpha_composite(art, ((out.width - art.width) // 2, 0))
        out.alpha_composite(lab, ((out.width - lab.width) // 2, art.height - 6))
        art = out
    pad = 24
    canvas = Image.new("RGBA", (art.width + pad * 2, art.height + pad * 2), (0, 0, 0, 0))
    canvas.alpha_composite(art, (pad, pad))
    a = canvas.split()[3].point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.GaussianBlur(1.5))
    border = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    border.putalpha(a)
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow.putalpha(a.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.55)))
    shadow.alpha_composite(border)
    shadow.alpha_composite(canvas)
    return shadow


def sticker_spec(scene: dict) -> dict | None:
    st = scene.get("sticker")
    if not st:
        return None
    if isinstance(st, str):
        st = {"kind": st}
    out = {"kind": st.get("kind", "laugh"), "text": st.get("text"), "at": float(st.get("at", 0.35)),
           "x": float(st.get("x", 0.76)), "y": float(st.get("y", 0.51)), "sfx": st.get("sfx", "pop")}
    return out


def scene_events(scene: dict, dur: float) -> list[tuple[float, str]]:
    """Extra sound effects inside a scene: (seconds from scene start, sfx kind)."""
    ev = []
    st = sticker_spec(scene)
    if st and st["sfx"] not in (None, "none"):
        ev.append((st["at"] * dur, st["sfx"]))
    if scene.get("timer"):  # clock ticks under the countdown ring
        for k in range(int(float(scene["timer"]))):
            ev.append((k + 0.0, "tick"))
    vis = scene.get("visual") or {}
    if vis.get("backend") == "skit":
        from .skits import skit_events

        ev += skit_events(vis.get("skit") or {}, dur)
    if vis.get("backend") == "cartoon":
        cs = vis.get("cartoon") or {}
        kind = cs.get("type")
        if kind == "boom":
            ti = boom_time(dur)
            ev.append((ti, "boom"))
            if cs.get("debris"):
                ev.append((ti + 0.12, "whistle"))
        elif kind == "reaction":
            ev.append((0.02, "boing"))
        elif kind == "chase":
            ev.append((0.05, "whistle_up"))
    return ev


def boom_time(dur: float) -> float:
    return min(1.0, dur * 0.36)


# ----------------------------------------------------------------- backend
class CartoonBackend(VisualBackend):
    name = "cartoon"

    def frames(self, ctx: SceneCtx) -> Iterator[Image.Image]:
        spec = (ctx.scene.get("visual") or {}).get("cartoon") or {}
        kind = spec.get("type", "reaction")
        pal = ctx.cfg["visuals"]["palette"]
        self.fd = ctx.cfg["fonts"]["display"]
        self.accent = hex_rgb(pal["accent"])
        self.accent2 = hex_rgb(pal["accent2"])
        self.words = getattr(ctx, "words", None)
        self._bubbles: dict = {}
        from .looks import cartoon_bg, cartoon_bg_kind

        self.bgkind = cartoon_bg_kind(spec, ctx.seed, ctx.index)
        photo = None
        if self.bgkind == "photo":
            from .skits import photo_for

            photo = photo_for(ctx.scene.get("visual") or {})
        bg = cartoon_bg(self.bgkind, ctx.w, ctx.h, ctx.seed, pal, photo)
        draw = {"talk": self._talk, "chase": self._chase, "boom": self._boom, "reaction": self._reaction}.get(kind, self._reaction)
        for i in range(ctx.n_frames):
            p = i / max(1, ctx.n_frames - 1)
            off = int(150 * p)
            frame = bg.crop((0, off, ctx.w, off + ctx.h)).convert("RGBA")
            draw(ctx, spec, frame, i / ctx.fps, p)
            yield frame.convert("RGB")

    # helpers
    def _put(self, frame, c: dict, x, y, r, t, *, talk=None, gaze=(0, 0), s=1.0, angle=0.0, mood=None, seed=0):
        who = c.get("who", "emoji")
        img = character(who, int(r), mood or c.get("mood", "happy"), t, talk=talk, gaze=gaze, seed=seed)
        if abs(s - 1) > 0.01:
            img = scaled(img, max(0.05, s))
        if abs(angle) > 0.3:
            img = img.rotate(angle, resample=Image.BICUBIC, expand=True)
        paste_center(frame, img, x, y)

    def _bubble(self, frame, text, x, y_bottom, t_in, t, tail_x=0.5, max_w=None):
        if not text or t < t_in:
            return
        W = frame.width
        key = (text, tail_x, max_w)
        if key not in self._bubbles:
            self._bubbles[key] = bubble(text, self.fd, int(max_w or W * 0.8), tail_x)
        b = self._bubbles[key]
        s = 0.4 + 0.6 * ease_out_back((t - t_in) / 0.28)
        img = scaled(b, s)
        cx = min(max(x, img.width / 2 + 16), W - img.width / 2 - 16)
        cy = max(y_bottom - img.height / 2, 300 + img.height / 2)
        paste_center(frame, img, cx, cy)

    def _mood(self, c: dict, t: float, dur: float) -> str:
        m = c.get("mood", "happy")
        if c.get("then") and t > dur * 0.5:
            m = c["then"]
        return m if m in MOODS else "happy"

    # scenes
    def _talk(self, ctx, spec, frame, t, p):
        W, H, dur = ctx.w, ctx.h, ctx.duration
        cast = (spec.get("cast") or [{"who": spec.get("who", "earth"), "mood": spec.get("mood", "happy"),
                                      "say": spec.get("say")}])[:2]
        n = len(cast)
        if n == 1:
            pos, r = [(W / 2, H * 0.44)], 285
        else:
            pos, r = [(W * 0.27, H * 0.445), (W * 0.73, H * 0.425)], 205
        speakers = [k for k, c in enumerate(cast) if c.get("say")] or [0]
        slot = dur / len(speakers)
        cur = speakers[min(len(speakers) - 1, int(t / max(slot, 0.01)))]
        for k, c in enumerate(cast):
            x, y = pos[k]
            s = ease_out_back((t - k * 0.12) / 0.35)
            if s <= 0.02:
                continue
            mood = self._mood(c, t, dur)
            y += math.sin(t * 4.2 + k * 1.7) * r * 0.05
            if mood == "laugh":
                y -= abs(math.sin(t * 11)) * r * 0.12
            if mood == "scared":
                x += math.sin(t * 60) * 5
            gaze = ((1 if k == 0 else -1) * 0.8, 0.1) if n == 2 else (0.0, 0.0)
            talk = talk_level(self.words, t) if k == cur else None
            self._put(frame, c, x, y, r, t, talk=talk, gaze=gaze, s=s, angle=math.sin(t * 3 + k) * 3, mood=mood,
                      seed=ctx.seed + k)
        for j, k in enumerate(speakers):
            c = cast[k]
            x, y = pos[k]
            bw = W * (0.8 if n == 1 else 0.5)
            tail = 0.5 if n == 1 else (0.3 if k == 0 else 0.7)
            self._bubble(frame, c.get("say"), x, y - r * 1.12, j * slot + 0.1, t, tail, bw)

    def _chase(self, ctx, spec, frame, t, p):
        W, H, dur = ctx.w, ctx.h, ctx.duration
        a, b = spec.get("a", {"who": "asteroid", "mood": "love"}), spec.get("b", {"who": "earth", "mood": "scared"})
        cx, cy, rx, ry = W / 2, H * 0.43, W * 0.30, H * 0.07
        r = 180
        th_b = -math.pi * 0.15 + t * 2.3
        th_a = th_b - 1.6
        items = []
        for c, th, k in ((a, th_a, 0), (b, th_b, 1)):
            depth = math.sin(th)
            x, y = cx + math.cos(th) * rx, cy + depth * ry
            y -= abs(math.sin(t * 9 + k)) * 38
            items.append((depth, c, x, y, 1 + 0.14 * depth, th, k))
        for depth, c, x, y, s, th, k in sorted(items, key=lambda v: v[0]):
            vx = -math.sin(th)  # direction of travel along the loop
            d = ImageDraw.Draw(frame)
            for j in range(3):
                lx = x - vx * (r * s * 1.1 + 20 + j * 4)
                ly = y - r * s * 0.35 + j * r * s * 0.35
                d.line([lx, ly, lx - vx * (60 + 25 * (j % 2)), ly], fill=(255, 255, 255, 170), width=8)
            self._put(frame, c, x, y, r, t, s=s, gaze=(vx * 0.9, 0), mood=self._mood(c, t, dur), seed=ctx.seed + k,
                      angle=-vx * 8)
            if c.get("mood") == "love":
                for j in range(4):
                    ph = (t * 0.9 + j / 4) % 1
                    hx = x + math.sin(j * 2.1 + t * 3) * 50
                    hy = y - r * s - ph * 170
                    hl = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
                    heart(ImageDraw.Draw(hl), 45, 42, 26 * (1 - ph * 0.4), (235, 40, 70), INK, 4)
                    paste_center(frame, hl, hx, hy, alpha=1 - ph)
        half = dur * 0.5
        say_a, say_b = a.get("say"), b.get("say")
        if say_a and t < (half if say_b else dur):
            self._bubble(frame, say_a, W * 0.5, H * 0.33, 0.1, t, 0.5, W * 0.8)
        if say_b and t >= (half if say_a else 0):
            self._bubble(frame, say_b, W * 0.5, H * 0.33, half if say_a else 0.1, t, 0.5, W * 0.8)

    def _boom(self, ctx, spec, frame, t, p):
        W, H, dur = ctx.w, ctx.h, ctx.duration
        a, b = spec.get("a", {"who": "asteroid", "mood": "angry"}), spec.get("b", {"who": "moon", "mood": "happy"})
        ti = boom_time(dur)
        bx, by, rb, ra = W / 2, H * 0.45, 255, 120
        ang = math.radians(-50)
        hx, hy = bx + math.cos(ang) * rb * 0.95, by + math.sin(ang) * rb * 0.95
        shake = 0.0
        if t >= ti:
            shake = 24 * math.sin(t * 90) * clamp(1 - (t - ti) / 0.5)
        if t < ti:
            action_lines(frame, hx, hy, t, (255, 255, 255), 22)
        bmood = b.get("mood", "happy") if t < ti else (b.get("then") or "dizzy")
        if t < ti and bmood == "happy" and t > ti - 0.45:
            bmood = "shock"  # sees it coming
        sq = 1.0 if t < ti else 1 - 0.12 * math.sin(clamp((t - ti) / 0.35) * math.pi)
        self._put(frame, b, bx + shake, by, rb, t, s=sq, gaze=(0.8, -0.7) if t < ti else (0, 0), mood=bmood,
                  seed=ctx.seed + 1)
        if t < ti:
            e = clamp(t / ti) ** 2
            sx, sy = W * 1.15, H * 0.13
            ex, ey = hx + math.cos(ang) * ra * 0.7, hy + math.sin(ang) * ra * 0.7
            x, y = sx + (ex - sx) * e, sy + (ey - sy) * e
            d = ImageDraw.Draw(frame)
            for j in range(4):
                off = (j - 1.5) * ra * 0.35
                d.line([x + 40, y + off, x + 40 + 180 + j * 20, y + off - (120 + j * 14)], fill=(255, 200, 80, 200), width=10)
            self._put(frame, a, x, y, ra, t, mood=a.get("mood", "angry"), gaze=(-0.8, 0.7), angle=t * 260,
                      seed=ctx.seed + 2)
        else:
            k = t - ti
            for j in range(9):  # rock chunks
                aa = math.radians(-160 + j * 37)
                v = 520 + (j * 97) % 260
                px = hx + math.cos(aa) * v * k
                py = hy + math.sin(aa) * v * k + 900 * k * k
                rr = 12 + (j * 7) % 14
                if k < 1.2:
                    ImageDraw.Draw(frame).ellipse([px - rr, py - rr, px + rr, py + rr], fill=(150, 130, 110, 255),
                                                  outline=INK, width=4)
            deb = spec.get("debris")
            if deb:
                e = ease_out_cubic(k / 1.0)
                tx, ty = W * 0.2, H * 0.27
                x, y = hx + (tx - hx) * e, hy + (ty - hy) * e
                self._put(frame, deb, x, y, 92, t, mood=deb.get("mood", "shock"), angle=(1 - e) * 540,
                          seed=ctx.seed + 3, talk=talk_level(None, t) if k > 0.9 and deb.get("say") else None)
                if deb.get("say"):
                    self._bubble(frame, deb["say"], x + 120, y - 110, ti + 0.85, t, 0.2, W * 0.55)
            if k < 1.25:
                s = ease_out_back(k / 0.22) * (1 + 0.04 * math.sin(t * 22)) * (1 - ease_out_cubic((k - 1.0) / 0.25) if k > 1.0 else 1)
                if s > 0.03:
                    paste_center(frame, scaled(burst(spec.get("text", "DHISHOOM!"), 230, self.fd), s), W / 2 + shake,
                                 H * 0.3)
            if k < 0.16:
                fl = Image.new("RGBA", frame.size, (255, 255, 255, int(200 * (1 - k / 0.16))))
                frame.alpha_composite(fl)

    def _reaction(self, ctx, spec, frame, t, p):
        W, H, dur = ctx.w, ctx.h, ctx.duration
        c = {"who": spec.get("who", "emoji"), "mood": spec.get("mood", "shock"), "then": spec.get("then")}
        x, y, r = W / 2, H * 0.44, 300
        if self.bgkind in ("rays", "stars"):
            action_lines(frame, x, y, t, self.accent, 40)
        elif self.bgkind in ("comic", "diagonal"):
            action_lines(frame, x, y, t, (255, 255, 255), 45)
        mood = self._mood(c, t, dur)
        s = ease_out_back(t / 0.3)
        ang = 0.0
        if mood == "laugh":
            y -= abs(math.sin(t * 11)) * 30
            ang = math.sin(t * 9) * 5
        elif mood in ("shock", "scared"):
            s *= 1 + 0.06 * clamp((t - 0.3) / 0.2)
            x += math.sin(t * 70) * 6 if mood == "scared" else 0
        talk = talk_level(self.words, t) if spec.get("talk") else None
        self._put(frame, c, x, y, r, t, s=s, angle=ang, mood=mood, talk=talk, seed=ctx.seed)
        if spec.get("say"):
            self._bubble(frame, spec["say"], x, y - r * 1.12, 0.25, t, 0.5, W * 0.8)
        elif spec.get("text"):
            k = ease_out_back((t - 0.15) / 0.3)
            if k > 0.02:
                img = render_rich(str(spec["text"]), self.fd, 160, int(W * 0.85), max_lines=1, fill=self.accent,
                                  accent=self.accent, stroke=11, stroke_fill=INK)
                img = img.rotate(6, resample=Image.BICUBIC, expand=True)
                paste_center(frame, scaled(img, k * (1 + 0.03 * math.sin(t * 8))), W / 2, H * 0.245)
