"""Photo looks (per scene `visual.look`) and scene transitions (per scene `transition`).

Looks restyle a photo/video background so reels don't all look like the same slideshow:
  tv        old CRT TV: rounded screen, scanlines, REC dot, slight colour bleed
  comic     posterized colours + halftone dots + thick ink border (comic panel)
  phone     the picture inside a phone frame held in front of a blurred copy (screen recording look)
  film      warm grade, grain, light leak, vertical scratches
  duotone   two-colour poster (accent purple/yellow), strong contrast
  cam       security/body cam: green-grey, timestamp, REC, fisheye-ish vignette
Transitions (applied to the first frames of a scene):
  whip (fast blurred slide), zoom (zoom-blur punch), flash (white flash), glitch (RGB split + slices),
  slide_up (new scene pushes the old one up), cut (plain cut). Default rotates per scene.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

LOOKS = {"tv", "comic", "phone", "film", "duotone", "cam"}
TRANSITIONS = {"whip", "zoom", "flash", "glitch", "slide_up", "cut"}
_ROTATE = ("whip", "zoom", "glitch", "slide_up", "flash", "whip", "cut", "zoom")
TRANS_FRAMES = 7


def transition_for(scene: dict, idx: int, seed: int) -> str:
    t = scene.get("transition")
    if t in TRANSITIONS:
        return t
    return _ROTATE[(idx * 3 + seed) % len(_ROTATE)]


def _hblur(img: Image.Image, k: int) -> Image.Image:
    if k <= 1:
        return img
    W, H = img.size
    return img.resize((max(1, W // k), H), Image.BILINEAR).resize((W, H), Image.BILINEAR)


def apply_transition(kind: str, new: Image.Image, prev: Image.Image | None, i: int) -> Image.Image:
    """i = frame index inside the new scene (0..TRANS_FRAMES-1)."""
    if kind == "cut" or i >= TRANS_FRAMES:
        return new
    W, H = new.size
    p = (i + 1) / TRANS_FRAMES
    e = 1 - (1 - p) ** 3
    if kind == "whip" and prev is not None:
        off = int(W * e)
        out = Image.new("RGB", (W, H))
        out.paste(prev, (-off, 0))
        out.paste(new, (W - off, 0))
        return _hblur(out, int(18 * (1 - p)) + 1)
    if kind == "slide_up" and prev is not None:
        off = int(H * e)
        out = Image.new("RGB", (W, H))
        out.paste(prev, (0, -off))
        out.paste(new, (0, H - off))
        return out
    if kind == "zoom":
        k = 1 + 0.35 * (1 - e)
        cw, ch = W / k, H / k
        z = new.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        if p < 0.8:
            small = z.resize((W // 6, H // 6), Image.BILINEAR).resize((W, H), Image.BILINEAR)
            z = Image.blend(z, small, 0.5 * (1 - p))
        return z
    if kind == "flash":
        return Image.blend(new, Image.new("RGB", (W, H), (255, 255, 255)), 0.85 * (1 - p))
    if kind == "glitch":
        r, g, b = new.split()
        s = int(40 * (1 - p))
        r = ImageChops.offset(r, s, 0)
        b = ImageChops.offset(b, -s, 0)
        out = Image.merge("RGB", (r, g, b))
        rng = np.random.default_rng(i * 31 + 7)
        for _ in range(int(6 * (1 - p)) + 1):
            y = int(rng.integers(0, H - 80))
            h = int(rng.integers(20, 90))
            dx = int(rng.integers(-120, 120))
            band = out.crop((0, y, W, y + h))
            out.paste(band, (dx, y))
        return out
    return new


# ----------------------------------------------------------------- looks
@lru_cache(maxsize=4)
def _scanlines(W: int, H: int) -> Image.Image:
    a = np.zeros((H, W), np.uint8)
    a[::4, :] = 70
    a[1::4, :] = 35
    return Image.fromarray(a, "L")


@lru_cache(maxsize=4)
def _vig(W: int, H: int, strength: float) -> Image.Image:
    yy = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    v = np.clip((xx ** 2 + yy ** 2 * 0.6) * strength, 0, 1) ** 1.6
    return Image.fromarray((v * 255).astype(np.uint8), "L")


@lru_cache(maxsize=4)
def _dots(W: int, H: int, cell: int = 12) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 45-degree screen
    u = (xx + yy) / (cell * 1.414)
    v = (xx - yy) / (cell * 1.414)
    d = np.sqrt((u - np.round(u)) ** 2 + (v - np.round(v)) ** 2)  # 0 at dot centre .. ~0.7
    return d


@lru_cache(maxsize=4)
def _grain(W: int, H: int, k: int) -> Image.Image:
    rng = np.random.default_rng(k)
    return Image.fromarray(rng.integers(0, 255, size=(H // 2, W // 2), dtype=np.uint8), "L").resize((W, H))


def _font(size: int):
    from PIL import ImageFont
    for c in ("assets/fonts/Montserrat-Variable.ttf", "C:/Windows/Fonts/consola.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"):
        try:
            from ..config import resolve
            return ImageFont.truetype(str(resolve(c)) if not c.startswith(("C:", "/")) else c, size)
        except Exception:
            continue
    return ImageFont.load_default(size=size)


def apply_look(look: str, frame: Image.Image, i: int, fps: int, seed: int) -> Image.Image:
    W, H = frame.size
    t = i / fps
    if look == "tv":
        f = ImageEnhance.Color(frame).enhance(1.25)
        r, g, b = f.split()
        f = Image.merge("RGB", (ImageChops.offset(r, 3, 0), g, ImageChops.offset(b, -3, 0)))
        f.paste((0, 0, 0), (0, 0), _scanlines(W, H))
        f.paste((0, 0, 0), (0, 0), _vig(W, H, 0.9))
        if int(t * 30) % 47 == 0:  # occasional roll line
            y = int((t * 900) % H)
            f.paste((255, 255, 255), (0, y, W, y + 6))
        out = Image.new("RGB", (W, H), (22, 18, 16))
        m = Image.new("L", (W - 60, H - 460), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], radius=90, fill=255)
        inner = f.resize((m.width, m.height), Image.BILINEAR, box=(30, 230, W - 30, H - 230))
        out.paste(inner, (30, 230), m)
        d = ImageDraw.Draw(out)
        d.rounded_rectangle([24, 224, W - 24, H - 224], radius=96, outline=(60, 52, 46), width=10)
        if (t * 1.5) % 1 < 0.6:
            d.ellipse([90, 290, 124, 324], fill=(230, 30, 30))
        d.text((140, 307), "REC", font=_font(40), fill=(255, 255, 255), anchor="lm")
        return out
    if look == "comic":
        f = ImageOps.posterize(ImageEnhance.Color(frame).enhance(1.6), 3)
        lum = np.asarray(frame.convert("L"), np.float32) / 255.0
        d = _dots(W, H)
        dots = (d < (1 - lum) * 0.55).astype(np.float32)
        arr = np.asarray(f, np.float32) * (1 - 0.55 * dots[..., None])
        f = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        edges = frame.convert("L").filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 40 else 0)
        f.paste((15, 15, 20), (0, 0), edges.filter(ImageFilter.MaxFilter(3)))
        dd = ImageDraw.Draw(f)
        dd.rectangle([18, 18, W - 18, H - 18], outline=(15, 15, 20), width=18)
        return f
    if look == "phone":
        bg = frame.resize((W // 12, H // 12), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2)).resize((W, H))
        bg = ImageEnhance.Brightness(bg).enhance(0.45)
        pw, ph = int(W * 0.74), int(H * 0.66)
        x0, y0 = (W - pw) // 2, int(H * 0.13)
        sway = math.sin(t * 1.3) * 6
        scr = frame.resize((pw - 36, ph - 36), Image.BILINEAR)
        body = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        bd = ImageDraw.Draw(body)
        bd.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=80, fill=(18, 18, 22), outline=(70, 70, 80), width=6)
        m = Image.new("L", scr.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, scr.width - 1, scr.height - 1], radius=64, fill=255)
        body.paste(scr, (18, 18), m)
        bd.rounded_rectangle([pw / 2 - 90, 34, pw / 2 + 90, 74], radius=20, fill=(10, 10, 12))
        body = body.rotate(-2 + sway * 0.2, resample=Image.BICUBIC, expand=True)
        out = bg.convert("RGBA")
        out.alpha_composite(body, (x0 - (body.width - pw) // 2, y0 - (body.height - ph) // 2 + int(sway)))
        return out.convert("RGB")
    if look == "film":
        f = ImageEnhance.Color(frame).enhance(0.85)
        r, g, b = f.split()
        f = Image.merge("RGB", (r.point(lambda v: min(255, int(v * 1.08 + 10))), g, b.point(lambda v: int(v * 0.86))))
        gr = _grain(W, H, i % 4)
        f = Image.blend(f, Image.merge("RGB", (gr, gr, gr)), 0.07)
        leak = Image.new("RGB", (W, H), (255, 120, 40))
        a = _vig(W, H, 0.6).transpose(Image.FLIP_LEFT_RIGHT).point(lambda v: int(v * (0.25 + 0.15 * math.sin(t * 2))))
        f.paste(leak, (0, 0), a)
        d = ImageDraw.Draw(f)
        rng = np.random.default_rng(i)
        for _ in range(2):
            x = int(rng.integers(0, W))
            d.line([(x, 0), (x + int(rng.integers(-6, 6)), H)], fill=(230, 220, 200), width=2)
        f.paste((0, 0, 0), (0, 0), _vig(W, H, 0.7))
        return f
    if look == "duotone":
        g = ImageOps.autocontrast(frame.convert("L"), cutoff=2)
        return ImageOps.colorize(g, black=(40, 12, 90), white=(255, 214, 0), mid=(230, 60, 120))
    if look == "cam":
        g = ImageOps.autocontrast(frame.convert("L"), cutoff=1)
        f = ImageOps.colorize(g, black=(8, 16, 10), white=(200, 235, 205))
        gr = _grain(W, H, i % 3)
        f = Image.blend(f, Image.merge("RGB", (gr, gr, gr)), 0.1)
        f.paste((0, 0, 0), (0, 0), _vig(W, H, 1.1))
        d = ImageDraw.Draw(f)
        fn = _font(38)
        ss = int(t * 100) % 100
        d.text((70, 260), f"CAM 02   00:00:{int(t):02d}:{ss:02d}", font=fn, fill=(230, 255, 230))
        if (t * 1.5) % 1 < 0.6:
            d.ellipse([W - 190, 258, W - 156, 292], fill=(230, 30, 30))
        d.text((W - 140, 275), "REC", font=fn, fill=(230, 255, 230), anchor="lm")
        for (x, y, sx, sy) in ((60, 240, 1, 1), (W - 60, 240, -1, 1), (60, H - 400, 1, -1), (W - 60, H - 400, -1, -1)):
            d.line([(x, y), (x + 70 * sx, y)], fill=(230, 255, 230), width=5)
            d.line([(x, y), (x, y + 70 * sy)], fill=(230, 255, 230), width=5)
        return f
    return frame


# ----------------------------------------------------------------- cartoon backgrounds
BGS = {"rays", "comic", "stars", "photo", "diagonal", "grid"}
_BG_ROTATE = ("comic", "diagonal", "rays", "grid", "stars", "photo")
BG_COLORS = [((255, 92, 92), (255, 180, 60)), ((60, 140, 255), (120, 220, 255)), ((255, 200, 40), (255, 140, 0)),
             ((150, 80, 255), (255, 90, 200)), ((40, 200, 140), (180, 255, 120)), ((255, 120, 170), (255, 220, 120))]


def cartoon_bg_kind(spec: dict, seed: int, idx: int) -> str:
    b = spec.get("bg")
    return b if b in BGS else _BG_ROTATE[(seed + idx * 2) % len(_BG_ROTATE)]


def cartoon_bg(kind: str, W: int, H: int, seed: int, pal: dict, photo: Image.Image | None = None) -> Image.Image:
    """Tall (H + 300) RGB background for cartoon scenes."""
    from .common import space_background

    HH = H + 300
    c1, c2 = BG_COLORS[seed % len(BG_COLORS)]
    if kind == "stars" or kind == "rays":
        return space_background(W, H, pal, seed, 300)
    if kind == "photo" and photo is not None:
        k = max(W / photo.width, HH / photo.height)
        im = photo.resize((int(photo.width * k) + 1, int(photo.height * k) + 1), Image.BILINEAR)
        im = im.crop(((im.width - W) // 2, (im.height - HH) // 2, (im.width - W) // 2 + W, (im.height - HH) // 2 + HH))
        im = im.filter(ImageFilter.GaussianBlur(18))
        return ImageEnhance.Brightness(im).enhance(0.5)
    if kind == "photo":
        kind = "comic"
    yy = np.linspace(0, 1, HH, dtype=np.float32)[:, None, None]
    grad = (np.array(c1, np.float32) * (1 - yy) + np.array(c2, np.float32) * yy) * np.ones((1, W, 1), np.float32)
    if kind == "comic":
        d = _dots(W, HH, 22)
        mask = (d < 0.22).astype(np.float32)[..., None]
        grad = grad * (1 - 0.18 * mask)
    elif kind == "diagonal":
        yy2, xx2 = np.mgrid[0:HH, 0:W]
        stripe = (((xx2 + yy2) // 70) % 2).astype(np.float32)[..., None]
        grad = grad * (1 - 0.1 * stripe)
    elif kind == "grid":
        img = Image.fromarray(np.clip(grad * 0.25, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img)
        for x in range(0, W, 90):
            d.line([(x, 0), (x, HH)], fill=c1, width=2)
        for y in range(0, HH, 90):
            d.line([(0, y), (W, y)], fill=c1, width=2)
        return img.filter(ImageFilter.GaussianBlur(0.6))
    return Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8))
