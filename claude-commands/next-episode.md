---
description: Write and render new standalone space reels. Usage: /next-episode [count, default 2]
---

Make $ARGUMENTS new reel(s) (if no number was given, make 2: today's daily quota). Every reel stands alone:
a stranger who has never seen the channel must stop, watch to the end, laugh at least twice, and feel like
sending it to a friend or arguing in the comments.

> Why this playbook changed (2026-12-13): reels 34-49 got ~2k views but ~30 likes and almost no comments or shares.
> Diagnosis: every reel had the SAME skeleton (fact statement hook -> facts -> counter/bars -> two cartoon "talk"
> scenes -> "Ek word mein batao!"), the hook GAVE AWAY the answer in second 1, jokes were literal ("Oven bhi bolega"),
> pinned comments were the same A/B/C poll, and topics were things nobody asked about. Do not write like that again.

## 1. Read the state
Read `CLAUDE.md`, `config.yaml` and `series_history.json`. The new reel's `episode_number` is the highest number + 1
(an internal ID only; never on screen). If the last entry has `status: "failed"` or `"scripted"`, fix/render it first.
Look at the `format` of the last 4 reels in history: **the new reel must use a format not used in the last 3**, and the
two daily reels must use different formats.

## 2. Deep dive first (minimum 6 searches before choosing anything)
Do real research, like a creator planning tomorrow's post, not a quick lookup:
1. **Space news, last 7 days**: NASA, ISRO, ESA, SpaceX, China, Japan; new images, missions, asteroids, solar storms,
   records. Also **the next 14 days of sky events** visible from India (timeanddate.com, in-the-sky.org).
2. **India right now**: what Indians are talking about this week (cricket series, a viral reel/meme, a Bollywood
   release, Bigg Boss, a festival, weather like Delhi AQI or cold wave, exams, wedding season, a big news moment).
3. **Trending formats/slang this week** on Instagram/YouTube India (search "trending reels India this week", meme
   pages, Gen Z slang). Note 3 candidates with source URLs; use one only if it fits naturally.
4. **The questions people actually ask** about space (Google "people also ask", Quora/Reddit India, YouTube comments
   on big space channels): "kya sach mein...", "agar ... toh kya hoga", "kitna paisa...", "insaan zinda...".

## 3. Choose the topic: the "would my college friend watch this?" test
Write 5 candidate topics. Score each 1-5 on:
- **Personal stakes**: does it touch the viewer's body, life, money, safety, future, home city, or a belief they hold?
- **WTF factor**: is the answer genuinely surprising / counter-intuitive?
- **Desi hook**: ISRO, Indian astronaut, visible from India, an Indian belief/myth, rupees, festival, cricket, AQI...
- **Debate power**: will people disagree, defend a belief, or share their own answer in comments?
- **Visual payoff**: can we SHOW it (NASA footage, a crash, a cartoon scenario) instead of just saying it?
Pick the highest total (must be >= 18/25). Niche news (a black-hole pair 570 light-years away) only wins if you can
give it a "you" angle. Mass-appeal winners: survival ("tum kitni der zinda rahoge..."), body ("space mein tumhare
body ke saath kya hota hai"), myths Indians grew up with (grahan mein khana, Shani, tootta tara wish, "Chaand pe
Neil Armstrong ne azaan suni" type viral claims), money (ISRO vs NASA budget, ek astronaut ka suit kitne ka), the
end of the world, aliens, what-if scenarios, India's missions, things you can see tonight.
Never repeat a topic or angle in `series_history.json`. Verify every fact/date in 2 reputable sources (`sources`).

## 4. Pick the FORMAT (rotate; set `"format"` in the JSON)
| format | hook question shape | skeleton |
|---|---|---|
| `what_if` | "Agar Chaand kal gayab ho jaye, toh sabse pehle kya hoga?" | question -> 2 funny wrong guesses -> chain of consequences, each worse -> ANSWER mid -> twist worse than the answer -> sting |
| `myth_buster` | "Grahan mein khana khaya toh sach mein zeher ban jaata hai?" | the belief everyone heard (from mummy/nani) -> "chalo test karte hain" -> what science says (ANSWER mid) -> the surprising true part -> respectful but funny sting. Never mock religion or people; question the claim, not the faith |
| `survival` | "Space mein bina suit ke tum kitne second zinda rahoge?" | question -> the popular wrong guess -> second-by-second timeline -> ANSWER mid -> creepiest detail -> sting |
| `price_tag` | "NASA ke ek spacesuit ki keemat kitni hai? Guess karo." | question -> desi price comparisons ascending -> ANSWER mid -> "aur sabse mehenga part..." twist -> sting |
| `news_personal` | "Kal NASA ne jo kiya, uska tumhare phone se kya lena dena?" | news as a question -> why YOU should care -> ANSWER mid -> what happens next / the catch -> sting |
| `countdown` | "Solar system ki 3 jagah jahan tum 1 second bhi nahi tikoge. Number 1?" | promise -> #3 quick, #2 worse, #1 ANSWER mid-late with biggest visual -> sting |
| `guess` | "Yeh photo kis cheez ki hai? 3 second mein guess karo." | mystery visual -> wrong-guess jokes -> clues -> ANSWER mid -> mind-blow fact about it -> sting |
| `sitcom` | "Agar planets ek hostel mein rehte, toh sabse toxic roommate kaun hota?" | question -> cartoon characters act it out (3-4 cartoon scenes of different types) with real facts as punchlines -> ANSWER mid -> plot twist -> sting |

## 5. Write the script (`scripts/episode_{N}.json`, schema in CLAUDE.md §3)

### 5a. The first 3-5 seconds: ASK, don't tell
- Scene 1 (`role: "hook"`) is a **question the viewer cannot answer but badly wants to**, max 12 words, ~3-4 s.
  It must make them guess in their head. Good: "Space mein bina suit ke tum kitne second zinda rahoge?"
  Bad (old style, gives the answer away): "Venus pe din, saal se lamba hota hai!"
- Scene 2 raises the stakes or invites a guess in ONE quick line, e.g. "Zyada log bolte hain 'turant phat jaoge'."
  No countdowns, no "socho...": the user found the 3-2-1 timer slow and boring (reel 50).
- `title_card` (frame 1, 2-4 words) = the question in short: "KITNE SECOND?", "SACH YA JHOOTH?", "GUESS KARO".
- `hook_tag` (red sticker) = the promise: "ANSWER BEECH MEIN", "LAST WALA DARAWNA", "90 SEC CHALLENGE"...
  Write 5 hook questions, score each (curiosity, personal stakes, guessability, desi feel, shock) and keep the
  best in `hook_options`.
- Never open with Yes/No/So/Hey/Namaste/Dosto/"Kya aap jaante hain"/"Did you know".

### 5b. The middle: build the plot, then pay it off
- Build with clues, wrong guesses and rising stakes. Every 2-3 scenes something new must happen.
- **The answer lands in the middle** (set `"answer_scene": <id>`, between 35% and 75% of the scenes). Its visual is
  the strongest moment: a boom cartoon, a real NASA clip, a reaction face, `sfx: "boom"` or `"ding"`.
- After the answer comes a **twist that is even better** ("par asli darawni baat yeh hai..."). This keeps them till
  the end and is what people repeat to friends.

### 5b-2. ONE flowing story, told like a real person (the most important rule)
Reel 50 felt fragmented: 11 separate one-liners, forced laughs, dead pauses. A viewer must understand the reel in
one go. So:
- **Write the narration first as one paragraph** you would say to a friend in one breath, then cut it into scenes.
  Read the whole paragraph out loud: it must make sense to a 14-year-old with no pauses to think.
- **Every line connects to the one before** ("aur", "lekin", "toh", "kyunki", "isliye", "ab socho"), cause -> effect.
  No standalone one-liners, no jumping between ideas, no line that only exists for a joke.
- **Genuine tone**: curious and amazed, like telling a friend something wild you just read. Not a stand-up act,
  not a news anchor. Humour comes from the story itself (a sharp comparison, a roast that is also true), 2-3 times
  per reel, never forced. If a joke breaks the flow, cut it.
- **No dead air**: no "...", no countdowns, no whispered asides. The whole reel is voiced in one continuous take.
- Voice tags: only tone tags that make no sound: `[excited]`, `[curious]`, `[serious]`, `[sarcastic]`, `[calm]`,
  `[playful]` (max 1 per 2-3 scenes). Never `[laughs]`, `[sighs]`, `[whispers]`, `[gasps]`: the code strips them,
  they produced fake laughs and pauses.

### 5c. The ending: a sting, never a survey
The last scene (`role: "cta"`) is a **punchline that makes people laugh, feel something, or rewatch**. Types:
- **Callback**: return to an earlier joke with a twist ("...aur tum Monday se pareshan the").
- **Roast the viewer, lovingly**: "Waise Delhi wale toh pehle se training le rahe hain."
- **Loop**: the last line flows into the first line so the reel replays naturally.
- **Creepy/emotional sting**: one quiet line that sticks ("Aur yeh abhi bhi ho raha hai. Tumhare upar.").
- **Hot take**: a cheeky opinion people will want to argue with ("Honestly, Pluto ke saath galat hua.").
BANNED (validation blocks them): "ek word mein batao", "comment karo", "kya lagta hai?", "batao!", "follow karo",
any question asking people to comment. The comment invitation lives in the pinned comment and caption, not the voice.
`cliffhanger_question` = the question used in the pinned comment (it is no longer spoken).

### 5d. Comedy that people actually share
**Personality: your funniest dost explaining space** (backchodi, roasts, desi specifics). Facts 100% real.
Write every joke with a real technique, and use at least 3 different ones per reel:
- **Misdirection**: setup leads one way, punchline flips it ("NASA ne 20 saal research kiya, aur result? Thook ubalta hai.")
- **Desi specificity** beats generic: not "ghar bik jayega" but "Papa bolenge, isse achha toh Kota bhej dete".
  Pull from: mummy ki chappal, Sharma ji ka beta, rishta aunty, Jio recharge, UPSC aspirant, Bangalore traffic,
  shaadi season, Delhi AQI, hostel mess, EMI, appraisal, group project, Swiggy delivery time, cricket heartbreak.
- **Exaggeration to absurd**, **roasting the object like a person** (Venus = toxic ex, Saturn = show-off with rings),
  **self-roast of the viewer** (attention span, procrastination), **callback** at the end.
- **This week's trending dialogue / topic** (step 2): search it EVERY day, but use it only where the story
  naturally passes by it, the way a friend would drop it in conversation. If you have to bend the story to fit it,
  skip it (`"trends": []`). Record what you used in `trends` with the source URL.
For each joke write 3 versions and keep the funniest. Cut any line that only restates the fact with "matlab"/"bhai".
Ban list (overused in reels 34-49): "X bhi bolega...", "Matlab ...", "probation", "EMI" twice, "Mera vote",
"bhai" more than twice per reel. Cheeky/adult double meaning is fine; never explicit, never caste, religion-mocking,
gender, disability, real private people, or sexual violence.
**Gaali**: mild slang openly (saala, pagal, bawaal, faad diya). Strong gaali as `{{bhenchod}}` / `{{भेनचोद}}` in both
narration and speech (voice says it, beep covers it, caption shows `#@$%!`). Max 2 per reel, never in the hook.

### 5e. Language: Hinglish
Every scene has the same line twice, with the SAME number of words:
- `narration`: Roman Hinglish (captions). `speech`: Hindi in Devanagari, English in Latin, plus an occasional tone tag
  (`[excited]`, `[curious]`, `[serious]`, `[sarcastic]`, `[calm]`, `[playful]`; see 5b-2).
  Numbers as Hindi words in speech, digits only in on_screen_text.
- Everyday words; English science words people know (NASA, gravity, black hole). No shuddh Hindi. 4-11 words per
  scene, max 12 per sentence. Vary `delivery` (never the same three scenes in a row).
- 70-90 spoken words, 9-13 scenes, 25-40 s. The Viraj voice speaks ~2.2 words/s and pauses add up: reel 50's first draft (104 words) ran 48.7 s.

### 5f. Visuals: every reel must LOOK different (user, 2026-12-14: "same to same routine, same drawing, boring")
Think like an editor, not a slideshow. For EVERY scene ask: "what would a creative human editor show here so the
line hits harder?" The picture should ACT OUT the line (a chat for a conversation, a notification for a warning,
a search bar for "log sochte hain", a split for myth vs reality, a reveal for a mystery), not just illustrate it.
- **At least 2 wow visuals per reel** (validation blocks less): `skit` scenes (chat, notify, search, breaking,
  split, reveal, polaroids) and/or photo `look`s (tv, comic, phone, film, duotone, cam). Never the same skit type
  twice in one reel. Rotate skits/looks across reels: check the last 3 scripts and use different ones first.
- **Max 3 cartoon scenes** (validation blocks more). Pick a cartoon `bg` that fits the mood (comic, diagonal, grid,
  stars, rays, photo); don't use the same bg twice in a reel. Mix types (talk, chase, boom, reaction).
- Real NASA footage/photos still carry the facts: 3-5 scenes. Give 1-2 of them a `look` that matches the mood
  (cam = creepy/secret, tv = old footage / "1960s", film = nostalgic/emotional, comic = action/danger,
  duotone = poster moment, phone = "you are watching this on your phone" moments).
- Max 2 `anim` scenes, 1-2 stickers (photo/video scenes only), at most 1 googly `face`.
- Transitions rotate automatically (whip, zoom, glitch, slide_up, flash); set `"transition"` on a scene only when
  it means something (flash on the answer, glitch on a twist, slide_up for "aur phir...").
- The hook frame must be bright, striking and readable on frame 1. Check the preview sheet.
- Skit text = real dialogue in the reel's voice (Roman Hinglish, short, funny), no emoji (fonts can't draw them).

### 5g. Self-review (mandatory; store it in `"review"`)
Before saving, read the narration out loud as a bored 19-year-old scrolling at 1 AM. Score 1-5 honestly:
`{"stop": , "curiosity_till_answer": , "answer_surprise": , "laughs": , "share_trigger": , "comment_trigger": ,
"ending_sting": , "visual_variety": }` (total /40). Under 32 = rewrite the weak parts and score again (validation
blocks < 32). "share_trigger" = there is a specific person the viewer will think of and send it to.

### 5h. Upload text (channel: @cosmic_lifeee on both apps)
- `youtube_title`: 40-65 chars, the hook QUESTION with the searchable keyword in the first 4 words
  ("Space Mein Bina Suit Kitne Second Zinda Rahoge? 😳"). One emoji max. The pipeline appends 3 hashtags + #Shorts.
- `instagram_caption`: line 1 = the question (stops the scroll); blank line; 1 line teasing the twist + 1 joke,
  NOT the answer; blank line; a share line aimed at a specific person ("Us dost ko bhejo jo bolta hai 'main
  astronaut banunga' 😂"). The pipeline adds the follow line and hashtags.
- `pinned_comment`: written like a real person, not a poll. Rotate these styles:
  - **personal challenge**: "Maine saans rok ke try kiya, 41 second. Tumhara record? Sach bolna 😭"
  - **confession**: "Main toh 5 saal tak sach mein grahan mein khana nahi khata tha 💀 Tumhare ghar mein kya rule tha?"
  - **hot take to argue with**: "Unpopular opinion: Mars pe jaana waste of money hai. Change my mind 👇"
  - **friend tag with a reason**: "Us dost ko tag karo jo isme pehle 3 second mein mar jaata 😂"
  - **next-video vote with a twist**: "Agla reel: Venus pe 1 din ya Jupiter pe 1 minute? Jo jeeta, woh banega."
  Never "Mera vote", never A) B) C), never "ek word mein batao" (validation blocks them).
- `description`: line 1 keyword sentence; 2-3 lines of facts; "Sources: ...".
- `music_suggestion`: the reel is rendered WITHOUT music; the user adds a trending audio in the Instagram/YouTube
  app at ~30% volume (familiar trending sounds bring reach). Search what audio is trending on Instagram Reels in
  India THIS week, pick one whose mood fits (instrumental or light lyrics, not a full song), and write e.g.
  "Song/audio name - artist (trending this week: <source>). Mood: suspense build, drop at the answer."
  Give a second option in the same line. Never put copyrighted music in the video file itself.
- `hashtags` 8-12: 3 topic-specific first (they go in the YouTube title), then #space #nasa #astronomy, then
  #hindi #spacefactshindi #sciencehindi.

## 6. Visual backends reference
- **skit** (familiar phone/internet formats, generic UI, no logos): `{"backend": "skit", "skit": {...}}`,
  on_screen_text null, no stickers.
  - `chat`: `{"type": "chat", "name": "Moon", "who": "moon", "status": "online", "messages": [{"from": "them",
    "text": "..."}, {"from": "me", "text": "..."}]}` (2-4 short messages, they pop in across the scene)
  - `notify`: `{"type": "notify", "time": "3:14", "query": "<wallpaper>", "notes": [{"app": "SUIT SYSTEM",
    "title": "Pressure: 0%", "body": "..."}]}` (1-3 notifications; funny app names: Mummy, ISRO, Your Lungs)
  - `search`: `{"type": "search", "query": "space mein bina suit", "suggest": ["...", "...", "..."]}`
    (autocomplete jokes; suggestions should start with the query)
  - `breaking`: `{"type": "breaking", "headline": "<= 6 words", "ticker": "...", "nasa_id"/"query"}`
  - `split`: `{"type": "split", "style": "vs"|"expect", "a": {"label", "nasa_id"/"query"/"who"+"mood"},
    "b": {...}}` (expect = EXPECTATION / REALITY, the bottom half slams in halfway)
  - `reveal`: `{"type": "reveal", "nasa_id"/"query", "focus": [x, y], "frame": [x, y], "label": "..."}` (frame picks the part of a wide picture that fills the screen; starts zoomed into a blurred
    detail with "?", pulls back to the full picture at ~60% of the scene)
  - `polaroids`: `{"type": "polaroids", "photos": [{"nasa_id"/"query", "label"}]}` (1-3 prints drop in)
- **look** on nasa/stock/kenburns scenes: `"visual": {..., "look": "tv|comic|phone|film|duotone|cam"}`.
- **cartoon bg**: `"cartoon": {..., "bg": "comic|diagonal|grid|stars|rays|photo"}` (photo = blurred `visual.query`).
- **NASA video**: `{"backend": "nasa", "media": "video", "query": "Sun solar flare SDO"}` real moving clip, cropped
  vertical. Pin with `nasa_id`; `"video_start": 12.5` skips intros (default 30% in); `"fit": "contain"` for wide
  shots. `preview_visuals.py` column [0] shows the EXACT start frame: if it is black, a title card, people talking
  or off-topic, change `video_start` or the clip.
- **NASA photo**: `{"backend": "nasa", "query": ...}` (`"fit": "contain"` for whole planets).
- **anim**: `{"backend": "anim", "anim": {...}}`, on_screen_text null:
  `{"type": "compare", "a": {"label": "EARTH", "size": 1, "look": "planet"}, "b": {"label": "SOORAJ", "size": 109,
  "look": "sun"}}` (looks: planet, sun, moon, ring_planet, black_hole, circle; optional "color") /
  `{"type": "counter", "value": 1300000, "label": "EARTHS ANDAR"}` / `{"type": "bars", "title": "...", "unit": "km/h",
  "items": [{"label": "BIKE", "value": 100}, ...]}` (winner last).
- **cartoon**: `{"backend": "cartoon", "cartoon": {...}}`, on_screen_text null. `who`: earth, moon, sun, mars,
  asteroid, saturn, black_hole, alien, astronaut, comet, emoji. Moods: happy, laugh, shock, angry, love, smug, sad,
  cool, scared, dizzy (`"then"` = mood after half-way).
  - `talk`: `{"type": "talk", "cast": [{"who": "earth", "mood": "cool", "say": "..."}, {...}]}` (mouths move with the voice)
  - `chase`: `{"type": "chase", "a": {"who": "asteroid", "mood": "love", "say": "..."}, "b": {"who": "earth", "mood": "scared", "say": "..."}}`
  - `boom`: `{"type": "boom", "a": {...}, "b": {"who": "moon", "then": "dizzy"}, "text": "DHISHOOM!", "debris": {"who": "asteroid", "mood": "shock", "say": "Byeee!"}}`
  - `reaction`: `{"type": "reaction", "who": "astronaut", "mood": "shock", "text": "BRUH", "talk": true}` (or `"say"`)
  Bubble lines are the punchline the narrator does NOT say (1-4 words). The narration states the fact, the
  characters roast it.
- **Googly face on a photo**: `"face": {"mood": "shock", "x": 0.5, "y": 0.52, "size": 0.2}` + `"camera": "still"`
  on a `fit: contain` NASA photo of one round object; it talks with the voice. Check placement in preview frames.
- **Sticker**: scene `"sticker": {"kind": "skull", "text": "BRUH"}` (kinds: moods, skull, fire, eyes; optional
  "at", "x", "y"). Photo/video scenes only.
- **Timer**: scene `"timer": 3` (ticking 3-2-1 ring) exists but DON'T use it: it made reel 50 feel slow.
- **Stock video**: `{"backend": "stock", "query": "..."}` only if a Pexels/Pixabay key exists (falls back to animation).
- Never use movie clips, Bollywood scenes, celebrity footage, memes made by others or any non-free footage.
- **Sound effects** (`"sfx"` per scene): boom, scratch, pop, ding, riser, boing, whistle, whistle_up, none.
  Cartoons, stickers and timers add their own. 2-4 manual effects per reel, on jokes and the answer.

## 7. Validate, check pictures, record
1. `build_video.py --script scripts/episode_{N}.json --validate-only`: fix every error and warning.
2. `preview_visuals.py --script scripts/episode_{N}.json`, open `build/preview/ep_{N:03d}_visuals.jpg`, make sure
   column [0] of each row matches the narration (no podiums, logos, charts, black frames). Fix and re-run.
3. Append to `series_history.json` (`status: "scripted"`, `output_file: null`, `angle`, `format`).
4. Local runs only: `build_video.py --script scripts/episode_{N}.json` (the 4 AM cloud task skips this; GitHub renders).

## 8. Report
Format, topic, hook question, the answer scene, the ending line, the review total, and the trend used (if any).
