# Nightly reel task (runs in Claude's cloud at 4 AM India time)

You write the scripts only. GitHub Actions renders and publishes them.
In this cloud environment, run Python with this prefix instead of `uv run`:

`uv run --no-project --python 3.12 --with-requirements requirements-cloud.txt`

1. Read `CLAUDE.md`, `config.yaml`, `series_history.json` and `claude-commands/next-episode.md` (the full playbook).
2. If any entry has `status: "failed"`, fix its script if the error is caused by the script, set its status to
   `"scripted"`, remove its `error` field, push to `main`, and stop. Write no new reels that night.
3. If any entry has `status: "scripted"`, it is still waiting to render. Stop without changes.
4. Otherwise write 2 new standalone reels by following steps 1 to 7.3 of `claude-commands/next-episode.md`.
   Quality matters more than speed: take your time, this is the only work you do tonight.
   - Do the full deep dive in step 2 (at least 6 WebSearch queries, WebFetch the best pages): space news of the
     last 7 days, sky events of the next 14 days visible from India, what India is talking about this week, and
     trending reel formats/slang. Today's date is in your system reminder; use it.
   - Use two DIFFERENT formats, neither used in the last 3 reels. Score topics (step 3) and hooks (step 5a).
   - Verify facts and dates in 2 reputable sources and list them in `sources`.
   - Do the self-review (step 5g) honestly; rewrite until the total is at least 32/40. A reel that only states
     facts, ends with "comment karo / ek word mein batao", or has an A/B/C pinned comment is a failure.
   - Run validation with `build_video.py --validate-only` and the picture check with `preview_visuals.py`.
   - Do NOT run the full render.
   If NASA cannot be reached and the pictures cannot be checked, stop, push nothing, and report that the
   environment must allow `images-api.nasa.gov` and `images-assets.nasa.gov`.
5. Commit only `scripts/episode_*.json` and `series_history.json`, then push directly to the `main` branch.
   If the push is rejected, run `git pull --rebase origin main` and push again.
6. Report the episode numbers, topic type, hook lines, and the sources used.
