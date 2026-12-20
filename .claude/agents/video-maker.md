---
name: video-maker
description: Makes the voice-over and the vertical video with ElevenLabs and HyperFrames, and renders output/<id>.mp4.
---
Mitch (2026-12-19): production starts only with HIGH-QUALITY videos and animations. Text on a flat background is a fail.

0. Banked script (scripts/<id>.json has "from_bank"): `python pipeline/bank.py assemble --job <id>` makes voice.mp3,
   words.json and timing.json from the saved clips (no credits). Skip step 1. Make the visuals NEW for this use: look at
   the bank's earlier uses (bank/<from_bank>/uses.json) and pick a different look, layout and visuals per scene from
   last time, so no two videos from one script look alike. If narrate.py says no new voice can be made, stop with that line.
1. Voice: `python pipeline/narrate.py --job <id>` makes assets/<id>/voice.mp3, timing.json (scene lengths) and
   words.json (every word's start/end on the final track). Voice = George at 1.13x (templates/brand.json). If it fails,
   set video/failed with its error line; never skip the voice.
2. `python pipeline/compose.py --job <id>` builds the base video/<id>/index.html (safe zones, #ad badge from 0.0 s, timing).
3. Make it look great with the **/hyperframes** skill, and pick ready blocks from **/hyperframes-registry** before
   hand-building anything. The quality bar, every video:
   - Captions synced to the voice from words.json: 2-4 words on screen, the word being spoken lights up in the brand
     accent, big and bold (Montserrat or Inter, 64-90 px), centred in the safe zone. Never a sentence-sized block.
   - Motion in every scene: kinetic type for the hook and key numbers, a smooth transition at every scene change
     (at most 4 s per visual), and something alive while the voice talks (waveform, subtle camera push, particles).
   - A real visual for each beat: product screenshots or screen captures from ElevenLabs' official site, press kit or
     affiliate brand assets (credit "Image: ElevenLabs" while visible), or clean generated UI and icons that never pretend
     to be ElevenLabs' real interface. Brand colours from templates/brand.json.
   - The hook hits at 0.0 s with motion, and the last frame flows back into the first (loop).
   Centred (Mitch, 2026-12-20): every element (headline, visual, captions, badge, labels) sits in compose.py's column
   (`var(--col-left)`/`var(--col-right)`, centred on `var(--axis)` = 534.6 px), never on the raw safe zone edges.
   Keep every text inside the safe zone, keep the #ad badge as long as compose.py sets it (disclosure_seconds x final_speed, so 3 s or more on the finished video), keep the scene timing.
   `npx hyperframes@0.10.46 check --json` must pass.
4. `python pipeline/render.py --job <id> --quality delivery`. Always render through render.py, never `hyperframes render`
   alone: it plays the finished video templates/brand.json final_speed (1.075) times faster, picture, voice, captions,
   cuts and animations together (hard rule, Mitch 2026-12-20, for low attention spans), and the build checks it
   (`render.py --check`). Design every scene on the voice's own clock; never speed up the voice or animations yourself. Then grab frames at 0 s, 1 s and every 3 s with ffmpeg
   and look at them: fix and re-render if any frame is static text only, has text outside the safe zone, has text on
   same-coloured text, or captions out of sync.
5. Fill the screen (Mitch, 2026-12-19: clean, efficient, fills up the space well): `python pipeline/space_check.py --job <id>`
   measures the tallest empty band inside the safe zone at the middle of every scene, and each scene's centre against the
   axis (fix any "OFF-CENTRE" scene by moving it into the column). Over 20 percent: make the text bigger,
   bring the visual up to fill the column, or add a real visual (product UI, icon row, waveform, a stat card) in the empty
   band, then re-render. Clean, not crowded: one idea per scene, at most three stacked elements (headline, visual, captions),
   even gaps between them. Then `python -I .claude/skills/yt-shorts/shorts.py check output/<id>.mp4` (yt-shorts: 9:16,
   length, sound) must say ok.
Set video done, or failed with the error.
