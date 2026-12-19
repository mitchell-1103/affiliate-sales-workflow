"""Makes the voice-over with the ElevenLabs API: one clip per scene, then assets/<id>/voice.mp3 + timing.json.

python pipeline/narrate.py --job aff-0001
Needs ELEVENLABS_API_KEY (a restricted key with Text to Speech access is enough). The voice is a premade
ElevenLabs library voice (templates/brand.json voice.voice_id), never a real person's clone. Each scene lasts
at least as long as its spoken line plus a short pause, so compose.py never cuts a sentence.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import compliance  # noqa: E402

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"


def spoken(text: str) -> str:
    """Never "dollars" twice (Mitch, 2026-12-19): "$20 dollars" -> "$20", so the voice says it once."""
    return compliance.DOUBLE_DOLLAR.sub(lambda m: re.sub(r"\s+(?:us\s+)?(?:dollars?|bucks|usd)$", "", m.group(0), flags=re.I), text)


def tts(text: str, voice: str, models: list[str], key: str) -> tuple[bytes, str]:
    text = spoken(text)
    last = None
    for model in models:
        req = urllib.request.Request(API.format(voice=voice), method="POST",
                                     data=json.dumps({"text": text, "model_id": model}).encode(),
                                     headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read(), model
        except urllib.error.HTTPError as e:
            last = f"{model}: HTTP {e.code} {e.read()[:300].decode(errors='replace')}"
            if e.code in (401, 403) and "model" not in last.lower():
                break
    raise RuntimeError(f"ElevenLabs refused the request ({last})")


def seconds(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    a = ap.parse_args(argv)
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        print("no ELEVENLABS_API_KEY: skipping the voice-over")
        return 2
    brand = json.loads((ROOT / "templates" / "brand.json").read_text())
    v = brand.get("voice", {})
    voice, models, pause = v.get("voice_id", "JBFqnCBsd6RMkjVDRZzb"), v.get("models", ["eleven_v4", "eleven_multilingual_v2"]), v.get("pause_s", 0.2)
    speed = float(v.get("speed", 1.0))
    script = json.loads((ROOT / "scripts" / f"{a.job}.json").read_text())
    out = ROOT / "assets" / a.job
    out.mkdir(parents=True, exist_ok=True)
    clips, timing = [], []
    for i, s in enumerate(script["scenes"]):
        raw = out / f"voice-{i:02d}-raw.mp3"
        audio, used = tts(s["say"], voice, models, key)
        raw.write_bytes(audio)
        clip = out / f"voice-{i:02d}.wav"
        # slightly faster, same pitch (Mitch, 2026-12-18)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"atempo={speed}", str(clip)], check=True)
        raw.unlink()
        dur = seconds(clip)
        # the voice sets the pace: a scene lasts as long as its line plus a short pause (never padded to the planned length)
        timing.append(round(max(1.5, dur + pause), 2))
        clips.append((clip, timing[-1]))
    # pad each clip to its scene length, then join them into one track
    parts = []
    for i, (clip, sec) in enumerate(clips):
        padded = out / f"voice-{i:02d}-pad.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-af", "apad", "-t", f"{sec}", str(padded)], check=True)
        parts.append(padded)
    lst = out / "voice-list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "libmp3lame", "-q:a", "2",
                    str(out / "voice.mp3")], check=True, cwd=out)
    for p in parts + [c for c, _ in clips] + [lst]:
        p.unlink()
    (out / "timing.json").write_text(json.dumps({"scene_seconds": timing, "voice_id": voice, "model": used, "speed": speed, "pause_s": pause}, indent=1) + "\n")
    src = out / "sources.json"
    log = json.loads(src.read_text()) if src.exists() else []
    log.append({"file": "voice.mp3", "source": "ElevenLabs text to speech (premade library voice)", "voice_id": voice, "model": used, "speed": speed,
                "license": "ElevenLabs terms for the account's plan", "credit_required": False})
    src.write_text(json.dumps(log, indent=1) + "\n")
    print(f"voice.mp3 {sum(timing):.1f}s over {len(timing)} scenes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
