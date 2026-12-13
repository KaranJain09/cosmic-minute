"""Writes the companion upload text file for YouTube Shorts + Instagram Reels."""
from __future__ import annotations

from pathlib import Path


def _tags(ep: dict, cfg: dict) -> list[str]:
    seen, out = set(), []
    for t in list(ep["upload"].get("hashtags", [])) + cfg["channel"].get("default_hashtags", []):
        k = t.lower()
        if k not in seen:
            seen.add(k)
            out.append(t)
    return out


def youtube_title(ep: dict, cfg: dict) -> str:
    """Title + 3 topic hashtags + #Shorts (hashtags in the title are clickable and help Shorts search)."""
    title = ep["upload"]["youtube_title"].strip()
    words = title.split()
    have = [w for w in words if w.startswith("#")]
    base = " ".join(w for w in words if not w.startswith("#"))
    extra = [t for t in _tags(ep, cfg) if t.lower() != "#shorts" and t.lower() not in {h.lower() for h in have}]
    tags = [h for h in have if h.lower() != "#shorts"]
    for t in extra:
        if len(tags) >= 3:
            break
        if len(" ".join([base] + tags + [t, "#Shorts"])) <= 100:
            tags.append(t)
    return " ".join([base] + tags + ["#Shorts"])[:100]


def upload_fields(ep: dict, cfg: dict) -> dict:
    """The exact text to paste into each platform (used by the web app)."""
    up = ep["upload"]
    tags = _tags(ep, cfg)
    yt_title = youtube_title(ep, cfg)
    ch = cfg["channel"]
    yt_handle = ch.get("youtube_handle") or ch.get("handle", "")
    ig_handle = ch.get("instagram_handle") or ch.get("handle", "")
    series = ep.get("series_title") or ch["series_title"]
    n = ep["episode_number"]
    return {
        "youtube_title": yt_title,
        "youtube_description": (
            f"{up['description']}\n\nFollow {yt_handle} for a new space fact every day 🚀 "
            f"Instagram: {ig_handle}\n\n{' '.join(tags[:5])}"
        ),
        "instagram_caption": (
            f"{up['instagram_caption']}\n\nFollow {ig_handle}, roz ek naya space fact 🚀"
            f"\n\n{' '.join(tags[:15])}"
        ),
        "pinned_comment": up["pinned_comment"],
        "music": up.get("music_suggestion") or "Pick a trending audio in the app, volume about 30%",
        "hashtags": " ".join(tags),
    }


def write_caption_file(ep: dict, cfg: dict, path: Path, video_name: str, duration: float) -> None:
    up = ep["upload"]
    tags = _tags(ep, cfg)
    yt_title = youtube_title(ep, cfg)
    yt_tags = " ".join(tags[:5])        # YouTube shows first 3 above the title; keep it tight
    ig_tags = " ".join(tags[:15])
    ch = cfg["channel"]
    yt_handle = ch.get("youtube_handle") or ch.get("handle", "")
    ig_handle = ch.get("instagram_handle") or ch.get("handle", "")
    series = ep.get("series_title") or cfg["channel"]["series_title"]
    n = ep["episode_number"]

    text = f"""=============== YOUTUBE SHORTS ===============
TITLE:
{yt_title}

DESCRIPTION:
{up['description']}

Follow {yt_handle} for a new space fact every day 🚀 Instagram: {ig_handle}

{yt_tags}

=============== INSTAGRAM REELS ===============
CAPTION:
{up['instagram_caption']}

Follow {ig_handle}, roz ek naya space fact 🚀

{ig_tags}

=============== TRENDING AUDIO (add in the app, ~30% volume) ===============
{up.get('music_suggestion') or 'Pick a trending audio in the app'}

=============== PINNED COMMENT (both) ===============
{up['pinned_comment']}

=============== HASHTAGS (all) ===============
{' '.join(tags)}

--------------------------------------------
file: {video_name}
duration: {duration:.1f}s | 1080x1920 | 30fps
cliffhanger: {ep['cliffhanger_question']}
"""
    path.write_text(text, encoding="utf-8")
