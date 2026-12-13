"""Skit scenes: familiar phone/internet formats that people share, drawn in code (generic UI, no brand logos).

visual: {"backend": "skit", "skit": {"type": ..., ...}}

  chat      fake chat between two characters. {"name": "Moon", "who": "moon", "status": "online",
            "messages": [{"from": "them"|"me", "text": "..."}]}            (messages pop in one by one)
  notify    lock screen + notifications dropping in. {"time": "3:14", "query"/"nasa_id": wallpaper,
            "notes": [{"app": "SUIT SYSTEM", "title": "Pressure 0%", "body": "..."}]}
  search    search box types a query, autocomplete suggestions pop. {"query": "...", "suggest": ["...", ...]}
  breaking  news card: photo, red BREAKING tag, headline, ticker. {"headline": "...", "ticker": "...", "query"/"nasa_id"}
  split     two pictures top/bottom with labels + VS. {"a": {"query"|"nasa_id"|"who", "label"}, "b": {...},
            "style": "vs" | "expect"}   (expect = EXPECTATION / REALITY, b slides in halfway)
  reveal    starts zoomed into a detail (blurred + "?"), pulls back to reveal the whole picture + label.
            {"query"/"nasa_id", "focus": [0.5, 0.5], "frame": [0.5, 0.5], "label": "..."}
            (frame = which part of a wide picture fills the screen; focus = the detail it starts on)
  polaroids 1-3 photos drop onto the frame as instant prints with a handwritten-style label.
            {"photos": [{"query"/"nasa_id", "label"}]}

Content stays between y 230 and ~1090 (captions sit at 62%), except full-screen backgrounds.
Emoji don't render in the fonts: keep skit text to letters, digits and punctuation.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterator

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from ..config import hex_rgb
from .base import SceneCtx, VisualBackend
from .common import clamp, ease_in_out, ease_out_back, ease_out_cubic, font, paste_center, render_rich, scaled, \
    space_background

SKIT_TYPES = {"chat", "notify", "search", "breaking", "split", "reveal", "polaroids"}
INK = (14, 14, 22)


# ----------------------------------------------------------------- helpers
def _wrap(text: str, f, max_w: float) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and f.getlength(t) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines or [""]


@lru_cache(maxsize=32)
def _photo(key: str, ref: str) -> Image.Image:
    from .nasa import download, search

    if key == "nasa_id":
        p = download(ref)
    else:
        p = None
        for c in search(ref):
            try:
                p = download(c["nasa_id"])
                break
            except Exception:
                continue
        if p is None:
            raise RuntimeError(f"no NASA image for '{ref}'")
    img = Image.open(p).convert("RGB")
    img.thumbnail((2200, 2200))
    return img


def photo_for(spec: dict) -> Image.Image | None:
    try:
        if spec.get("nasa_id"):
            return _photo("nasa_id", spec["nasa_id"])
        if spec.get("query"):
            return _photo("query", spec["query"])
    except Exception as e:
        print(f"  ! skit photo failed ({str(e)[:120]})")
    return None


def cover(img: Image.Image, w: int, h: int, fx: float = 0.5, fy: float = 0.5) -> Image.Image:
    k = max(w / img.width, h / img.height)
    r = img.resize((max(w, int(img.width * k) + 1), max(h, int(img.height * k) + 1)), Image.LANCZOS)
    x = int(clamp(fx * r.width - w / 2, 0, r.width - w))
    y = int(clamp(fy * r.height - h / 2, 0, r.height - h))
    return r.crop((x, y, x + w, y + h))


def rounded(img: Image.Image, radius: int, border: int = 0, border_fill=(255, 255, 255)) -> Image.Image:
    w, h = img.size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(img.convert("RGBA"), (0, 0), m)
    if border:
        ImageDraw.Draw(out).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, outline=border_fill, width=border)
    return out


def shadowed(img: Image.Image, blur: int = 22, alpha: float = 0.55, off: int = 14) -> Image.Image:
    pad = blur * 2
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    a = img.split()[3].point(lambda v: int(v * alpha))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 255))
    sh.putalpha(a)
    out.alpha_composite(sh, (pad, pad + off))
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(img, (pad, pad))
    return out


def blurred_bg(img: Image.Image | None, w: int, h: int, seed: int, pal: dict, dark: float = 0.45) -> Image.Image:
    if img is None:
        return space_background(w, h, pal, seed, 0).convert("RGB")
    small = cover(img, w // 10, h // 10).filter(ImageFilter.GaussianBlur(3))
    return ImageEnhance.Brightness(small.resize((w, h), Image.BICUBIC)).enhance(dark)


def ticks(d: ImageDraw.ImageDraw, x: float, y: float, col, s: float = 1.0) -> None:
    for k in (0, 12 * s):
        d.line([(x + k, y), (x + k + 7 * s, y + 8 * s), (x + k + 21 * s, y - 9 * s)], fill=col, width=int(4 * s))


def skit_events(spec: dict, dur: float) -> list[tuple[float, str]]:
    kind = spec.get("type")
    ev = []
    if kind == "chat":
        for t in chat_times(spec, dur):
            ev.append((t, "pop"))
    elif kind == "notify":
        for t in note_times(spec, dur):
            ev.append((t, "ding"))
    elif kind == "search":
        q = str(spec.get("query", ""))
        tq = min(1.3, dur * 0.4)
        for k in range(0, len(q), 3):
            ev.append((0.15 + tq * k / max(1, len(q)), "tick"))
        ev.append((0.25 + tq, "pop"))
    elif kind == "breaking":
        ev.append((0.0, "riser"))
    elif kind == "split" and spec.get("style") == "expect":
        ev.append((dur * 0.45, "scratch"))
    elif kind == "reveal":
        ev.append((dur * 0.12, "whoosh"))
        ev.append((dur * 0.62, "ding"))
    elif kind == "polaroids":
        n = len(spec.get("photos") or [])
        for k in range(n):
            ev.append((k * dur / max(1, n) * 0.8 + 0.05, "pop"))
    return ev


def chat_times(spec: dict, dur: float) -> list[float]:
    n = len(spec.get("messages") or [])
    if not n:
        return []
    span = dur * 0.82
    return [0.1 + span * k / n for k in range(n)]


def note_times(spec: dict, dur: float) -> list[float]:
    n = len(spec.get("notes") or [])
    return [0.35 + (dur * 0.75) * k / max(1, n) for k in range(n)]


# ----------------------------------------------------------------- backend
class SkitBackend(VisualBackend):
    name = "skit"

    def frames(self, ctx: SceneCtx) -> Iterator[Image.Image]:
        spec = (ctx.scene.get("visual") or {}).get("skit") or {}
        kind = spec.get("type", "chat")
        self.pal = ctx.cfg["visuals"]["palette"]
        self.fd = ctx.cfg["fonts"]["display"]
        self.fu = ctx.cfg["fonts"].get("ui") or ctx.cfg["fonts"]["caption"]
        self.fc = ctx.cfg["fonts"]["caption"]
        self.accent = hex_rgb(self.pal["accent"])
        fn = getattr(self, "_" + kind, self._chat)
        yield from fn(ctx, spec)

    # ---------------- chat
    def _chat(self, ctx, spec) -> Iterator[Image.Image]:
        from .cartoon import character

        W, H = ctx.w, ctx.h
        msgs = spec.get("messages") or []
        times = chat_times(spec, ctx.duration)
        base = Image.new("RGB", (W, H), (17, 20, 28))
        d = ImageDraw.Draw(base)
        # subtle doodle pattern
        rng = np.random.default_rng(ctx.seed)
        for _ in range(70):
            x, y, r = rng.uniform(0, W), rng.uniform(330, H), rng.uniform(6, 16)
            d.ellipse([x - r, y - r, x + r, y + r], outline=(28, 33, 45), width=3)
        # header bar
        d.rectangle([0, 0, W, 360], fill=(30, 36, 48))
        d.line([(0, 360), (W, 360)], fill=(45, 52, 66), width=2)
        d.line([(52, 300), (76, 276)], fill=(200, 205, 215), width=6)
        d.line([(52, 300), (76, 324)], fill=(200, 205, 215), width=6)
        who = spec.get("who", "moon")
        av = character(who, 60, spec.get("mood", "happy"), 0.0, seed=ctx.seed)
        av = scaled(av, 120 / max(av.width, av.height))
        mask = Image.new("L", (132, 132), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 131, 131], fill=255)
        circ = Image.new("RGBA", (132, 132), (70, 80, 110, 255))
        circ.alpha_composite(av, ((132 - av.width) // 2, (132 - av.height) // 2))
        base.paste(circ, (100, 222), mask)
        fn = font(self.fc, 58)
        fs = font(self.fu, 36)
        d.text((256, 226), str(spec.get("name", who.title()))[:20], font=fn, fill=(240, 242, 246))
        # input bar at the bottom (under the caption zone)
        d.rounded_rectangle([40, H - 330, W - 160, H - 230], radius=50, fill=(30, 36, 48))
        d.text((90, H - 300), "Message", font=font(self.fu, 38), fill=(120, 128, 140))
        d.ellipse([W - 140, H - 330, W - 40, H - 230], fill=(64, 110, 255))
        d.polygon([(W - 108, H - 300), (W - 62, H - 280), (W - 108, H - 260)], fill=(255, 255, 255))

        fm = font(self.fc, 60)
        bubbles = []
        for m in msgs:
            me = m.get("from") == "me"
            lines = _wrap(str(m.get("text", "")), fm, W * 0.66)
            lh = 74
            bw = int(max(fm.getlength(ln) for ln in lines) + 84)
            bw = max(bw, 220)
            bh = lh * len(lines) + 70
            img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            dd = ImageDraw.Draw(img)
            col = (64, 110, 255) if me else (44, 50, 64)
            dd.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=40, fill=col)
            for k, ln in enumerate(lines):
                dd.text((42, 26 + k * lh), ln, font=fm, fill=(255, 255, 255))
            if me:
                ticks(dd, bw - 52, bh - 22, (170, 225, 255), 0.9)
            bubbles.append((me, img))
        top, bottom = 400, 1080
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            frame = base.copy().convert("RGBA")
            fd = ImageDraw.Draw(frame)
            shown = [k for k, tt in enumerate(times) if t >= tt]
            typing = (not shown or (len(shown) < len(msgs) and t > times[len(shown)] - 0.6)) and \
                (len(shown) < len(msgs) and msgs[len(shown)].get("from") != "me")
            fd.text((258, 306), "typing..." if typing else str(spec.get("status", "online")), font=fs,
                    fill=(110, 200, 140) if typing else (150, 158, 170))
            # stack from the bottom, newest last
            y = bottom
            items = []
            for k in reversed(shown):
                me, img = bubbles[k]
                y -= img.height + 22
                items.append((k, me, img, y))
            if typing:
                y_t = bottom - 92
                items = [(k, me, img, yy - 112) for k, me, img, yy in items]
            for k, me, img, yy in items:
                if yy + img.height < top - 40:
                    continue
                age = t - times[k]
                s = 0.6 + 0.4 * ease_out_back(age / 0.22)
                im = scaled(img, s) if s < 0.999 else img
                x = W - 50 - im.width if me else 50
                yy2 = yy + (img.height - im.height)
                frame.alpha_composite(im, (int(x if me else x), int(yy2)))
            if typing:
                fd.rounded_rectangle([50, y_t, 270, y_t + 96], radius=48, fill=(44, 50, 64))
                for j in range(3):
                    a = 0.5 + 0.5 * math.sin(t * 9 - j * 0.9)
                    c = int(120 + 120 * a)
                    fd.ellipse([88 + j * 56, y_t + 34 - 6 * a, 116 + j * 56, y_t + 62 - 6 * a], fill=(c, c, c))
            yield frame.convert("RGB")

    # ---------------- notify
    def _notify(self, ctx, spec) -> Iterator[Image.Image]:
        W, H = ctx.w, ctx.h
        bg = blurred_bg(photo_for(spec), W, H, ctx.seed, self.pal, 0.55)
        d = ImageDraw.Draw(bg)
        ft = font(self.fu, 210)
        tm = str(spec.get("time", "3:14"))
        d.text((W / 2, 440), tm, font=ft, fill=(255, 255, 255), anchor="mm")
        d.text((W / 2, 305), str(spec.get("date", "Monday")).upper(), font=font(self.fu, 40), fill=(235, 235, 240),
               anchor="mm")
        notes = spec.get("notes") or []
        times = note_times(spec, ctx.duration)
        fa, fti, fb = font(self.fu, 36), font(self.fc, 58), font(self.fu, 48)
        cards = []
        for nt in notes:
            body = _wrap(str(nt.get("body", "")), fb, W * 0.8)[:2]
            ch = 200 + 62 * len(body)
            card = Image.new("RGBA", (int(W * 0.92), ch), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([0, 0, card.width - 1, ch - 1], radius=42, fill=(245, 245, 248, 235))
            cd.rounded_rectangle([36, 30, 98, 92], radius=14, fill=(229, 57, 53))
            cd.text((67, 61), "!", font=font(self.fd, 48), fill=(255, 255, 255), anchor="mm")
            cd.text((118, 42), str(nt.get("app", "ALERT")).upper(), font=fa, fill=(90, 90, 100))
            cd.text((card.width - 40, 42), "now", font=fa, fill=(120, 120, 130), anchor="ra")
            cd.text((40, 112), str(nt.get("title", "")), font=fti, fill=(15, 15, 20))
            for k, ln in enumerate(body):
                cd.text((40, 186 + k * 62), ln, font=fb, fill=(50, 50, 60))
            cards.append(shadowed(card, 16, 0.45, 8))
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            frame = bg.copy().convert("RGBA")
            y = 520
            shown = [k for k, tt in enumerate(times) if t >= tt]
            for k in reversed(shown):  # newest on top
                c = cards[k]
                e = ease_out_back((t - times[k]) / 0.35)
                yy = y - (1 - e) * 260
                frame.alpha_composite(c, (int((W - c.width) / 2), int(yy)))
                y += c.height - 64
                if y > 1080:
                    break
            yield frame.convert("RGB")

    # ---------------- search
    def _search(self, ctx, spec) -> Iterator[Image.Image]:
        W, H = ctx.w, ctx.h
        bg = blurred_bg(photo_for(spec), W, H, ctx.seed, self.pal, 0.4) if (spec.get("query_bg") or spec.get("nasa_id")) \
            else Image.new("RGB", (W, H), (245, 246, 250))
        light = not (spec.get("query_bg") or spec.get("nasa_id"))
        q = str(spec.get("query", ""))
        sug = [str(s) for s in (spec.get("suggest") or [])][:5]
        tq = min(1.3, ctx.duration * 0.4)
        fq, fsu = font(self.fu, 60), font(self.fu, 52)
        d0 = ImageDraw.Draw(bg)
        # a playful wordmark made of coloured dots (generic, not any real search engine)
        cols = [(66, 133, 244), (234, 67, 53), (251, 188, 5), (52, 168, 83), (155, 81, 224)]
        word = str(spec.get("brand", "SEARCH"))
        fw = font(self.fd, 170)
        x = W / 2 - fw.getlength(word) / 2
        for k, ch in enumerate(word):
            d0.text((x, 300), ch, font=fw, fill=cols[k % len(cols)])
            x += fw.getlength(ch)
        box = (40, 560, W - 40, 710)
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            frame = bg.copy()
            d = ImageDraw.Draw(frame)
            k = int(len(q) * clamp((t - 0.15) / tq))
            typed = q[:k]
            open_ = t > 0.25 + tq and sug
            r = 60
            d.rounded_rectangle(box if not open_ else (box[0], box[1], box[2], box[3] + 50 + 118 * len(sug)),
                                radius=75 if not open_ else 52, fill=(255, 255, 255),
                                outline=(220, 222, 230) if light else None, width=3)
            d.ellipse([90, 606, 140, 656], outline=(120, 124, 135), width=7)
            d.line([(134, 650), (156, 672)], fill=(120, 124, 135), width=8)
            shown = typed
            while fq.getlength(shown) > W - 280:
                shown = shown[1:]
            d.text((180, 635), shown, font=fq, fill=(20, 20, 28), anchor="lm")
            if (t * 2) % 1 < 0.55 or k < len(q):
                cx = 180 + fq.getlength(shown) + 6
                d.line([(cx, 600), (cx, 670)], fill=(60, 100, 240), width=4)
            if open_:
                d.line([(90, 722), (W - 90, 722)], fill=(230, 232, 238), width=2)
                for j, s_ in enumerate(sug):
                    tj = 0.25 + tq + j * 0.14
                    if t < tj:
                        break
                    a = ease_out_cubic((t - tj) / 0.2)
                    y = 790 + j * 118
                    d.ellipse([92, y - 22, 136, y + 22], outline=(150, 154, 165), width=6)
                    d.line([(128, y + 14), (146, y + 32)], fill=(150, 154, 165), width=6)
                    txt = s_
                    while fsu.getlength(txt) > W - 250:
                        txt = txt[:-2]
                    pre = q.lower()
                    col = (int(20 + 200 * (1 - a)),) * 3
                    if txt.lower().startswith(pre) and pre:
                        d.text((180, y), txt[:len(pre)], font=fsu, fill=(110, 112, 122), anchor="lm")
                        d.text((180 + fsu.getlength(txt[:len(pre)]), y), txt[len(pre):], font=font(self.fc, 52),
                               fill=col, anchor="lm")
                    else:
                        d.text((180, y), txt, font=font(self.fc, 52), fill=col, anchor="lm")
            yield frame

    # ---------------- breaking
    def _breaking(self, ctx, spec) -> Iterator[Image.Image]:
        W, H = ctx.w, ctx.h
        ph = photo_for(spec)
        bg = Image.new("RGB", (W, H), (10, 12, 24))
        d = ImageDraw.Draw(bg)
        for k in range(0, H, 6):  # subtle studio gradient lines
            c = int(14 + 22 * (k / H))
            d.line([(0, k), (W, k)], fill=(c, c // 2 + 6, c + 18), width=6)
        pw, phh = W - 80, 620
        canvas_img = cover(ph, int(pw * 1.12), int(phh * 1.12)) if ph is not None else \
            space_background(int(pw * 1.12), int(phh * 1.12), self.pal, ctx.seed, 0).convert("RGB")
        head = str(spec.get("headline", "")).upper()
        fh = font(self.fd, 84)
        hl = _wrap(head, fh, W - 140)[:2]
        tick_txt = ("   +++   ".join([str(spec.get("ticker", head))] * 4)).upper()
        ft = font(self.fu, 40)
        tw = ft.getlength(tick_txt)
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            p = i / max(1, ctx.n_frames - 1)
            frame = bg.copy().convert("RGBA")
            z = 1.0 + 0.1 * ease_in_out(p)
            cw, ch = canvas_img.width / z / 1.12 * 1.0, canvas_img.height / z / 1.12
            cx, cy = canvas_img.width / 2, canvas_img.height / 2
            crop = canvas_img.resize((pw, phh), Image.BILINEAR, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
            frame.alpha_composite(rounded(crop, 26, 6, (255, 255, 255)), (40, 250))
            fd = ImageDraw.Draw(frame)
            # LIVE dot
            if (t * 1.6) % 1 < 0.6:
                fd.ellipse([80, 290, 112, 322], fill=(240, 40, 40))
            fd.text((124, 306), "LIVE", font=font(self.fd, 44), fill=(255, 255, 255), anchor="lm")
            # BREAKING tag slides in
            e = ease_out_back(t / 0.35)
            tag = font(self.fd, 64)
            tx = -420 + 460 * e
            fd.rectangle([tx, 830, tx + 420, 916], fill=(220, 30, 40))
            fd.text((tx + 210, 873), "BREAKING", font=tag, fill=(255, 255, 255), anchor="mm")
            # headline bar
            hh = 100 * len(hl) + 30
            a = clamp((t - 0.2) / 0.25)
            fd.rectangle([40, 916, 40 + (W - 80) * a, 916 + hh], fill=(255, 255, 255))
            if a >= 1:
                for k, ln in enumerate(hl):
                    fd.text((70, 930 + k * 100), ln, font=fh, fill=(15, 15, 25))
            # ticker strip
            ty = 916 + hh
            fd.rectangle([40, ty, W - 40, ty + 64], fill=(250, 200, 0))
            off = (t * 260) % (tw / 4 + 1)
            strip = Image.new("RGBA", (W - 80, 64), (0, 0, 0, 0))
            ImageDraw.Draw(strip).text((20 - off, 32), tick_txt, font=ft, fill=(10, 10, 20), anchor="lm")
            frame.alpha_composite(strip, (40, ty))
            yield frame.convert("RGB")

    # ---------------- split
    def _side(self, ctx, side: dict, w: int, h: int, k: int) -> Image.Image:
        if side.get("who"):
            from .cartoon import character

            bg = Image.new("RGB", (w, h), tuple(hex_rgb(side.get("color", "#2A1E5C" if k == 0 else "#5C1E2A"))))
            ch = character(side["who"], int(h * 0.24), side.get("mood", "happy"), 0.0, seed=ctx.seed + k)
            bg = bg.convert("RGBA")
            paste_center(bg, ch, w / 2, h * 0.6)
            return bg.convert("RGB")
        ph = photo_for(side)
        if ph is None:
            return space_background(w, h, self.pal, ctx.seed + k, 0).convert("RGB")
        fx, fy = (side.get("focus") or [0.5, 0.5])[:2]
        return ImageEnhance.Contrast(cover(ph, w, h, fx, fy)).enhance(1.08)

    def _split(self, ctx, spec) -> Iterator[Image.Image]:
        W, H = ctx.w, ctx.h
        style = spec.get("style", "vs")
        a, b = spec.get("a") or {}, spec.get("b") or {}
        hh = H // 2
        A = self._side(ctx, a, int(W * 1.08), int(hh * 1.08), 0)
        B = self._side(ctx, b, int(W * 1.08), int(hh * 1.08), 1)
        la = str(a.get("label") or ("EXPECTATION" if style == "expect" else "")).upper()
        lb = str(b.get("label") or ("REALITY" if style == "expect" else "")).upper()
        fl = font(self.fd, 72)

        def label(txt, col):
            w = int(fl.getlength(txt) + 60)
            img = Image.new("RGBA", (w, 100), (0, 0, 0, 0))
            dd = ImageDraw.Draw(img)
            dd.rounded_rectangle([0, 0, w - 1, 99], radius=18, fill=col)
            dd.text((w / 2, 50), txt, font=fl, fill=(255, 255, 255), anchor="mm")
            return img.rotate(-3, resample=Image.BICUBIC, expand=True)
        LA = label(la, (40, 90, 230)) if la else None
        LB = label(lb, (220, 40, 50)) if lb else None
        t_b = ctx.duration * (0.45 if style == "expect" else 0.0)
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            p = i / max(1, ctx.n_frames - 1)
            frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            o = int(0.04 * W * p)
            frame.paste(A.crop((o, 0, o + W, hh)), (0, 0))
            if t >= t_b:
                e = ease_out_cubic((t - t_b) / 0.3) if style == "expect" else ease_out_cubic(t / 0.3)
                yb = hh + int((1 - e) * hh)
                frame.paste(B.crop((int(W * 0.08) - o, 0, int(W * 0.08) - o + W, hh)), (0, yb))
                if LB and e > 0.9:
                    paste_center(frame, scaled(LB, ease_out_back((t - t_b - 0.25) / 0.25)), W / 2, hh + 150)
            else:
                frame.paste((12, 12, 18), (0, hh, W, H))
                q = font(self.fd, 220)
                ImageDraw.Draw(frame).text((W / 2, hh + hh * 0.38), "?", font=q, fill=(80, 80, 95), anchor="mm")
            d = ImageDraw.Draw(frame)
            d.rectangle([0, hh - 6, W, hh + 6], fill=(255, 255, 255))
            if LA:
                paste_center(frame, scaled(LA, ease_out_back(t / 0.3)), W / 2, 300)
            if style == "vs":
                s = ease_out_back((t - 0.2) / 0.3) * (1 + 0.04 * math.sin(t * 8))
                if s > 0.02:
                    vs = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
                    vd = ImageDraw.Draw(vs)
                    vd.ellipse([6, 6, 194, 194], fill=self.accent, outline=INK, width=10)
                    vd.text((100, 104), "VS", font=font(self.fd, 96), fill=INK, anchor="mm")
                    paste_center(frame, scaled(vs, s), W / 2, hh)
            yield frame.convert("RGB")

    # ---------------- reveal
    def _reveal(self, ctx, spec) -> Iterator[Image.Image]:
        W, H = ctx.w, ctx.h
        ph = photo_for(spec)
        if ph is None:
            ph = space_background(W, H, self.pal, ctx.seed, 0).convert("RGB")
        gx, gy = (spec.get("frame") or [0.5, 0.5])[:2]  # which part of a wide picture fills the screen
        full = cover(ph, W, H, gx, gy)
        full = ImageEnhance.Contrast(full).enhance(1.1)
        fx, fy = (spec.get("focus") or [0.5, 0.5])[:2]
        z0 = float(spec.get("zoom", 6.0))
        t_pull, t_end = ctx.duration * 0.15, ctx.duration * 0.62
        lab = str(spec.get("label", "")).upper()
        L = render_rich(lab, self.fd, 120, int(W * 0.85), max_lines=2, fill=(255, 255, 255), accent=self.accent,
                        stroke=10, stroke_fill=INK) if lab else None
        q = render_rich("?", self.fd, 360, 400, max_lines=1, fill=self.accent, accent=self.accent, stroke=14,
                        stroke_fill=INK)
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            e = ease_in_out(clamp((t - t_pull) / (t_end - t_pull)))
            z = z0 ** (1 - e)  # log-space zoom feels linear
            cw, ch = W / z, H / z
            cx = fx * W * (1 - e) + W / 2 * e
            cy = fy * H * (1 - e) + H / 2 * e
            x0 = clamp(cx - cw / 2, 0, W - cw)
            y0 = clamp(cy - ch / 2, 0, H - ch)
            fr = full.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
            blur = 14 * (1 - e) ** 2
            if blur > 0.6:
                fr = fr.filter(ImageFilter.GaussianBlur(blur))
            if t < t_end and 0.05 < e < 0.95:  # zoom streaks
                fr = Image.blend(fr, fr.resize((W // 2, H // 2)).resize((W, H)), 0.25)
            frame = fr.convert("RGBA")
            if e < 0.3:
                s = ease_out_back(t / 0.3) * (1 + 0.05 * math.sin(t * 9))
                paste_center(frame, scaled(q, s), W / 2, H * 0.36, alpha=1 - e / 0.3)
            if L is not None and t > t_end:
                k = ease_out_back((t - t_end) / 0.3)
                img = L.rotate(-4, resample=Image.BICUBIC, expand=True)
                paste_center(frame, scaled(img, k), W / 2, H * 0.30)
            if t_end <= t < t_end + 0.1:
                frame.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(160 * (1 - (t - t_end) / 0.1)))))
            yield frame.convert("RGB")

    # ---------------- polaroids
    def _polaroids(self, ctx, spec) -> Iterator[Image.Image]:
        W, H = ctx.w, ctx.h
        photos = (spec.get("photos") or [])[:3]
        bg = Image.new("RGB", (W, H), (36, 28, 24))
        d = ImageDraw.Draw(bg)
        rng = np.random.default_rng(ctx.seed)
        arr = np.asarray(bg).astype(np.int16)
        noise = rng.integers(-10, 10, size=(H, W, 1), dtype=np.int16)
        bg = Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))
        bg = Image.blend(bg, blurred_bg(photo_for(photos[0]) if photos else None, W, H, ctx.seed, self.pal, 0.5), 0.35)
        fl = font(self.fd, 64)
        n = max(1, len(photos))
        slots = {1: [(0.5, 0.40, -4)], 2: [(0.36, 0.33, -8), (0.64, 0.50, 6)],
                 3: [(0.33, 0.30, -9), (0.68, 0.38, 7), (0.45, 0.54, -3)]}[n]
        size = {1: 760, 2: 600, 3: 520}[n]
        cards = []
        for k, ph in enumerate(photos):
            img = photo_for(ph)
            inner = cover(img, size - 60, size - 60) if img is not None else \
                space_background(size - 60, size - 60, self.pal, ctx.seed + k, 0).convert("RGB")
            card = Image.new("RGBA", (size, size + 130), (250, 248, 240, 255))
            card.paste(inner, (30, 30))
            cd = ImageDraw.Draw(card)
            txt = str(ph.get("label", "")).upper()
            if txt:
                while fl.getlength(txt) > size - 50 and len(txt) > 3:
                    txt = txt[:-1]
                cd.text((size / 2, size + 62), txt, font=fl, fill=(30, 30, 40), anchor="mm")
            cards.append(shadowed(card, 18, 0.6, 12))
        times = [k * ctx.duration / n * 0.8 + 0.05 for k in range(n)]
        for i in range(ctx.n_frames):
            t = i / ctx.fps
            frame = bg.copy().convert("RGBA")
            for k, c in enumerate(cards):
                if t < times[k]:
                    continue
                e = ease_out_back((t - times[k]) / 0.32)
                x, y, ang = slots[k]
                img = c.rotate(ang + (1 - e) * 25, resample=Image.BICUBIC, expand=True)
                img = scaled(img, 1.6 - 0.6 * clamp(e))
                paste_center(frame, img, W * x, H * y)
                # tape
                td = ImageDraw.Draw(frame)
                tx, ty = W * x, H * y - img.height / 2 + 30
                if e > 0.95:
                    td.polygon([(tx - 80, ty - 18), (tx + 80, ty - 28), (tx + 84, ty + 14), (tx - 76, ty + 24)],
                               fill=(240, 230, 190, 180))
            yield frame.convert("RGB")
