---
description: Write and render new standalone space reels. Usage: /next-episode [count, default 2]
---

Make $ARGUMENTS new reel(s) (if no number was given, make 2: today's daily quota). Every reel stands alone:
a stranger who has never seen the channel must understand it and want to watch to the end.

## 1. Read the state
Read `CLAUDE.md`, `config.yaml` and `series_history.json`. The new reel's `episode_number` is the highest number + 1
(it is only an internal ID; never say it on screen or in narration). If the last entry has `status: "failed"` or
`"scripted"`, fix and render that one first.

## 2. Pick the topic (this decides the views)
Search the web first. Use this order and make the two daily reels different types (ideally one news/event + one evergreen):
1. **news**: a space story from the last 7 days that people are talking about (discovery, launch, mission milestone,
   new telescope image, asteroid, solar storm, record).
2. **event**: something people can see or follow in the next 14 days (meteor shower peak, eclipse, supermoon,
   planets lining up, aurora forecast, comet, big launch). Give the exact date and the best time to look.
3. **evergreen**: a jaw-dropping fact with a fresh angle (black holes, the Sun, Moon, Mars, scale of the universe).

Rules:
- Verify every news or date claim in at least 2 reputable sources (NASA, ESA, ISRO, JPL, space.com, Sky & Telescope,
  timeanddate.com, major newspapers). Put the URLs in `sources`. Never invent or guess news. If it can't be verified,
  pick another topic.
- The reel is posted the next morning, so the story must still be true and relevant then.
- Never repeat a topic or angle already in `series_history.json`.
- Choose topics a 12-year-old can understand in one sentence. Skip anything that needs a diagram to explain.

## 3. Write the script (`scripts/episode_{N}.json`, schema in CLAUDE.md §3)

**Personality: space facts told by your funniest dost: backchodi, roasts, desi comparisons, savage one-liners.**
The facts are 100% real; the delivery is stand-up comedy. Think "Bhai, Venus toh toxic ex hai", "Mars pe plot lena
hai? Pehle oxygen ki EMI dekh lo", "Neutron star ka ek chammach = poore Mumbai ka traffic ka wazan".
- **Every reel has at least 3 laughs**: a roast of a planet/object/situation, a desi comparison (traffic, EMI, shaadi,
  rishtedaar, Sharma ji ka beta, cricket, chai, exams, salary, Bollywood clichés described in words), and a savage
  closing line. Jokes may be cheeky and double-meaning (adult humour like viral Indian meme pages), but never sexually
  explicit, never about caste, religion, gender identity, disability, real private people, or sexual violence.
- **Trend-jack**: search for this week's viral Indian Instagram/meme phrases and formats and fit one in when it is
  natural (e.g. a viral dialogue pattern). Use only the phrase or format idea, never copied video or audio.
- **Gaali**: mild slang is spoken openly (saala, bakchodi, pagal, bawaal, faad diya). Strong gaali goes inside
  double braces in BOTH narration and speech, e.g. `{{bhenchod}}` / `{{भेनचोद}}`: the voice says it, a TV beep covers
  it and captions show `#@$%!`. Max 2 bleeps per reel, never in the hook (scene 1 must be clean, so platforms push it).
- Never repeat a joke, roast or catchphrase that appears in recent scripts. Do not reuse "Sabse crazy part?" or
  "Haan ya naa?"; invent fresh lines every time.

**Language: Hinglish.** Every scene has two versions of the same line, with the SAME number of words:
- `narration`: Roman Hinglish, shown as captions. e.g. `"Bhai, socho... yeh kis cheez se bana hai?"`
- `speech`: the same words for the voice, Hindi words in Devanagari, English words in Latin letters, plus emotion
  tags in square brackets for the ElevenLabs v3 voice: `[excited]`, `[laughs]`, `[whispers]`, `[sarcastic]`,
  `[shocked]`, `[sighs]`, `[curious]`. Use 1-2 tags per scene where they help. Tags do not count as words and are
  removed automatically for the free backup voice.
  e.g. `"[laughs] भाई, सोचो... ये किस चीज़ से बना है?"`. Numbers as Hindi words in speech (सात सौ), digits only in on_screen_text.
- Keep science words people know in English (NASA, Mars, black hole, gravity, star, planet). Avoid shuddh Hindi
  ("antariksh", "grah") and avoid long English sentences. Punctuation drives emotion: use "!", "?" and "..." on purpose.
- `delivery` per scene (excited / curious / shock / serious / question / normal) still matters for the backup voice;
  vary it and never use the same delivery three scenes in a row.
- on_screen_text and title_card: short Roman Hinglish or English in capitals ("PAHAAD JITNA BHAARI", "SABSE CRAZY PART").
- Upload text in Hinglish (Roman letters), hashtags in English plus 2 Hindi-audience tags (#hindi #spacefactshindi).

**Hook workshop (do this before writing anything else).** Write 5 different hook lines for the topic, then score
each 1-5 on: curiosity gap (viewer NEEDS the answer), specificity (a number, a name, a real thing), stakes or
"you" relevance, desi relatability, and scroll-stop shock. Use the highest total. Store all 5 with scores in
`"hook_options": [{"line": "...", "score": 21}, ...]` so the choice is visible. Strong patterns:
- secret/forbidden: "Earth ka ek secret chaand hai!"   - breaking + shock: "China ne asteroid ki mitti chura li!"
- you-in-danger / you-benefit: "Tumhare upar abhi ek rocket gira tha!"   - absurd number: "Ek chammach = ek pahaad"
- roast/opinion: "Sooraj ekdum overrated hai, bhai."   - countdown: "Sirf 8 din, phir aasmaan mein aag!"
Bad: generic questions ("Kya aap jaante hain..."), slow setups, anything that needs context.
- `hook_tag` (2-4 words, shown as a red sticker on the hook): an open loop that promises a payoff, e.g.
  "LAST FACT PAGAL HAI", "END MEIN TWIST", "3RD WALA SCARY". The promise must really be paid off in the reel.

**Trends and slang (make it feel like this week's internet, not a textbook).** Every night, search the web for
what is trending in India right now: viral Instagram/YouTube reel audios and dialogues, meme formats, Gen Z slang
going viral (e.g. "rizz", "aura farming", "delulu", "situationship", "red flag", "main character", "NPC", "cooked",
"it's giving", "no cap", "ate" - check which are hot this week; drop ones that feel old), TV/Bollywood/cricket
moments people are memeing, festivals and big events. Then:
- Use 1-2 trend references per reel, only where they fit the space fact naturally (e.g. "Earth ki rizz dekho,
  Chaand ka tukda bhi peeche peeche ghoom raha hai"). Never force a trend that does not fit; skip it instead.
- Use a trend as a phrase, joke or format idea only: never copy anyone's audio, video or exact long dialogue.
- Do not mock real private people. Public TV moments are fine to reference lightly, never insultingly.
- Record what you used: `"trends": [{"ref": "Anupamaa says rizz / aura farming", "source": "https://...",
  "used_in_scene": 4}]`. If nothing trending fits, use `"trends": []` and lean on evergreen desi humour.

**The first 2 seconds (most important):**
- Scene 1 = `role: "hook"`, max 8 words (Hinglish: 6-7, Hindi speech is slower), spoken in under 2.5 s. Lead with the single most shocking, specific claim.
  Patterns that work: a surprising number ("A day on Venus lasts longer than its year."), a threat or stake for the
  viewer ("You have 3 nights to see this."), breaking news ("NASA just found water where it shouldn't be."),
  a "you" scenario ("If you fell into Jupiter, this happens.").
- Never open with Yes/No/Maybe/So/Today/Hey/"Did you know"/"In this video", and never answer a previous reel.
- `title_card` = 2-4 BIG words that create curiosity (e.g. "IT'S SHRINKING", "3 NIGHTS LEFT"). It is readable
  on frame 1.
- Scene 1's picture must be the most striking image in the reel, bright and readable on frame 1 (never a dark or
  mostly black frame). A dramatic still photo with the automatic push-in beats a dull video clip.

**Seconds 2-5:** scene 2 explains why it matters to the viewer and opens a loop ("and scientists can't explain why",
"but the scary part is the last one"). Pay that loop off near the end.

**The body:** one idea per scene, 4-11 words per scene, max 12 words per sentence. Plain everyday words, no jargon
(if a term is needed, explain it in 3 words). Compare to things people know: football fields, cars, the size of India,
a human lifetime. Every 2-3 scenes add a new surprise. No filler, no "basically", no "fun fact".

**The ending:** last scene `role: "cta"`: one easy question viewers can answer in a word or emoji
("Would you watch it? Yes or no?", "Which planet should be next?"). `cliffhanger_question` holds that question.
No "part 2", "next episode" or "follow for more" in narration (the pill on screen already says it).

**Numbers & limits:** 70-105 spoken words, 9-15 scenes, 25-40 s total. Write numbers the way they are spoken in
narration; put punchy numbers in `on_screen_text` with `*highlight*` and `count` motion. on_screen_text <= 5 words,
never a copy of the narration. Vary motion and camera every scene.

**Accuracy:** round, well-established figures; "about"/"scientists think" for estimates. Space facts must be correct.

**Extra fields:** `"angle": "news" | "event" | "evergreen"`, `"sources": ["https://..."]` (required for news/event).
`links_to_previous` is not needed. Titles never contain part or episode numbers.

**Upload text (reach + comments; the channel is @cosmic_lifeee on both apps):**
- `youtube_title`: 40-65 characters, Hinglish, built as SEARCH KEYWORD + CURIOSITY GAP, e.g. "Tianwen-2 Ne Earth Ke
  Secret Chaand Ko Chhoo Liya? 🌙". Put the searchable name (Tianwen-2, Betelgeuse, NASA, ISRO, Geminids) in the
  first 4 words, one emoji max, a question mark or "!" at the end. Never lie or promise what the reel doesn't show.
  Don't add hashtags yourself: the pipeline appends 3 topic hashtags + #Shorts (max 100 chars).
- `instagram_caption` (Instagram shows ~2 lines before "more", so line 1 must stop the scroll):
  line 1 = the hook in 6-10 words + 1 emoji; blank line; 1-2 short lines that tease the twist plus one joke
  (don't give away the whole payoff); blank line; a COMMENT prompt with one-word answers
  ("Comment karo: A ya B? 👇", "1 word mein batao 👇"); then a SHARE prompt aimed at a person
  ("Send karo us dost ko jo ... 😂"). The pipeline adds the follow line and hashtags.
- `pinned_comment`: the question as a poll with 2-3 funny options plus your own cheeky answer, so people reply
  to argue, e.g. "Naam kya rakhein? A) Chhotu Chaand B) Kamo bhai C) Ex ka tukda. Mera vote C 😂 Tumhara?"
- `description`: line 1 = keyword sentence (what happened, who, when); 2-3 lines of facts; "Sources: ...".
- `hashtags` 8-12: 3 topic-specific (#tianwen2 #kamooalewa), 3 wide (#space #nasa #astronomy),
  3 desi/niche (#hindi #spacefactshindi #sciencehindi). Order matters: the first 3 go into the YouTube title.

**Visuals: it must never look like a slideshow.** Mix these in every reel (9-15 scenes):
- **NASA video (at least 2 scenes)**: `{"backend": "nasa", "media": "video", "query": "Sun solar flare SDO"}`
  plays a real moving NASA clip, cropped vertical. Good queries: "solar flare", "Earth views from ISS", "rocket
  launch", "Moon flyover", "Mars rover descent", "galaxy zoom", "aurora from space", "Jupiter Juno flyby".
  `preview_visuals.py` shows video candidates too: for the chosen one (column [0]) it shows the EXACT frame the
  scene starts on. If that frame is black, a title card, people talking, an aircraft, or anything off-topic, change
  `video_start` (or pick another clip) and re-run until it is right. Pin with `nasa_id`. Optional `"video_start": 12.5` (seconds)
  to skip intros/titles; default starts 30% in. `"fit": "contain"` for wide shots you want whole.
- **Claude animation (at least 2 scenes)**: `{"backend": "anim", "anim": {...}}` with on_screen_text null:
  - `{"type": "compare", "a": {"label": "EARTH", "size": 1, "look": "planet"}, "b": {"label": "SOORAJ", "size": 109,
    "look": "sun"}}` zoom-out size reveal (looks: planet, sun, moon, ring_planet, black_hole, circle; optional
    "color": "#E53935" per body, e.g. red for red giants). Use it for
    every size comparison, including desi ones (size relative diameter, real numbers only).
  - `{"type": "counter", "value": 1300000, "label": "EARTHS ANDAR"}` racing number, Indian grouping (13,00,000).
  - `{"type": "bars", "title": "SPEED (KM/H)", "unit": "km/h", "items": [{"label": "BIKE", "value": 100}, ...]}`
    up to 4 bars racing; put the shocking winner last.
- **Cartoon comedy (at least 3 scenes, the shareable part)**: `{"backend": "cartoon", "cartoon": {...}}` with
  on_screen_text null. Space objects become cartoon characters with faces, acting out the joke in the narration.
  Characters (`who`): earth, moon, sun, mars, asteroid, saturn, black_hole, alien, astronaut, comet, emoji.
  Moods: happy, laugh, shock, angry, love, smug, sad, cool, scared, dizzy (`"then"` = mood after half-way).
  - `{"type": "talk", "cast": [{"who": "earth", "mood": "cool", "say": "Main hoon hi aisi"},
    {"who": "asteroid", "mood": "love", "say": "Haaye!"}]}`: 1-2 characters with speech bubbles; mouths move with the voice.
  - `{"type": "chase", "a": {"who": "asteroid", "mood": "love", "say": "Jaanu ruko na!"}, "b": {"who": "earth",
    "mood": "scared", "say": "Peecha chhod!"}}`: A chases B (clingy orbits, things following, escaping).
  - `{"type": "boom", "a": {...}, "b": {"who": "moon", "then": "dizzy"}, "text": "DHISHOOM!", "debris": {"who":
    "asteroid", "mood": "shock", "say": "Byeee!"}}`: crash with comic burst, shake, chunk flying off (impacts).
  - `{"type": "reaction", "who": "sun", "mood": "laugh", "text": "BRUH"}`: one big face reacting (or `"say"`).
  Bubble lines are the punchline the narrator does NOT say (1-4 words, desi, cheeky): the narration states the
  fact, the characters roast it. Think of it like a meme cartoon your friend would forward.
- **Googly face on a real photo (1 scene)**: add `"face": {"mood": "shock", "x": 0.5, "y": 0.55, "size": 0.22}`
  and `"camera": "still"` to a NASA photo of one round object (Moon, Sun, planet, `fit: contain`); the face
  talks with the voice. Check in the preview frames that the face sits on the object; adjust x/y/size.
- **Reaction stickers (2-3 per reel)**: scene field `"sticker": {"kind": "laugh", "text": "Amazon se slow"}`
  pops a die-cut sticker mid-scene with a pop sound. Kinds: the moods above (emoji faces), skull, fire, eyes.
  Text 1-3 words, Gen Z/desi ("BRUH", "SUS", "KYA?!", "ROAST HO GAYA"). Optional "at" (0-1 of the scene), "x", "y".
  Put them on punchlines, not on cartoon scenes.
- **NASA photo**: `{"backend": "nasa", "query": ...}` for specific objects (`"fit": "contain"` for whole planets).
- **Stock video**: `{"backend": "stock", "query": "mumbai traffic jam"}` (Pixabay/Pexels, free licence) for desi
  comedy cutaways when a key is configured; otherwise it falls back to an animated background, so keep it to 1-2.
- Never use movie clips, Bollywood scenes, celebrity footage, memes made by others or any non-free footage.

**Sound effects**: optional scene `"sfx"`: `boom` (big reveal), `scratch` (record scratch: "ruko zara..." moments,
punchline setups), `pop` (quick joke beat), `ding` (answer/quiz), `riser` (builds into the next scene), `boing` (silly cartoon spring), `whistle` / `whistle_up` (slide whistle), `none`. Cartoon scenes and stickers add their own effects automatically.
Default: hook=boom, twist=scratch, cta=ding. Use 2-4 effects per reel, on the jokes and reveals.
Fast camera moves (zoom_in on the hook).

## 4. Validate
`build_video.py --script scripts/episode_{N}.json --validate-only`. Fix every error and every warning you reasonably can,
especially hook warnings.

## 4b. Pictures
`preview_visuals.py --script scripts/episode_{N}.json`, open `build/preview/ep_{N:03d}_visuals.jpg` with the Read tool,
make sure column [0] of each row matches the narration. Pin better ones with `"nasa_id"` or rewrite the query. No
podium photos, logos, charts, people in offices or off-topic shots. The hook picture must be dramatic.

## 5. Record it
Append the reel to `series_history.json` (`status: "scripted"`, `output_file: null`, plus `angle`).

## 6. Render (local runs only; the 4 AM cloud task skips this, GitHub renders)
`build_video.py --script scripts/episode_{N}.json`. If runtime warnings say under 25 s or over 40 s, or the hook runs
over 2.5 s, fix the narration and re-render with `--force`.

## 7. Report
Output file, runtime, topic type, and the hook line.
