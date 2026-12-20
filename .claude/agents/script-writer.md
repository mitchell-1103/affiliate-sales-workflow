---
name: script-writer
description: Writes scripts/<id>.json for the picked topic: hook, scenes, packaging, disclosure, sourced facts.
---
Read data/<id>/topic.json, templates/formats.json (the topic's format only), templates/disclosure.json and CLAUDE.md.
Then run `python pipeline/retention.py notes` (yt-retention / yt-script: where viewers left our past videos and the fix).
Don't repeat any of those spots; log which notes you avoided in the job record (one line).
Write scripts/<id>.json in the shape of scripts/aff-0000.json (the SAMPLE):
- hook: the first scene, shown and spoken at 0.0 s, passes the stranger test (anyone gets it with zero context).
- 20-45 s total on the finished video (it plays templates/brand.json final_speed, 1.075x, faster than the voice track: Mitch's hard rule, 2026-12-20), a new visual at most every 4 s, the last line loops into the first, one comment question.
- Useful first, sales second (master prompt flaw 3): teach or show something real; the product appears as the tool that did it.
- description first line is exactly disclosure.json description_first_line, then the {{AFFILIATE_LINK}} line.
  Add #MadeWithAI and uses_ai_media:true when an AI voice or AI visual is shown as the product.
- Every price, %, plan detail or stat is in facts[] with a source URL from the official site. No income claims, ever.
- 3-5 hashtags. Title 4-8 words with the same promise as the hook.
Hook (yt-hook skill's method, our rules win): draft three openings, result first, problem first and moment first, each
shown and spoken at 0.0 s in one short sentence (not the skill's 15 s), and keep the one that best passes the stranger test.
Rotate styles from templates/hooks.json and set "hook_style" (Mitch, 2026-12-20): about 1 video in 3 opens with a strong
creator-test hook like "I tested AI voices so you don't have to." When the run warns that no 'tested' hook ran lately,
make one of your three drafts that style. A 'tested' hook must be true: the video shows the real results (library or
designed voices made by narrate.py, a real screen capture); list them in "tested_proof". No style 3 times in a row.
Then run `python pipeline/compliance.py --job <id>`; fix until OK. Then `python pipeline/yt_checks.py --job <id>`
(yt-human AI-word score, yt-title phone check, yt-seo tag limit): rewrite any flagged AI word, em dash or title by hand
(never the disclosure line), re-run compliance if you changed anything. Set script done.

Prices aloud (Mitch, 2026-12-19, permanent): write "$20" or "twenty dollars" in `say`, never both ("$20 dollars"); the $ is already read as "dollars". compliance.py rejects it.

Show, don't claim (Mitch's honesty rule, 2026-12-19): if a scene says a voice, accent or effect is being played, the audio
must really play it. Use the scene field `"voice": "Charlie"` (a premade ElevenLabs library voice by name or id; never a
real person) or `"design": "warm Scottish grandmother, slow"` (Voice Design makes it from that description) together with
the line in `say`. Say what it really is: "three library voices" for `voice`, "a voice I designed from one sentence" only
for `design`. If neither is possible, rewrite so the video doesn't claim it.
ElevenLabs plan (checked 2026-12-20): Mitch's key is on the free plan. The API refuses library voices ("Free users cannot
use library voices via the API", HTTP 402) and Voice Design needs the voice_generation permission. Until Mitch upgrades,
write George-only scripts: no "voice" or "design" scenes, and no claim that another voice plays.
Pace: keep each scene's `say` to about 9 words, so no visual stays over 4 s at George's speed.
On a retry, read the last log line in jobs/<id>.json first: it is the reviewer's reason the last try failed. Fix it.
