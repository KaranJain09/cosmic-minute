"""Orchestrates one episode: validate -> TTS -> timeline -> audio mix -> frames -> encode -> metadata -> history."""
from __future__ import annotations

import json
import math
import os
import shutil
import time
from pathlib import Path

import numpy as np
from PIL import Image

from . import history, schema
from .audio_mix import mix
from .captions import CaptionRenderer, build_chunks
from .config import resolve
from .ffmpeg import decode_audio, open_encoder
from .metadata import write_caption_file
from .tts import get_tts
from .tts.base import relabel
from .speech import TAG_RE as TAG_ONLY, apply_bleeps, caption_text, compress_gaps, drop_tag_words, spoken_text, trim_silences
from .visuals import SceneCtx, get_visual
from .visuals.cartoon import photo_face, talk_level
from .visuals.looks import LOOKS, TRANS_FRAMES, apply_look, apply_transition, transition_for
from .visuals.overlay import SceneOverlay


class BuildError(RuntimeError):
    pass


def load_episode(script: Path) -> dict:
    with open(script, encoding="utf-8") as f:
        return json.load(f)


def build(script: Path, cfg: dict, *, force: bool = False, tts_override: str | None = None,
          validate_only: bool = False) -> Path | None:
    t0 = time.time()
    ep = load_episode(script)
    errors, warns = schema.validate(ep)
    for w in warns:
        print(f"  warn: {w}")
    if errors:
        raise BuildError("script invalid:\n  - " + "\n  - ".join(errors))
    print(f"✓ script valid: ep {ep['episode_number']} '{ep['title']}'")
    if validate_only:
        return None

    n = int(ep["episode_number"])
    out_dir = resolve(cfg["paths"]["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"ep_{n:03d}_{ep['slug']}.mp4"
    out_txt = out_dir / f"ep_{n:03d}_caption.txt"
    hist = resolve(cfg["paths"]["history"])
    try:
        script_rel = script.resolve().relative_to(resolve(".")).as_posix()
    except ValueError:
        script_rel = str(script)
    if out_mp4.exists() and not force:
        raise BuildError(f"{out_mp4.name} already exists (use --force to overwrite)")

    work = resolve(cfg["paths"]["build_dir"]) / f"ep_{n:03d}"
    (work / "audio").mkdir(parents=True, exist_ok=True)
    vcfg = cfg["video"]
    W, H, FPS = vcfg["width"], vcfg["height"], vcfg["fps"]
    acfg = cfg["audio"]
    sr = acfg.get("sample_rate", 48000)

    try:
        # ---------------- 1. TTS per scene
        # config.yaml decides the engine; if it fails (no key, no credits) the fallback engine voices the whole reel
        engine = tts_override or cfg["tts"]["engine"]
        cache = resolve(cfg["paths"]["build_dir"]) / "cache" / "tts"
        def voice(eng):
            if cfg["tts"].get("continuous", True) and len(ep["scenes"]) > 1:
                one = _voice_continuous(ep, cfg, eng, cache, sr)
                if one is not None:
                    return one, True
            return _voice_scenes(ep, cfg, eng, cache), False
        try:
            raw, joined = voice(engine)
        except Exception as e:
            fb = cfg["tts"].get("fallback")
            if tts_override or not fb or fb == engine:
                raise
            print(f"  ! {engine} voice failed ({str(e)[:160]}); using fallback voice '{fb}'")
            engine = fb
            raw, joined = voice(engine)
        clips, words_per_scene, n_frames = [], [], []
        for s, (src, words, bleeps) in zip(ep["scenes"], raw):
            a = src if isinstance(src, np.ndarray) else decode_audio(src, sr)
            a = apply_bleeps(a, sr, words, bleeps)
            if not joined:
                a, words = compress_gaps(a, sr, words)  # no dead air inside a line
                a, words = trim_silences(a, sr, words)
            words = relabel(words, caption_text(s["narration"]))
            # trim leading/trailing silence the engine adds (keep 40 ms); a one-take reel keeps its natural joins
            nz = np.nonzero(np.abs(a) > 0.003)[0]
            lead = 0
            if len(nz) and not joined:
                lead = max(0, nz[0] - int(0.04 * sr))
                a = a[lead : nz[-1] + int(0.08 * sr)]
            shift = lead / sr
            words = [type(w)(w.text, max(0.0, w.start - shift), max(0.0, w.end - shift)) for w in words]
            pad = 0.0 if joined else float(s.get("pad_after", acfg.get("pad_after_default", 0.15)))
            nf = math.ceil((len(a) / sr + pad) * FPS)
            clips.append(a)
            words_per_scene.append(words)
            n_frames.append(nf)
            print(f"  scene {s['id']:>2}: {nf / FPS:5.2f}s  {s['narration'][:60]}")

        durations = [f / FPS for f in n_frames]
        total = sum(durations)
        for w in schema.timing_warnings(durations, total, 4.6 if "format" in ep else 2.7):
            print(f"  warn: {w}")
        print(f"→ runtime {total:.1f}s, {sum(n_frames)} frames")

        # ---------------- 2. voiceover timeline + mix
        starts_f = np.cumsum([0] + n_frames[:-1]).tolist()
        total_samples = int(round(sum(n_frames) / FPS * sr))
        vo = np.zeros(total_samples, dtype=np.float32)
        for a, sf in zip(clips, starts_f):
            i = int(round(sf / FPS * sr))
            j = min(total_samples, i + len(a))
            vo[i:j] += a[: j - i]
        cuts = [int(round(sf / FPS * sr)) for sf in starts_f[1:]]
        mix_wav = work / "mix.wav"
        info = mix(vo, sr, cuts, acfg, ep, mix_wav)
        print(f"→ audio mixed (music: {info.get('music', 'none')})")

        # ---------------- 3. captions
        starts_s = [sf / FPS for sf in starts_f]
        ends_s = [st + d for st, d in zip(starts_s, durations)]
        c = cfg["captions"]
        chunks = build_chunks(words_per_scene, starts_s, ends_s, c.get("max_words", 3), c.get("max_chars", 20))
        caps = CaptionRenderer(chunks, cfg, W, H)

        # ---------------- 4. frames -> encoder
        tmp_mp4 = work / "render.mp4"
        log = work / "ffmpeg_encode.log"
        enc = open_encoder(tmp_mp4, mix_wav, vcfg, log)
        assert enc.stdin is not None
        frame_no = 0
        prev_bg = None
        try:
            for idx, s in enumerate(ep["scenes"]):
                backend_name = (s.get("visual") or {}).get("backend") or cfg["visuals"]["default_backend"]
                ctx = SceneCtx(ep=ep, scene=s, index=idx, n_frames=n_frames[idx], fps=FPS, w=W, h=H, cfg=cfg, work=work,
                               words=words_per_scene[idx])
                face = (s.get("visual") or {}).get("face")
                look = (s.get("visual") or {}).get("look")
                trans = transition_for(s, idx, ctx.seed) if idx > 0 else "cut"
                overlay = SceneOverlay(ctx)
                ts = time.time()
                count = 0
                for i, frame in enumerate(get_visual(backend_name).frames(ctx)):
                    if i >= ctx.n_frames:
                        break
                    if frame.mode != "RGB" or frame.size != (W, H):
                        frame = frame.convert("RGB").resize((W, H))
                    if face:  # googly cartoon face on the photo, lips move with the voice
                        frame = frame.copy()
                        photo_face(frame, face, i / FPS, talk_level(ctx.words, i / FPS))
                    if look in LOOKS:
                        frame = apply_look(look, frame, i, FPS, ctx.seed)
                    frame = _energy(frame, idx, i, ctx.n_frames, FPS, backend_name)
                    if i < TRANS_FRAMES:
                        frame = apply_transition(trans, frame, prev_bg, i)
                    if i == ctx.n_frames - 1:
                        prev_bg = frame.copy()
                    overlay.draw(frame, i)
                    caps.draw(frame, (frame_no + 0.5) / FPS)
                    enc.stdin.write(frame.tobytes())
                    frame_no += 1
                    count += 1
                if count < ctx.n_frames:
                    raise BuildError(f"scene {s['id']}: backend yielded {count}/{ctx.n_frames} frames")
                print(f"  rendered scene {s['id']:>2} [{backend_name}] in {time.time() - ts:4.1f}s")
        except BrokenPipeError:
            pass
        finally:
            enc.stdin.close()
            rc = enc.wait()
        if rc != 0:
            raise BuildError(f"ffmpeg encode failed (exit {rc}):\n{log.read_text(errors='replace')[-2000:]}")

        # ---------------- 5. publish
        os.replace(tmp_mp4, out_mp4)
        write_caption_file(ep, cfg, out_txt, out_mp4.name, total)
        rel = Path(cfg["paths"]["output_dir"]) / out_mp4.name
        history.upsert(hist, ep, script_rel, status="rendered", output_file=rel.as_posix(),
                       duration_sec=round(total, 2), voice_engine=engine)
        print(f"✓ done in {time.time() - t0:.0f}s → {rel}")
        return out_mp4
    except Exception as e:
        history.upsert(hist, ep, script_rel, status="failed", error=str(e)[:300])
        raise


def _zoom(frame: Image.Image, k: float, cx: float = 0.5, cy: float = 0.5) -> Image.Image:
    if k <= 1.0005:
        return frame
    W, H = frame.size
    cw, ch = W / k, H / k
    x0 = min(max(0.0, W * cx - cw / 2), W - cw)
    y0 = min(max(0.0, H * cy - ch / 2), H - ch)
    return frame.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))


def _energy(frame: Image.Image, idx: int, i: int, n: int, fps: int, backend: str) -> Image.Image:
    """Editing energy on the background (before text): hook push-in + glitch, punch on cuts, mid-scene jump cut."""
    t = i / fps
    if idx == 0:
        # hook: fast push-in over the first 1.2 s, then keeps creeping in
        k = 1.0 + 0.16 * (1 - (1 - min(t / 1.2, 1)) ** 3) + 0.03 * max(0.0, t - 1.2)
        frame = _zoom(frame, k)
        if 0 < i < 7:  # RGB-split glitch right after frame 1 (frame 1 stays clean for the thumbnail)
            shift = int(26 * (1 - i / 7))
            r, g, b = frame.split()
            r = r.transform(r.size, Image.AFFINE, (1, 0, shift, 0, 1, 0))
            b = b.transform(b.size, Image.AFFINE, (1, 0, -shift, 0, 1, 0))
            frame = Image.merge("RGB", (r, g, b))
        return frame
    if i < 5:  # quick punch-in on every cut
        return _zoom(frame, 1.0 + 0.07 * (1 - i / 5) ** 2)
    if backend not in ("anim", "skit") and n / fps >= 2.4 and i >= n // 2:  # jump cut: hard 12% punch-in halfway through
        return _zoom(frame, 1.12, 0.5, 0.45)
    return frame


def _voice_scenes(ep: dict, cfg: dict, engine: str, cache: Path) -> list[tuple[Path, list, set]]:
    """Synthesize every scene with one engine. Returns (audio path, word timings, bleep word indices) per scene."""
    voice = dict(ep.get("voice") or {})
    if voice.get("engine") != engine:
        voice = {}
    voice.pop("engine", None)
    tts = get_tts(engine, cfg["tts"])
    print(f"→ voice: {engine} {voice.get('voice_id') or (cfg['tts'].get(engine) or {}).get('voice') or (cfg['tts'].get(engine) or {}).get('voice_id', '')}")
    deliveries = (cfg["tts"].get(engine) or {}).get("delivery") or {}
    role_delivery = {"hook": "excited", "twist": "shock", "cta": "question"}
    keep_tags = engine == "elevenlabs" and "v3" in str(cfg["tts"]["elevenlabs"].get("model_id", ""))
    out = []
    for s in ep["scenes"]:
        scene_voice = dict(voice)
        mood = s.get("delivery") or role_delivery.get(s.get("role"), "normal")
        scene_voice.update(deliveries.get(mood) or {})
        # "speech" (optional) is what the voice reads; captions always show "narration"
        text, bleeps = spoken_text((s.get("speech") or "").strip() or s["narration"], keep_tags)
        path, words = tts.cached(text, cache, scene_voice)
        out.append((path, drop_tag_words(words), bleeps))
    return out


def _voice_continuous(ep: dict, cfg: dict, engine: str, cache: Path, sr: int):
    """Voice the whole reel in ONE take (natural flow, no per-line restarts), then split it at the scene borders.

    Returns [(audio array, scene-relative words, bleeps)] per scene, or None if the word timings can't be matched
    to the scenes (then the caller voices scene by scene)."""
    if engine not in ("elevenlabs", "edge", "dummy"):
        return None
    voice = dict(ep.get("voice") or {})
    if voice.get("engine") != engine:
        voice = {}
    voice.pop("engine", None)
    tts = get_tts(engine, cfg["tts"])
    keep_tags = engine == "elevenlabs" and "v3" in str(cfg["tts"]["elevenlabs"].get("model_id", ""))
    texts, bleeps, counts = [], [], []
    for s in ep["scenes"]:
        text, bl = spoken_text((s.get("speech") or "").strip() or s["narration"], keep_tags)
        texts.append(text)
        bleeps.append(bl)
        counts.append(len([t for t in text.split() if not TAG_ONLY.fullmatch(t.strip(".,!?"))]))
    full = " ".join(texts)
    print(f"→ voice: {engine} (one take, {sum(counts)} words)")
    path, words = tts.cached(full, cache, voice)
    words = drop_tag_words(words)
    if len(words) != sum(counts):
        print(f"  ! one-take timing has {len(words)} words, script has {sum(counts)}; voicing scene by scene")
        return None
    a = decode_audio(path, sr)
    a, words = compress_gaps(a, sr, words, max_gap=0.24, keep=0.16)
    a, words = trim_silences(a, sr, words)
    nz = np.nonzero(np.abs(a) > 0.003)[0]
    if len(nz):
        lead = max(0, nz[0] - int(0.04 * sr))
        a = a[lead: nz[-1] + int(0.25 * sr)]
        words = [type(w)(w.text, max(0.0, w.start - lead / sr), max(0.0, w.end - lead / sr)) for w in words]
    # scene borders: halfway through the pause between scenes
    idx = np.cumsum([0] + counts).tolist()
    bounds = [0]
    for k in range(1, len(counts)):
        prev_end, nxt = words[idx[k] - 1].end, words[idx[k]].start
        bounds.append(int(((prev_end + nxt) / 2) * sr))
    bounds.append(len(a))
    out = []
    for k in range(len(counts)):
        b0, b1 = bounds[k], bounds[k + 1]
        t0 = b0 / sr
        ws = [type(w)(w.text, max(0.0, w.start - t0), max(0.0, w.end - t0)) for w in words[idx[k]: idx[k + 1]]]
        out.append((a[b0:b1], ws, bleeps[k]))
    return out


def clean(cfg: dict, n: int) -> None:
    d = resolve(cfg["paths"]["build_dir"]) / f"ep_{n:03d}"
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
