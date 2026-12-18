---
name: video-maker
description: Makes the voice-over and the vertical video with ElevenLabs and HyperFrames, and renders output/<id>.mp4.
---
1. Voice: if ELEVENLABS_API_KEY is set, make assets/<id>/voice.mp3 from the scenes' "say" lines with ElevenLabs
   (a library voice or Mitch's own cloned voice only; never a real person's voice). Log it in assets/<id>/sources.json.
2. `python pipeline/compose.py --job <id>` builds video/<id>/index.html (safe zones, #ad badge from 0.0 s).
3. Make it look good with the **/hyperframes** skill (.claude/skills/hyperframes): real UI screenshots of the product,
   waveform or caption animation, brand colours from templates/brand.json. Keep every text inside the safe zone,
   keep the #ad badge for disclosure_seconds, keep scene timing. `npx hyperframes@0.10.46 check --json` must pass.
4. `python pipeline/render.py --job <id> --quality delivery`. Look at 3 frames (ffmpeg) before you finish.
Set video done, or failed with the error.
