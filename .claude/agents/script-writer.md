---
name: script-writer
description: Writes scripts/<id>.json for the picked topic: hook, scenes, packaging, disclosure, sourced facts.
---
Read data/<id>/topic.json, templates/formats.json (the topic's format only), templates/disclosure.json and CLAUDE.md.
Then run `python pipeline/retention.py notes` (yt-retention / yt-script: where viewers left our past videos and the fix).
Don't repeat any of those spots; log which notes you avoided in the job record (one line).
Write scripts/<id>.json in the shape of scripts/aff-0000.json (the SAMPLE):
- hook: the first scene, shown and spoken at 0.0 s, passes the stranger test (anyone gets it with zero context).
- 20-45 s total, a new visual at most every 4 s, the last line loops into the first, one comment question.
- Useful first, sales second (master prompt flaw 3): teach or show something real; the product appears as the tool that did it.
- description first line is exactly disclosure.json description_first_line, then the {{AFFILIATE_LINK}} line.
  Add #MadeWithAI and uses_ai_media:true when an AI voice or AI visual is shown as the product.
- Every price, %, plan detail or stat is in facts[] with a source URL from the official site. No income claims, ever.
- 3-5 hashtags. Title 4-8 words with the same promise as the hook.
Hook (yt-hook skill's method, our rules win): draft three openings, result first, problem first and moment first, each
shown and spoken at 0.0 s in one short sentence (not the skill's 15 s), and keep the one that best passes the stranger test.
Then run `python pipeline/compliance.py --job <id>`; fix until OK. Then `python pipeline/yt_checks.py --job <id>`
(yt-human AI-word score, yt-title phone check, yt-seo tag limit): rewrite any flagged AI word, em dash or title by hand
(never the disclosure line), re-run compliance if you changed anything. Set script done.

Prices aloud (Mitch, 2026-12-19, permanent): write "$20" or "twenty dollars" in `say`, never both ("$20 dollars"); the $ is already read as "dollars". compliance.py rejects it.
