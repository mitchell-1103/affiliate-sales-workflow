# Script bank

One folder per evergreen script: `bank/<id>/script.json` (written by the script-writer in bank mode),
`clips/` (George's audio, one mp3 per line and per hook, made only on a paid ElevenLabs plan),
`clips.json` (each clip's length and word timings) and `uses.json` (which videos used it, with which hook).
Run `python pipeline/bank.py status`. Rules: CLAUDE.md "Script bank".
