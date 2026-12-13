"""Voiceover timeline + background music ducked under speech + scene-cut whooshes. Deterministic numpy DSP."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .config import resolve
from .ffmpeg import decode_audio, run, write_wav


def db(x: float) -> float:
    return 10 ** (x / 20)


def rms_db(a: np.ndarray) -> float:
    return 20 * np.log10(np.sqrt(np.mean(a.astype(np.float64) ** 2)) + 1e-9)


def ambient_drone(n: int, sr: int, seed: int) -> np.ndarray:
    """Generated space pad (royalty-free by construction): detuned sine chord with slow swells."""
    rng = np.random.default_rng(seed)
    t = np.arange(n, dtype=np.float64) / sr
    roots = [[55.0, 82.41, 110.0, 164.81, 220.0], [49.0, 73.42, 98.0, 146.83, 196.0],
             [58.27, 87.31, 116.54, 174.61, 233.08]]
    chord = roots[seed % len(roots)]
    out = np.zeros(n)
    for i, f in enumerate(chord):
        for det in (-0.6, 0.6):
            ph = rng.uniform(0, 2 * np.pi)
            lfo = 0.6 + 0.4 * np.sin(2 * np.pi * rng.uniform(0.03, 0.09) * t + ph)
            out += np.sin(2 * np.pi * (f + det) * t + ph) * lfo / (1 + i * 0.6)
    shimmer = np.sin(2 * np.pi * chord[-1] * 2 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t)) * 0.15
    out += shimmer
    return (out / (np.max(np.abs(out)) + 1e-9) * 0.5).astype(np.float32)


def whoosh(sr: int, seed: int, dur: float = 0.35) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(sr * dur)
    noise = rng.standard_normal(n)
    # crude sweeping band-pass via moving averages of decreasing width
    out = np.zeros(n)
    for k in (64, 32, 16, 8):
        out += np.convolve(noise, np.ones(k) / k, mode="same")
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    out *= env
    return (out / (np.max(np.abs(out)) + 1e-9)).astype(np.float32)


def _smooth(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, mode="same")


def beat_track(n: int, sr: int, seed: int) -> np.ndarray:
    """Generated upbeat Indian-pop/trap style loop (royalty-free by construction): kick, clap, hats, bass, pad.
    Tempo, groove and key change with the seed so reels don't all sound the same."""
    rng = np.random.default_rng(seed)
    bpm = float(rng.choice([96, 100, 104, 108]))
    step = 60.0 / bpm / 4  # 16th note
    out = np.zeros(n + sr)

    def put(sig: np.ndarray, at: float, gain: float) -> None:
        i = int(at * sr)
        if i >= n:
            return
        j = min(len(out), i + len(sig))
        out[i:j] += sig[: j - i] * gain

    t35 = np.arange(int(0.35 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(48 + 110 * np.exp(-t35 * 32)) / sr) * np.exp(-t35 * 8)
    tn = np.arange(int(0.22 * sr)) / sr
    noise = rng.standard_normal(len(tn))
    clap = (_smooth(noise, 3) - _smooth(noise, 24)) * (np.exp(-tn * 22) + 0.6 * np.exp(-np.maximum(tn - 0.012, 0) * 30))
    th = np.arange(int(0.05 * sr)) / sr
    hat = (lambda z: z - _smooth(z, 6))(rng.standard_normal(len(th))) * np.exp(-th * 90)

    keys = [[55.0, 43.65, 65.41, 49.0], [58.27, 46.25, 69.3, 51.91], [61.74, 49.0, 73.42, 55.0]]
    roots = keys[seed % len(keys)]
    kick_pat = [[0, 6, 8, 11], [0, 3, 8, 10], [0, 7, 8, 14]][seed % 3]
    bass_pat = [0, 3, 6, 8, 10, 14]
    total_steps = int(n / sr / step) + 1
    tb = np.arange(int(step * 2 * sr)) / sr
    for s in range(total_steps):
        at = s * step
        bar, pos = divmod(s, 16)
        root = roots[bar % 4]
        if pos in kick_pat:
            put(kick, at, 0.9)
        if pos in (4, 12):
            put(clap, at, 0.45)
        put(hat, at, 0.16 if pos % 2 else 0.26)
        if pos in bass_pat:
            ph = 2 * np.pi * root * tb
            note = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * np.exp(-tb * 5)
            put(note, at, 0.32)
    # soft pad so it is music, not just drums
    t = np.arange(n) / sr
    bar_len = step * 16
    pad = np.zeros(n)
    for k, mult in enumerate((2, 3, 4)):
        f = np.array([roots[int(x / bar_len) % 4] * mult for x in t[:: sr // 10]])
        f = np.repeat(f, sr // 10)[:n]
        pad += np.sin(2 * np.pi * np.cumsum(f) / sr) * (0.05 / (k + 1))
    out[:n] += pad
    out = out[:n]
    return (out / (np.max(np.abs(out)) + 1e-9) * 0.8).astype(np.float32)


def sfx_sound(kind: str, sr: int, seed: int) -> np.ndarray:
    """Comedy/impact sound effects, generated (royalty-free)."""
    rng = np.random.default_rng(seed)
    if kind == "boom":  # deep cinematic hit
        t = np.arange(int(1.1 * sr)) / sr
        sub = np.sin(2 * np.pi * np.cumsum(32 + 70 * np.exp(-t * 6)) / sr) * np.exp(-t * 3.2)
        crack = _smooth(rng.standard_normal(len(t)), 12) * np.exp(-t * 18) * 0.8
        sig = sub + crack
    elif kind == "pop":
        t = np.arange(int(0.09 * sr)) / sr
        sig = np.sin(2 * np.pi * np.cumsum(1100 * np.exp(-t * 30) + 250) / sr) * np.exp(-t * 40)
    elif kind == "ding":
        t = np.arange(int(0.9 * sr)) / sr
        sig = (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-t * 5)
    elif kind == "riser":
        t = np.arange(int(0.8 * sr)) / sr
        sig = _smooth(rng.standard_normal(len(t)), 4) * (t / t[-1]) ** 2 + \
            np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / t[-1]) ** 2) / sr) * (t / t[-1]) ** 2 * 0.5
    elif kind == "scratch":  # record-scratch style "wait, what?"
        t = np.arange(int(0.35 * sr)) / sr
        sig = _smooth(rng.standard_normal(len(t)), 3) * np.abs(np.sin(2 * np.pi * 9 * t)) * np.exp(-t * 4)
    elif kind == "tick":  # clock tick for countdowns
        t = np.arange(int(0.06 * sr)) / sr
        sig = (np.sin(2 * np.pi * 2400 * t) + 0.6 * _smooth(rng.standard_normal(len(t)), 2)) * np.exp(-t * 90)
    elif kind == "boing":  # cartoon spring
        t = np.arange(int(0.55 * sr)) / sr
        f = 170 + 140 * np.exp(-t * 5) + 35 * np.sin(2 * np.pi * 16 * t) * np.exp(-t * 3)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 5.5)
    elif kind in ("whistle", "whistle_up"):  # slide whistle (down = flying away, up = zoom off)
        t = np.arange(int(0.6 * sr)) / sr
        x = t / t[-1]
        f = (1700 - 1300 * x) if kind == "whistle" else (500 + 1300 * x)
        f = f * (1 + 0.02 * np.sin(2 * np.pi * 7 * t))
        sig = (np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.15 * _smooth(rng.standard_normal(len(t)), 6)) * np.minimum(1, (1 - x) * 4) * np.minimum(1, x * 30)
    elif kind == "whoosh":
        return (whoosh(sr, seed, 0.4) / (np.max(np.abs(whoosh(sr, seed, 0.4))) + 1e-9)).astype(np.float32)
    else:
        return np.zeros(1, dtype=np.float32)
    return (sig / (np.max(np.abs(sig)) + 1e-9)).astype(np.float32)


AUTO_SFX = {"hook": "boom", "twist": "scratch", "cta": "ding"}
SFX_DB = {"boom": -6, "pop": -12, "ding": -12, "riser": -14, "scratch": -10, "boing": -12, "whistle": -15,
          "whistle_up": -15, "tick": -14, "whoosh": -12}


def pick_music(acfg: dict, ep: dict) -> Path | None:
    m = (ep.get("music") or {}).get("file")
    if m and resolve(m).exists():
        return resolve(m)
    d = resolve(acfg.get("music_dir", "assets/music"))
    tracks = sorted([p for p in d.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg", ".flac")]) if d.exists() else []
    if tracks:
        return tracks[(int(ep["episode_number"]) - 1) % len(tracks)]
    return None


def mix(vo: np.ndarray, sr: int, cut_samples: list[int], acfg: dict, ep: dict, out_wav: Path) -> dict:
    n = len(vo)
    info: dict = {}
    vo_level = rms_db(vo[np.abs(vo) > 0.01]) if np.any(np.abs(vo) > 0.01) else -20.0

    # --- music bed
    path = pick_music(acfg, ep)
    music = None
    if path is not None:
        m = decode_audio(path, sr)
        if len(m):
            reps = int(np.ceil(n / len(m)))
            music = np.tile(m, reps)[:n]
            info["music"] = str(path.name)
    elif acfg.get("fallback_music", "ambient") == "beat":
        music = beat_track(n, sr, int(ep["episode_number"]))
        info["music"] = "generated beat"
    elif acfg.get("fallback_music", "ambient") == "ambient":
        music = ambient_drone(n, sr, int(ep["episode_number"]))
        info["music"] = "generated ambient"
    if music is not None:
        music = music / db(rms_db(music))  # normalise to 0 dB RMS reference
        # speech activity in 10 ms blocks
        blk = sr // 100
        nb = int(np.ceil(n / blk))
        pad = np.zeros(nb * blk, dtype=np.float32)
        pad[:n] = vo
        e = np.sqrt(np.mean(pad.reshape(nb, blk) ** 2, axis=1))
        speech = 20 * np.log10(e + 1e-9) > vo_level - 22
        # hold speech flag 150 ms after it stops, pre-roll 50 ms
        held = speech.copy()
        for k in range(1, 16):
            held[k:] |= speech[:-k]
        for k in range(1, 6):
            held[:-k] |= speech[k:]
        target = np.where(held, acfg.get("music_under_speech_db", -20), acfg.get("music_gaps_db", -14)).astype(np.float64)
        g = np.empty(nb)
        cur = target[0]
        for i in range(nb):  # attack 60 ms, release 300 ms
            a = 0.15 if target[i] < cur else 0.033
            cur += (target[i] - cur) * a
            g[i] = cur
        gain = np.repeat(db(vo_level) * (10 ** (g / 20)), blk)[:n]
        fade_in, fade_out = int(0.3 * sr), int(0.8 * sr)
        env = np.ones(n)
        env[:fade_in] = np.linspace(0, 1, fade_in)
        env[-fade_out:] = np.linspace(1, 0, fade_out)
        bed = music * gain * env
    else:
        bed = np.zeros(n)

    # --- whooshes at scene cuts
    sfx = np.zeros(n)
    if acfg.get("whoosh", True):
        w = whoosh(sr, int(ep["episode_number"]))
        lvl = db(vo_level) * db(acfg.get("whoosh_db", -24) + 12)
        for s in cut_samples:
            a = max(0, s - len(w) // 2)
            b = min(n, a + len(w))
            sfx[a:b] += w[: b - a] * lvl

    # --- comedy / impact sound effects on scene starts (scene "sfx" field, or automatic by role)
    if acfg.get("sfx", True):
        starts = [0] + list(cut_samples)
        for k, (sc, at) in enumerate(zip(ep.get("scenes", []), starts)):
            kind = sc.get("sfx", AUTO_SFX.get(sc.get("role"), "none"))
            if kind in (None, "none"):
                continue
            sig = sfx_sound(kind, sr, int(ep["episode_number"]) * 100 + k)
            lvl = db(vo_level) * db(SFX_DB.get(kind, -12) + acfg.get("sfx_db", 0))
            a = max(0, at - (len(sig) if kind == "riser" else 0))
            b = min(n, a + len(sig))
            sfx[a:b] += sig[: b - a] * lvl

        # cartoon moments inside scenes: sticker pops, crash booms, boings, slide whistles
        from .visuals.cartoon import scene_events

        ends = list(cut_samples) + [n]
        for k, (sc, at, end) in enumerate(zip(ep.get("scenes", []), starts, ends)):
            for sec, kind in scene_events(sc, (end - at) / sr):
                sig = sfx_sound(kind, sr, int(ep["episode_number"]) * 100 + 50 + k)
                lvl = db(vo_level) * db(SFX_DB.get(kind, -12) + acfg.get("sfx_db", 0))
                a = min(n - 1, at + int(sec * sr))
                b = min(n, a + len(sig))
                sfx[a:b] += sig[: b - a] * lvl

    out = vo.astype(np.float64) + bed + sfx
    peak = np.max(np.abs(out)) + 1e-9
    if peak > 0.98:
        out *= 0.98 / peak
    raw = out_wav.with_name("mix_raw.wav")
    write_wav(raw, out.astype(np.float32), sr)
    lufs = acfg.get("loudness_lufs", -14)
    run(["-i", raw, "-af", f"loudnorm=I={lufs}:TP=-1.5:LRA=11", "-ar", sr, "-ac", 2, out_wav], "loudnorm")
    return info
