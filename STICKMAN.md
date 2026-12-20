# Splendid moment — Stickman "X vs Y vs Z" Shorts (CURRENT FORMAT since 2026-12-16)

Daniel switched the channel to this format on 2026-12-16. The old "Why X" format (CLAUDE.md story formula, Blender) is retired — do not make it any more.
First Short: s001 "Motivation vs Habit vs Obsession: 365 Days on One Bar" (stickman/render.py is its working code).

## The format (never break these)
**2026-12-20 weekly review: CLAUDE.md "Growth rules — STICKMAN format" S1–S3 override the timings, opening and topic order below (30–32 s, "WHO QUITS FIRST?" on frame 1, relatable actions first).**
1. LOOK: near-black background, soft vignette, slow dust specks. White stickmen, thick round lines (~14 px design), round heads. ONE simple set for the action (bar, slope, water line, road, stairs...), lit by 2-3 warm spotlights from below. Nothing else on screen.
2. CAST: exactly three stickmen, one per word, three lanes. The third (extreme) one has a red glow (blurred red copy behind the white lines) that grows over time.
3. COUNTER HUD at top: big "DAY N" title, a small unit line (e.g. "TOTAL PULL-UPS", "METERS CLIMBED", "KM SWUM"), three columns with the word and a number counting up in real time. Third label red. A quitter's counter freezes and turns grey.
4. TIME JUMPS: DAY 1 (~12 s) -> black "30 DAYS LATER" card (1.5 s, fades) -> DAY 30 (~8 s) -> "100 DAYS LATER" -> DAY 100 (~8 s) -> "365 DAYS LATER" -> DAY 365 (~7 s). Character 1 gives up early (stops/sits/sinks), character 2 keeps going slower, character 3 never stops and wins. At most one short thought line per day segment, bottom centre.
5. QUESTION: last ~3.5 s, scene darkens and "WHICH ONE / ARE YOU?" with YOU in red, holds.
- 38-45 s, 30 fps, 720x1280, smooth eased motion, limbs really move, idle breathing, no jitter, no overlapping text, everything big enough for a phone.
- Sound: original phonk beat from stickman/music.py (synthesized, no copyrighted music). Pass the card times as cuts so the beat drops out on each "DAYS LATER" card and hits back.
- Numbers must be plausible for the action (no absurd values).

## Daily steps
1. Pick the next unused row from STICKMAN_TOPICS.md (skip anything in stickman/EPISODES.md). Never repeat the same action two days in a row; vary sets (bar, mountain, boulder, ocean, stairs, road, snow, rope, digging...).
2. mkdir stickman/shorts/sNNN-<slug>/ and copy stickman/render.py there. Change: NAMES, unit line, the set drawing in make_bg(), the pose functions for the new action (write real motion: climbing, pushing, swimming, running...), DAYS numbers/rates, THOUGHTS, title. Keep the HUD, cards, glow, question and render/preview code.
3. `python3 render.py --preview` -> LOOK at out/preview.jpg; also render 6-8 stills around the quit moment and each segment start. Fix anything broken (cut-off limbs, overlapping text, characters floating, pose glitches). Then `python3 render.py`.
4. `python3 ../../music.py 43 out/music.wav <NNN> "12:13.5,21.5:23,31:32.5"` (use your actual card times and duration), then
   `ffmpeg -i out/short.mp4 -i out/music.wav -c:v copy -c:a aac -b:a 128k -af loudnorm=I=-14:TP=-1.5 -shortest out/final.mp4`. Must be < 8 MB.
5. Commit code + preview.jpg to main (never commit out/*.mp4). Put final.mp4 on the media branch as stickman.mp4 (overwrite) and push. raw.githubusercontent.com caches the branch URL, so upload from the COMMIT-SHA URL: https://raw.githubusercontent.com/didoko69/splendid-moment-/<media-commit-sha>/stickman.mp4 — check it returns 200 and the right size.
6. Upload with Zapier YouTube upload_video, connection 026a2672-413f-8a8e-810d-bf98c639c923 ONLY: title "<X> vs <Y> vs <Z>: <challenge>" (e.g. "Comfort vs Effort vs Obsession: 365 Days Up One Mountain"), description starting with "Which one are you? Be honest in the comments 👇" + one line + "#shorts #motivation #discipline #mindset #selfimprovement", tags, privacy public, category 22, made_for_kids false, default_language en, notify_subscribers true. No thumbnail.
7. Append `sNNN | date | title | https://youtube.com/shorts/<id> | length, action` to stickman/EPISODES.md, push, email Daniel (Zapier Gmail, didoko289@gmail.com, subject "✅ Splendid moment: <title>").
