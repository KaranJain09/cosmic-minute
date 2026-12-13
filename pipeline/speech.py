"""Script markup for the spoken line.

  [excited] [whispers] [laughs] ...  ElevenLabs v3 emotion tags (inside `speech`). Removed for other voices.
  {{word}}                           a gaali: the voice says it, a beep covers that exact word,
                                     and the caption shows a symbol string instead.
"""
from __future__ import annotations

import re

import numpy as np

TAG_RE = re.compile(r"\[[A-Za-z][A-Za-z \-']{1,30}\]")
BLEEP_RE = re.compile(r"\{\{([^{}]+)\}\}")
BLEEP_CAPTION = "#@$%!"
# tone tags only: they colour the delivery without adding sounds. Tags like [laughs] [sighs] [whispers] [gasps]
# made the voice laugh/sigh/pause between words (user feedback 2026-12-14: "unwanted laughs and pauses"), so they
# are removed before the text reaches the voice.
TONE_TAGS = {"excited", "curious", "serious", "sarcastic", "calm", "playful", "confident", "mischievously", "shocked"}


def spoken_text(text: str, keep_tags: bool) -> tuple[str, set[int]]:
    """Return (text to send to the voice, indices of words to bleep among the non-tag words)."""
    if not keep_tags:
        text = TAG_RE.sub(" ", text)
    else:
        text = TAG_RE.sub(lambda m: m.group(0) if m.group(0)[1:-1].strip().lower() in TONE_TAGS else " ", text)
    text = re.sub(r"\.\.\.+|…", ",", text)  # "..." makes long dead pauses; a comma keeps a short natural beat
    tokens = [t for t in re.split(r"\s+", text.strip()) if t]
    out, bleeps, idx = [], set(), 0
    for t in tokens:
        if TAG_RE.fullmatch(t.strip(".,!?")):
            out.append(t)
            continue
        if BLEEP_RE.search(t):
            bleeps.add(idx)
            t = BLEEP_RE.sub(lambda m: m.group(1), t)
        out.append(t)
        idx += 1
    return " ".join(out), bleeps


def caption_text(text: str) -> str:
    """Narration as shown on screen: no emotion tags, gaali replaced by symbols."""
    text = TAG_RE.sub(" ", text)
    text = BLEEP_RE.sub(BLEEP_CAPTION, text)
    return re.sub(r"\s+", " ", text).strip()


def drop_tag_words(words: list) -> list:
    """Remove timing entries the engine produced for emotion tags."""
    return [w for w in words if not TAG_RE.fullmatch(w.text.strip(".,!?"))]


def compress_gaps(a: np.ndarray, sr: int, words: list, max_gap: float = 0.2, keep: float = 0.14) -> tuple[np.ndarray, list]:
    """Shorten every silence between words that is longer than max_gap down to `keep` seconds.

    Cuts from the middle of the gap with a 10 ms crossfade, and shifts the later word timings to match."""
    if len(words) < 2:
        return a, words
    W = type(words[0])
    cuts = []  # (start_sample, end_sample) to remove
    for w0, w1 in zip(words, words[1:]):
        gap = w1.start - w0.end
        if gap > max_gap:
            mid = (w0.end + w1.start) / 2
            rem = gap - keep
            cuts.append((int((mid - rem / 2) * sr), int((mid + rem / 2) * sr)))
    if not cuts:
        return a, words
    xf = int(0.01 * sr)
    parts, prev = [], 0
    for s, e in cuts:
        s, e = max(prev + xf, s), min(len(a) - xf, e)
        if e <= s:
            continue
        parts.append((prev, s, e))
        prev = e
    out = []
    removed = []  # (time_of_cut_start, seconds_removed)
    for k, (p0, s, e) in enumerate(parts):
        seg = a[p0:s].copy()
        if out and xf:  # crossfade into the previous segment
            tail = out[-1][-xf:]
            ramp = np.linspace(0, 1, xf, dtype=a.dtype)
            seg[:xf] = tail * (1 - ramp) + seg[:xf] * ramp
            out[-1] = out[-1][:-xf]
        out.append(seg)
        removed.append((s / sr, (e - s) / sr))
    last = a[prev:].copy()
    if out and xf and len(last) > xf:
        ramp = np.linspace(0, 1, xf, dtype=a.dtype)
        last[:xf] = out[-1][-xf:] * (1 - ramp) + last[:xf] * ramp
        out[-1] = out[-1][:-xf]
    out.append(last)
    res = np.concatenate(out)

    def shift(t: float) -> float:
        d = 0.0
        for at, r in removed:
            if t >= at:
                d += r + (xf / sr)
        return max(0.0, t - d)
    return res, [W(w.text, shift(w.start), shift(w.end)) for w in words]


def trim_silences(a: np.ndarray, sr: int, words: list, max_sil: float = 0.22, keep: float = 0.13,
                   thresh: float = 0.012) -> tuple[np.ndarray, list]:
    """Cut real silences (measured on the audio, not the engine's word timings) longer than max_sil down to keep.

    Word timings after each cut shift left by the removed amount."""
    win = int(0.01 * sr)
    if len(a) < win * 4:
        return a, words
    n = len(a) // win
    rms = np.sqrt(np.mean(a[: n * win].reshape(n, win) ** 2, axis=1))
    quiet = rms < thresh
    cuts, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            dur = (j - i) * win / sr
            if dur > max_sil and i > 0 and j < n:  # inner silences only
                rem = dur - keep
                mid = (i + j) / 2 * win
                cuts.append((int(mid - rem * sr / 2), int(mid + rem * sr / 2)))
            i = j
        else:
            i += 1
    if not cuts:
        return a, words
    xf = int(0.008 * sr)
    parts, prev = [], 0
    for s, e in cuts:
        parts.append(a[prev:s])
        prev = e
    parts.append(a[prev:])
    out = parts[0]
    for p in parts[1:]:
        if len(out) > xf and len(p) > xf:
            r = np.linspace(0, 1, xf, dtype=a.dtype)
            p = p.copy()
            p[:xf] = out[-xf:] * (1 - r) + p[:xf] * r
            out = out[:-xf]
        out = np.concatenate([out, p])

    def shift(t: float) -> float:
        d = 0.0
        for s, e in cuts:
            if t * sr >= e:
                d += (e - s + xf) / sr
            elif t * sr > s:
                d += (t * sr - s) / sr
        return max(0.0, t - d)
    W = type(words[0]) if words else None
    return out, [W(w.text, shift(w.start), max(shift(w.start), shift(w.end))) for w in words]


def apply_bleeps(a: np.ndarray, sr: int, words: list, bleeps: set[int], freq: float = 1000.0) -> np.ndarray:
    """Replace the bleeped words' audio with a classic TV beep at a matching loudness."""
    if not bleeps:
        return a
    a = a.copy()
    level = float(np.sqrt(np.mean(a**2)) * 1.6) if len(a) else 0.2
    level = min(max(level, 0.12), 0.35)
    for i in sorted(bleeps):
        if i >= len(words):
            continue
        s = max(0, int((words[i].start - 0.03) * sr))
        e = min(len(a), int((words[i].end + 0.05) * sr))
        if e <= s:
            continue
        n = e - s
        t = np.arange(n) / sr
        tone = level * np.sin(2 * np.pi * freq * t)
        f = min(n // 2, int(0.006 * sr))
        if f > 0:
            ramp = np.linspace(0, 1, f)
            tone[:f] *= ramp
            tone[-f:] *= ramp[::-1]
        a[s:e] = tone.astype(a.dtype)
    return a
