"""Episode JSON validation. Errors block the build; warnings are printed (Claude Code should fix them)."""
from __future__ import annotations

import re

ROLES = {"hook", "build", "reveal", "twist", "cta"}
BACKENDS = {"kinetic", "kenburns", "stock", "nasa", "anim", "cartoon", "skit"}
CAMERAS = {"zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "still"}
FITS = {"auto", "cover", "contain"}
MOTIONS = {"pop", "zoom_in", "zoom_out", "shake", "slide_up", "words", "count", "pan_left", "pan_right", "pan_up"}
DECOR = {"auto", "none", "planet", "ring_planet", "sun", "black_hole", "moon"}
REQUIRED = [
    "episode_number", "title", "slug", "topic", "hook", "title_card",
    "cliffhanger_question", "summary", "scenes", "upload",
]
ANGLES = {"news", "event", "evergreen"}
DELIVERIES = {"normal", "excited", "curious", "shock", "serious", "question"}
SFX = {"none", "boom", "pop", "ding", "riser", "scratch", "boing", "whistle", "whistle_up", "whoosh"}
ANIMS = {"compare", "counter", "bars"}
# openers that only make sense to someone who saw a previous reel, or that waste the first second
WEAK_OPENERS = ("yes", "no", "maybe", "so ", "so,", "today", "hey", "hi ", "welcome", "in this video",
                "did you know", "have you ever", "let's", "here's", "answer", "part ", "next stop",
                "toh", "dosto", "namaste", "hello", "kya aap jaante", "aaj hum")
UPLOAD_REQUIRED = ["youtube_title", "instagram_caption", "description", "pinned_comment", "hashtags"]

# v2 reels (2026-12-13): question hook, answer revealed mid-reel, rotating formats, human endings
FORMATS = {"what_if", "myth_buster", "survival", "price_tag", "news_personal", "countdown", "guess", "sitcom"}
# endings/pins that killed comments on reels 34-49: never again
BANNED_ENDINGS = ("ek word", "1 word", "one word", "word mein", "comment karo", "comment mein", "comment kar",
                  "batao!", "batao?", "kya lagta hai", "follow karo", "like karo", "share karo")
BANNED_PINS = ("mera vote", "a)", "b)", "ek word", "1 word")

MIN_WORDS, MAX_WORDS = 70, 105   # 25-40 s at a fast, clear pace
MIN_SCENES, MAX_SCENES = 9, 15


def word_count(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if re.search(r"[A-Za-z0-9]", w)])


def strip_markup(text: str) -> str:
    return text.replace("*", "")


def validate(ep: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warns: list[str] = []

    for k in REQUIRED:
        if k not in ep or ep[k] in (None, "", []):
            errors.append(f"missing field: {k}")
    if errors:
        return errors, warns

    if not isinstance(ep["episode_number"], int) or ep["episode_number"] < 1:
        errors.append("episode_number must be an integer >= 1")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", ep["slug"]):
        errors.append("slug must be kebab-case: lowercase letters, digits, hyphens")
    if len(ep["title"]) > 60:
        warns.append(f"title is {len(ep['title'])} chars (aim <= 60)")
    if word_count(ep["title_card"]) > 5:
        warns.append("title_card should be 2-5 words")

    scenes = ep["scenes"]
    if not (MIN_SCENES <= len(scenes) <= MAX_SCENES):
        errors.append(f"{len(scenes)} scenes; need {MIN_SCENES}-{MAX_SCENES}")

    total = 0
    for i, s in enumerate(scenes, 1):
        tag = f"scene {i}"
        if s.get("id") != i:
            errors.append(f"{tag}: id must be {i} (sequential)")
        role = s.get("role")
        if role not in ROLES:
            errors.append(f"{tag}: role '{role}' not in {sorted(ROLES)}")
        nar = (s.get("narration") or "").strip()
        if not nar:
            errors.append(f"{tag}: empty narration")
            continue
        n = word_count(nar)
        total += n
        if n < 2 or n > 16:
            errors.append(f"{tag}: {n} words (hard limit 2-16, target 4-11)")
        elif n < 4 or n > 11:
            warns.append(f"{tag}: {n} words (target 4-11 so the picture changes every 1.5-3.5 s)")
        if any(len(sent.split()) > 12 for sent in re.split(r"[.!?]", nar)):
            warns.append(f"{tag}: a sentence is over 12 words; split it so it is easy to follow")
        if s.get("sfx") and s["sfx"] not in SFX:
            errors.append(f"{tag}: sfx '{s['sfx']}' not in {sorted(SFX)}")
        an = (s.get("visual") or {}).get("anim")
        if (s.get("visual") or {}).get("backend") == "anim":
            if not isinstance(an, dict) or an.get("type") not in ANIMS:
                errors.append(f"{tag}: anim backend needs visual.anim with type in {sorted(ANIMS)}")
            elif an["type"] == "compare" and not (an.get("a") and an.get("b")):
                errors.append(f"{tag}: compare anim needs 'a' and 'b'")
            elif an["type"] == "bars" and not an.get("items"):
                errors.append(f"{tag}: bars anim needs 'items'")
        if (s.get("visual") or {}).get("backend") == "cartoon":
            from .visuals.cartoon import CARTOON_TYPES, MOODS, WHO

            cs = (s.get("visual") or {}).get("cartoon")
            if not isinstance(cs, dict) or cs.get("type") not in CARTOON_TYPES:
                errors.append(f"{tag}: cartoon backend needs visual.cartoon with type in {sorted(CARTOON_TYPES)}")
            else:
                chars = list(cs.get("cast") or []) + [cs[k] for k in ("a", "b", "debris") if isinstance(cs.get(k), dict)]
                if cs["type"] == "reaction":
                    chars.append(cs)
                for c in chars:
                    if c.get("who") and c["who"] not in WHO:
                        errors.append(f"{tag}: cartoon who '{c['who']}' not in {sorted(WHO)}")
                    for m in (c.get("mood"), c.get("then")):
                        if m and m not in MOODS:
                            errors.append(f"{tag}: cartoon mood '{m}' not in {sorted(MOODS)}")
                    if c.get("say") and word_count(c["say"]) > 5:
                        warns.append(f"{tag}: bubble '{c['say']}' over 5 words; keep it a punchline")
                if s.get("on_screen_text"):
                    warns.append(f"{tag}: cartoon scenes look best with on_screen_text null (bubbles/words collide)")
        vis0 = s.get("visual") or {}
        if vis0.get("backend") == "skit":
            from .visuals.skits import SKIT_TYPES

            sk = vis0.get("skit")
            if not isinstance(sk, dict) or sk.get("type") not in SKIT_TYPES:
                errors.append(f"{tag}: skit backend needs visual.skit with type in {sorted(SKIT_TYPES)}")
            else:
                need = {"chat": "messages", "notify": "notes", "search": "query", "breaking": "headline",
                        "split": "a", "polaroids": "photos"}.get(sk["type"])
                if need and not sk.get(need):
                    errors.append(f"{tag}: skit '{sk['type']}' needs '{need}'")
                if sk["type"] == "split" and not sk.get("b"):
                    errors.append(f"{tag}: skit 'split' needs 'b'")
                if sk["type"] in ("reveal", "breaking") and not (sk.get("query") or sk.get("nasa_id")):
                    errors.append(f"{tag}: skit '{sk['type']}' needs a picture: 'query' or 'nasa_id'")
                txt = " ".join(str(m.get("text", "")) for m in sk.get("messages") or [])
                if re.search(r"[🌀-🫿☀-➿]", txt + str(sk.get("suggest", "")) + str(sk.get("notes", ""))):
                    errors.append(f"{tag}: no emoji inside skits (the fonts can't draw them)")
                if s.get("on_screen_text"):
                    warns.append(f"{tag}: skit scenes carry their own text; set on_screen_text null")
        if vis0.get("look"):
            from .visuals.looks import LOOKS

            if vis0["look"] not in LOOKS:
                errors.append(f"{tag}: look '{vis0['look']}' not in {sorted(LOOKS)}")
            elif vis0.get("backend") not in ("nasa", "stock", "kenburns"):
                warns.append(f"{tag}: look only restyles photo/video scenes (nasa/stock/kenburns)")
        if s.get("transition"):
            from .visuals.looks import TRANSITIONS

            if s["transition"] not in TRANSITIONS:
                errors.append(f"{tag}: transition '{s['transition']}' not in {sorted(TRANSITIONS)}")
        if vis0.get("cartoon", {}).get("bg") if isinstance(vis0.get("cartoon"), dict) else False:
            from .visuals.looks import BGS

            if vis0["cartoon"]["bg"] not in BGS:
                errors.append(f"{tag}: cartoon bg '{vis0['cartoon']['bg']}' not in {sorted(BGS)}")
        if s.get("sticker") and (s.get("visual") or {}).get("backend") in ("cartoon", "anim", "skit"):
            errors.append(f"{tag}: no stickers on cartoon/anim scenes (they cover the characters); put it on a photo/video scene")
        if s.get("timer") is not None and not (1 <= float(s["timer"]) <= 5):
            errors.append(f"{tag}: timer must be 1-5 seconds")
        if s.get("sticker"):
            from .visuals.cartoon import STICKER_KINDS

            st = s["sticker"] if isinstance(s["sticker"], dict) else {"kind": s["sticker"]}
            if st.get("kind", "laugh") not in STICKER_KINDS:
                errors.append(f"{tag}: sticker kind '{st.get('kind')}' not in {sorted(STICKER_KINDS)}")
        fc = (s.get("visual") or {}).get("face")
        if fc:
            from .visuals.cartoon import MOODS

            if fc.get("mood", "shock") not in MOODS:
                errors.append(f"{tag}: face mood '{fc.get('mood')}' not in {sorted(MOODS)}")
        if s.get("delivery") and s["delivery"] not in DELIVERIES:
            errors.append(f"{tag}: delivery '{s['delivery']}' not in {sorted(DELIVERIES)}")
        sp = (s.get("speech") or "").strip()
        if sp and abs(len(sp.split()) - len(nar.split())) > max(2, len(nar.split()) // 4):
            warns.append(f"{tag}: speech and narration word counts differ a lot; captions may drift")
        ost = s.get("on_screen_text")
        if ost and word_count(strip_markup(ost)) > 6:
            warns.append(f"{tag}: on_screen_text over 6 words")
        if ost and strip_markup(ost).strip().lower() == nar.lower():
            warns.append(f"{tag}: on_screen_text just repeats narration")
        vis = s.get("visual") or {}
        be = vis.get("backend", "kinetic")
        if be not in BACKENDS:
            errors.append(f"{tag}: visual.backend '{be}' not in {sorted(BACKENDS)}")
        style = vis.get("style") or {}
        if style.get("motion") and style["motion"] not in MOTIONS:
            errors.append(f"{tag}: motion '{style['motion']}' not in {sorted(MOTIONS)}")
        if style.get("decor") and style["decor"] not in DECOR:
            errors.append(f"{tag}: decor '{style['decor']}' not in {sorted(DECOR)}")
        if vis.get("camera") and vis["camera"] not in CAMERAS:
            errors.append(f"{tag}: visual.camera '{vis['camera']}' not in {sorted(CAMERAS)}")
        if vis.get("fit") and vis["fit"] not in FITS:
            errors.append(f"{tag}: visual.fit '{vis['fit']}' not in {sorted(FITS)}")
        if be == "nasa" and not (vis.get("query") or vis.get("nasa_id")):
            warns.append(f"{tag}: nasa backend without visual.query or visual.nasa_id")
        if be == "kenburns" and not vis.get("image"):
            warns.append(f"{tag}: kenburns without visual.image (will fall back to kinetic)")

    if scenes:
        if scenes[0].get("role") != "hook":
            errors.append("scene 1 must have role 'hook'")
        if scenes[-1].get("role") != "cta":
            errors.append("last scene must have role 'cta'")
        hook = scenes[0].get("narration", "").strip()
        v2 = "format" in ep
        if v2:
            _v2_checks(ep, scenes, errors, warns)
        elif "?" not in scenes[-1].get("narration", ""):
            warns.append("last scene narration has no question mark; end on a direct question")
        if not v2 and word_count(hook) > 8:
            warns.append("hook narration is long; it must land in <= 2.5 s (8 words max)")
        if hook.lower().startswith(WEAK_OPENERS):
            warns.append("hook opens weakly or depends on another reel; lead with the most shocking claim")
        if ep["hook"].strip() != scenes[0].get("narration", "").strip():
            warns.append("'hook' differs from scene 1 narration")

    if not (MIN_WORDS <= total <= MAX_WORDS):
        errors.append(f"total spoken words {total}; need {MIN_WORDS}-{MAX_WORDS}")

    up = ep["upload"]
    for k in UPLOAD_REQUIRED:
        if not up.get(k):
            errors.append(f"upload.{k} missing")
    if isinstance(up.get("hashtags"), list):
        bad = [h for h in up["hashtags"] if not str(h).startswith("#") or " " in str(h)]
        if bad:
            errors.append(f"upload.hashtags must look like '#tag': {bad}")
    if len(up.get("youtube_title", "")) > 100:
        errors.append("upload.youtube_title over 100 chars")

    if not ep.get("hook_options"):
        warns.append("no hook_options: write 5 hooks, score them, keep the best (see playbook)")
    if "trends" not in ep:
        warns.append("no 'trends' list: record the trend/slang used and its source, or [] if none fit")
    if ep.get("hook_tag") and len(str(ep["hook_tag"]).split()) > 5:
        warns.append("hook_tag should be 2-4 words")
    angle = ep.get("angle")
    if angle not in ANGLES:
        warns.append(f"angle should be one of {sorted(ANGLES)}")
    if angle in ("news", "event") and not ep.get("sources"):
        warns.append("news/event reels need 'sources' (URLs used to verify the facts and dates)")
    for k in ("cliffhanger_question", "title", "hook", "title_card"):
        if re.search(r"\b(part|episode|ep\.?|stop)\s*#?\d", str(ep.get(k, "")), re.I):
            warns.append(f"{k} mentions a part/episode number; reels must stand alone")
    return errors, warns


def _v2_checks(ep: dict, scenes: list, errors: list, warns: list) -> None:
    """Rules for v2 reels: question hook, mid-reel answer, punchline ending, human pinned comment."""
    if ep["format"] not in FORMATS:
        errors.append(f"format '{ep['format']}' not in {sorted(FORMATS)}")
    hook_lines = " ".join(s.get("narration", "") for s in scenes[:2])
    if "?" not in hook_lines:
        errors.append("v2: scene 1 (or 2) must ASK the question the reel answers (needs a '?')")
    if word_count(scenes[0].get("narration", "")) > 12:
        errors.append("v2: question hook over 12 words; it must land in ~3-4 s")
    ans = ep.get("answer_scene")
    n = len(scenes)
    if not isinstance(ans, int) or not (1 <= ans <= n):
        errors.append("v2: set 'answer_scene' = id of the scene that answers the hook question")
    elif not (0.35 <= ans / n <= 0.75):
        errors.append(f"v2: answer_scene {ans} of {n}: reveal the answer in the middle (35-75% through), then twist")
    for s in scenes[-2:]:
        low = s.get("narration", "").lower()
        hit = [b for b in BANNED_ENDINGS if b in low]
        if hit:
            errors.append(f"scene {s.get('id')}: dead ending phrase {hit}; end on a punchline/sting, ask in the pinned comment")
    pin = ep.get("upload", {}).get("pinned_comment", "").lower()
    hit = [b for b in BANNED_PINS if b in pin]
    if hit:
        errors.append(f"pinned_comment uses the old poll template {hit}; write it like a real person (see playbook)")
    if not ep.get("review"):
        warns.append("no 'review' block: score the script (playbook step 3g) and rewrite until it passes")
    else:
        r = ep["review"]
        tot = sum(v for v in r.values() if isinstance(v, (int, float)))
        if tot < 32:
            errors.append(f"review total {tot}/40 < 32: rewrite the weak parts before saving")
    cartoon_types = [(s.get("visual") or {}).get("cartoon", {}).get("type") for s in scenes
                     if (s.get("visual") or {}).get("backend") == "cartoon"]
    if cartoon_types and len(set(cartoon_types)) == 1 and len(cartoon_types) > 1:
        warns.append(f"all cartoon scenes are '{cartoon_types[0]}'; mix talk/chase/boom/reaction")
    backs = [(s.get("visual") or {}).get("backend") for s in scenes]
    for a, b, c in zip(backs, backs[1:], backs[2:]):
        if a == b == c:
            warns.append(f"three '{a}' scenes in a row: vary the visuals")
            break
    skits = [(s.get("visual") or {}).get("skit", {}).get("type") for s in scenes if (s.get("visual") or {}).get("backend") == "skit"]
    looks = [(s.get("visual") or {}).get("look") for s in scenes if (s.get("visual") or {}).get("look")]
    if len(skits) + len(set(looks)) < 2:
        errors.append("v2 visuals: use at least 2 'wow' visuals per reel (skit scenes and/or photo looks); see playbook 5f")
    if len(skits) != len(set(skits)):
        errors.append("v2 visuals: don't repeat the same skit type in one reel")
    if backs.count("cartoon") > 3:
        errors.append("v2 visuals: max 3 cartoon scenes per reel (they were getting repetitive)")
    if sum(1 for b in backs if b == "anim") > 2:
        warns.append("more than 2 anim (counter/bars/compare) scenes: they all look alike, keep 1-2")


def timing_warnings(durations: list[float], total: float, hook_max: float = 2.7) -> list[str]:
    w = []
    if durations and durations[0] > hook_max:
        w.append(f"hook runs {durations[0]:.2f}s (target <= {hook_max} s)")
    for i, d in enumerate(durations[1:], 2):
        if d < 1.2 or d > 4.0:
            w.append(f"scene {i} runs {d:.2f}s (target 1.5-3.5 s)")
    if not (25 <= total <= 40):
        w.append(f"total runtime {total:.1f}s (target 25-40 s)")
    return w
