"""Claude-made animated scenes (no footage needed). Set  visual.backend = "anim"  and  visual.anim = {...}:

  {"type": "compare", "a": {"label": "EARTH", "size": 1, "look": "planet"},
                      "b": {"label": "SOORAJ", "size": 109, "look": "sun"}}
      Zoom-out reveal: starts on A, pulls back until B's true size shows. look: planet|sun|moon|ring_planet|
      black_hole|circle. size is relative (diameter). Optional "color": "#E53935" per body.

  {"type": "counter", "value": 1300000, "label": "EARTHS ANDAR", "prefix": "", "suffix": ""}
      Huge number racing up from 0, Indian digit grouping (13,00,000), with a filling bar.

  {"type": "bars", "title": "SPEED (KM/H)", "log": true,
   "items": [{"label": "BIKE", "value": 100}, {"label": "BULLET TRAIN", "value": 320}, {"label": "ISS", "value": 28000}]}
      Race of up to 4 bars growing one after another; the last one usually wins by a mile.

Draws only in the middle band (about 24%-58% of the height), clear of captions. Leave on_screen_text null.
"""
from __future__ import annotations

import math
from typing import Iterator

from PIL import Image, ImageDraw, ImageFilter

from ..config import hex_rgb
from .base import SceneCtx, VisualBackend
from .common import clamp, decor_sprite, ease_in_out, ease_out_back, ease_out_cubic, font, space_background

LOOK_COLORS = {"sun": "#FFB300", "planet": "#4FC3F7", "moon": "#B0BEC5", "ring_planet": "#E0B26B",
               "black_hole": "#7E57C2", "circle": "#FFD400"}


def indian(n: float, decimals: int = 0) -> str:
    """13,00,000 style grouping."""
    neg = n < 0
    n = abs(n)
    whole = int(n)
    frac = f"{n - whole:.{decimals}f}"[1:] if decimals else ""
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if neg else "") + s + frac


def _text(d: ImageDraw.ImageDraw, xy, text: str, f, fill=(255, 255, 255), anchor="mm", stroke=7):
    d.text(xy, text, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


def _fit_font(spec: dict, text: str, max_w: int, start: int, min_size: int = 60):
    size = start
    while size > min_size:
        f = font(spec, size)
        l, _, r, _ = f.getbbox(text)
        if r - l <= max_w:
            return f
        size = int(size * 0.92)
    return font(spec, min_size)


class AnimBackend(VisualBackend):
    name = "anim"

    def frames(self, ctx: SceneCtx) -> Iterator[Image.Image]:
        spec = (ctx.scene.get("visual") or {}).get("anim") or {}
        kind = spec.get("type", "counter")
        self.pal = ctx.cfg["visuals"]["palette"]
        self.fd = ctx.cfg["fonts"]["display"]
        self.accent = hex_rgb(self.pal["accent"])
        self.accent2 = hex_rgb(self.pal["accent2"])
        self.bg = space_background(ctx.w, ctx.h, self.pal, ctx.seed, 300)
        draw = {"compare": self._compare, "counter": self._counter, "bars": self._bars}.get(kind, self._counter)
        for i in range(ctx.n_frames):
            p = i / max(1, ctx.n_frames - 1)
            off = int(300 * p * 0.5)
            frame = self.bg.crop((0, off, ctx.w, off + ctx.h)).convert("RGBA")
            draw(ctx, spec, frame, i / ctx.fps, p)
            yield frame.convert("RGB")

    # ------------------------------------------------------------ compare
    def _body(self, look: str, r: int, seed: int, color: str | None = None) -> Image.Image:
        key = (look, r, color)
        cache = self.__dict__.setdefault("_bodies", {})
        if key not in cache:
            if look == "circle" or look not in LOOK_COLORS:
                img = Image.new("RGBA", (2 * r + 4, 2 * r + 4), (0, 0, 0, 0))
                ImageDraw.Draw(img).ellipse([2, 2, 2 * r + 2, 2 * r + 2], fill=hex_rgb(color or LOOK_COLORS["circle"]) + (255,))
            else:
                c = color or LOOK_COLORS[look]
                img = decor_sprite(look, r, seed, c, self.pal["accent2"])
            cache[key] = img
        return cache[key]

    def _draw_body(self, frame: Image.Image, look: str, cx: float, cy: float, r: float, seed: int,
                   color: str | None = None) -> None:
        W, H = frame.size
        if r < 2.5:
            ImageDraw.Draw(frame).ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(255, 255, 255, 255))
            return
        if cx + r < 0 or cx - r > W or cy + r < 0 or cy - r > H:
            return
        if r > 700:  # too big for a sprite: exact disc from a distance mask (works at any radius)
            import numpy as np

            col = hex_rgb(color or LOOK_COLORS.get(look, "#FFD400"))
            q = 4
            ys, xs = np.mgrid[0:H:q, 0:W:q].astype(np.float64)
            dist = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2) - r
            core = np.clip(0.5 - dist / q, 0, 1)
            rim = np.clip(1 - np.abs(dist) / 40, 0, 1) * 0.5
            alpha = np.clip(np.maximum(core, rim) * 255, 0, 255).astype(np.uint8)
            mask = Image.fromarray(alpha, "L").resize((W, H), Image.BILINEAR)
            layer = Image.new("RGBA", (W, H), col + (255,))
            layer.putalpha(mask)
            frame.alpha_composite(layer)
            return
        base = self._body(look, 360, seed, color)
        size = max(4, int(base.width * r / 360))
        sp = base.resize((size, size), Image.BILINEAR)
        frame.alpha_composite(sp, (int(cx - size / 2), int(cy - size / 2)))

    def _compare(self, ctx, spec, frame, t, p):
        W, H = ctx.w, ctx.h
        a, b = spec.get("a", {}), spec.get("b", {})
        ra, rb = float(a.get("size", 1)), float(b.get("size", 10))
        small, big = (a, b) if ra <= rb else (b, a)
        rs, rl = min(ra, rb), max(ra, rb)
        # world: big body centred at origin, small body touching it on the upper left
        ang = math.radians(215)
        sx, sy = math.cos(ang) * (rl + rs * 1.6), math.sin(ang) * (rl + rs * 1.6)
        k0 = 0.20 * W / rs                    # start: small body fills ~40% of the width
        k1 = 0.40 * W / rl                    # end: big body is ~80% of the width
        e = ease_in_out(clamp((p - 0.18) / 0.62))
        k = math.exp(math.log(k0) * (1 - e) + math.log(k1) * e)
        cx0, cy0 = W / 2, H * 0.44
        # the small body glides on screen from the centre to its final spot beside the big one;
        # the big body hangs off its edge, so it only fills the screen once it is fully revealed
        end_ax, end_ay = cx0 + sx * k1, cy0 + sy * k1
        ax, ay = cx0 + (end_ax - cx0) * e, cy0 + (end_ay - cy0) * e
        bx, by = ax - sx * k, ay - sy * k
        self._draw_body(frame, big.get("look", "sun"), bx, by, rl * k, ctx.seed, big.get("color"))
        self._draw_body(frame, small.get("look", "planet"), ax, ay, rs * k, ctx.seed + 7, small.get("color"))
        d = ImageDraw.Draw(frame)
        f = font(self.fd, 84)
        pop = ease_out_back(t / 0.4)
        if pop > 0.05:
            lab_y = min(ay + max(rs * k, 6) + 70, H * 0.56)
            _text(d, (ax, lab_y), str(small.get("label", "")), f, fill=(255, 255, 255))
        if e > 0.75:
            ratio = rl / rs
            big_txt = f"{big.get('label', '')}  =  {indian(ratio) if ratio >= 10 else f'{ratio:.1f}'}x"
            fb = _fit_font(self.fd, big_txt, int(W * 0.9), 110)
            _text(d, (W / 2, H * 0.25), big_txt, fb, fill=self.accent, stroke=9)

    # ------------------------------------------------------------ counter
    def _counter(self, ctx, spec, frame, t, p):
        W, H = ctx.w, ctx.h
        value = float(spec.get("value", 100))
        dec = int(spec.get("decimals", 0))
        e = ease_out_cubic(clamp(p / 0.7))
        txt = f"{spec.get('prefix', '')}{indian(value * e, dec)}{spec.get('suffix', '')}"
        final = f"{spec.get('prefix', '')}{indian(value, dec)}{spec.get('suffix', '')}"
        f = _fit_font(self.fd, final, int(W * 0.88), 260)
        d = ImageDraw.Draw(frame)
        glow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).text((W / 2, H * 0.40), txt, font=f, anchor="mm", fill=self.accent + (200,))
        frame.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
        punch = 1.0 + (0.06 * (1 - clamp((p - 0.7) / 0.15)) if p >= 0.7 else 0)
        fp = font(self.fd, int(f.size * punch))
        _text(d, (W / 2, H * 0.40), txt, fp, fill=self.accent, stroke=10)
        if spec.get("label"):
            _text(d, (W / 2, H * 0.40 + f.size * 0.75), str(spec["label"]), font(self.fd, 96))
        # filling bar
        x0, x1, y = W * 0.12, W * 0.88, H * 0.53
        d.rounded_rectangle([x0, y - 16, x1, y + 16], radius=16, fill=(255, 255, 255, 60))
        d.rounded_rectangle([x0, y - 16, x0 + (x1 - x0) * max(0.04, e), y + 16], radius=16, fill=self.accent2 + (255,))

    # ------------------------------------------------------------ bars
    def _bars(self, ctx, spec, frame, t, p):
        W, H = ctx.w, ctx.h
        items = (spec.get("items") or [])[:4]
        if not items:
            return
        use_log = bool(spec.get("log", max(i["value"] for i in items) / max(1e-9, min(i["value"] for i in items)) > 50))
        vmax = max(float(i["value"]) for i in items)
        scale = (lambda v: math.log10(max(v, 1)) / math.log10(max(vmax, 10))) if use_log else (lambda v: v / vmax)
        d = ImageDraw.Draw(frame)
        if spec.get("title"):
            _text(d, (W / 2, H * 0.25), str(spec["title"]), _fit_font(self.fd, str(spec["title"]), int(W * 0.9), 96))
        fl, fv = font(self.fd, 62), font(self.fd, 58)
        x0, x1 = W * 0.08, W * 0.92
        top, row = H * 0.31, H * 0.065
        n = len(items)
        for j, it in enumerate(items):
            start = 0.08 + j * (0.62 / n)
            g = ease_out_cubic(clamp((p - start) / (0.55 / n + 0.12)))
            if g <= 0:
                continue
            y = top + j * row * 1.12
            length = (x1 - x0) * max(0.03, scale(float(it["value"]))) * g
            col = self.accent if j == n - 1 else self.accent2
            _text(d, (x0, y), str(it.get("label", "")), fl, anchor="lm", stroke=6)
            yb = y + row * 0.48
            d.rounded_rectangle([x0, yb - 30, x0 + length, yb + 30], radius=30, fill=col + (255,))
            val = indian(float(it["value"]) * g)
            unit = spec.get("unit", "")
            label = f"{val}{(' ' + unit) if unit else ''}"
            lw = d.textlength(label, font=fv)
            if x0 + length + 18 + lw <= x1:
                _text(d, (x0 + length + 18, yb), label, fv, anchor="lm", fill=(255, 255, 255), stroke=6)
            else:  # long bar: write the value inside its end
                _text(d, (x0 + length - 22, yb), label, font(self.fd, 46), anchor="rm", fill=(10, 10, 16), stroke=0)
