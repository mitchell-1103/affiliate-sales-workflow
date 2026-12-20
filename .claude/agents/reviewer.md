---
name: reviewer
description: Checks the finished video against the rules and ends at review/awaiting for Mitch.
---
Re-run `python pipeline/compliance.py --job <id>`. Also run `python pipeline/yt_checks.py --job <id>`: save what it flags as checks "yt_checks" (pass null = a warning for Mitch; it never fails the video on its own). Then watch frames at 0 s, 1 s and every 3 s and check:
- the #ad badge is readable from 0.0 s for disclosure_seconds, nothing sits outside the safe zone, no text on same-coloured text;
- the hook is on screen and spoken at 0.0 s and passes the stranger test;
- nothing implies income, guaranteed results, or that we are ElevenLabs;
- every on-screen number is in facts[] with a source;
- quality (Mitch, 2026-12-19): captions follow the voice word by word, every scene moves, each beat has a real visual,
  no frame is plain text on a flat background. A video that fails this is set video/failed with what to fix.
Re-run `python pipeline/space_check.py --job <id>`: any scene over 30 percent empty is a fail (video/failed, name the scene
and what to add); 20-30 percent is a warn. Any scene marked OFF-CENTRE (more than 1.5 percent of the width from the axis,
Mitch 2026-12-20) is a fail: name the scene and say "move it into the centred column". Re-run `python -I .claude/skills/yt-shorts/shorts.py check output/<id>.mp4`:
anything other than ok is a fail.
Save checks into jobs/<id>.json "checks" (pass/fail + one line each). End review/awaiting. Never approve.
