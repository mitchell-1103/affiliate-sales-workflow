"""One-off voice comparison for the stock Shorts channel (Mitch, 2026-12-18).

Speaks a Shorts job's script with the affiliate channel's voice (ElevenLabs premade "George",
templates/brand.json voice: speed 1.08 with ffmpeg atempo so the pitch is kept, 0.2 s between scenes)
and writes assets/<id>/narration.wav + narration.json in the Shorts pipeline's format, so the Shorts
editor renders the same video with only the voice changed.

python tools/voice-compare/eleven_narration.py --shorts shorts --job job-0009
Needs ELEVENLABS_API_KEY. Never prints it.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128"
SR = 24000


def tts(text: str, voice: str, models: list[str], key: str) -> tuple[bytes, dict, str]:
    last = None
    for model in models:
        req = urllib.request.Request(API.format(voice=voice), method="POST",
                                     data=json.dumps({"text": text, "model_id": model}).encode(),
                                     headers={"xi-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read())
            return base64.b64decode(d["audio_base64"]), d.get("alignment") or d.get("normalized_alignment") or {}, model
        except urllib.error.HTTPError as e:
            last = f"{model}: HTTP {e.code} {e.read()[:300].decode(errors='replace')}"
    raise RuntimeError(f"ElevenLabs refused the request ({last})")


def word_times(text: str, al: dict, speed: float, offset: float, dur: float) -> list[dict]:
    chars = al.get("characters") or []
    st, en = al.get("character_start_times_seconds") or [], al.get("character_end_times_seconds") or []
    words, cur = [], None
    for c, s, e in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append(cur)
            cur = None
            continue
        if cur is None:
            cur = {"word": c, "start": s, "end": e}
        else:
            cur["word"] += c
            cur["end"] = e
    if cur:
        words.append(cur)
    want = text.split()
    if [w["word"] for w in words] != want:  # alignment text differs: spread the spoken words evenly
        step = dur / max(1, len(want))
        return [{"word": w, "start": round(offset + i * step, 3), "end": round(offset + (i + 1) * step - 0.02, 3)}
                for i, w in enumerate(want)]
    return [{"word": w["word"], "start": round(offset + w["start"] / speed, 3),
             "end": round(offset + w["end"] / speed, 3)} for w in words]


def seconds(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shorts", required=True, help="Shorts repo checkout")
    ap.add_argument("--job", required=True)
    a = ap.parse_args(argv)
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        print("no ELEVENLABS_API_KEY")
        return 2
    shorts = Path(a.shorts).resolve()
    sys.path.insert(0, str(shorts / "pipeline"))
    import narrate as sn  # the Shorts pipeline's own script reader and spoken-number rules

    v = json.loads((ROOT / "templates" / "brand.json").read_text())["voice"]
    voice, models, pause, speed = v["voice_id"], v["models"], float(v["pause_s"]), float(v["speed"])
    script = json.loads((shorts / "scripts" / f"{a.job}.json").read_text())
    lines = sn.scene_lines(script)
    out = shorts / "assets" / a.job
    tmp = out / "_eleven"
    tmp.mkdir(parents=True, exist_ok=True)
    scenes, parts, t, used = [], [], 0.0, None
    for i, line in enumerate(lines):
        say = sn.spoken(line)
        audio, al, used = tts(say, voice, models, key)
        raw = tmp / f"{i:02d}.mp3"
        raw.write_bytes(audio)
        clip = tmp / f"{i:02d}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"atempo={speed}", "-ar", str(SR), "-ac", "1",
                        str(clip)], check=True)
        dur = seconds(clip)
        scenes.append({"scene": i + 1, "text": line, "spoken": say, "delivery": "normal", "start": round(t, 3),
                       "end": round(t + dur, 3), "words": word_times(say, al, speed, t, dur)})
        last = i == len(lines) - 1
        padded = tmp / f"{i:02d}-pad.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-af", "apad", "-t", f"{dur + (0 if last else pause):.3f}",
                        "-ar", str(SR), "-ac", "1", str(padded)], check=True)
        parts.append(padded)
        t += dur + (0 if last else pause)
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    wav = out / "narration.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "pcm_s16le", str(wav)],
                   check=True, cwd=tmp)
    mp3 = out / "narration.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-q:a", "2", str(mp3)], check=True)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    total = seconds(wav)
    res = {"duration": round(total, 3), "sample_rate": SR, "engine": "elevenlabs", "voice": voice,
           "voice_label": "ElevenLabs George (premade library voice), affiliate channel settings",
           "speed": speed, "pauses": {"scene": pause}, "model": used, "word_timing": "model",
           "scenes": scenes, "files": {"wav": str(wav), "mp3": str(mp3)}, "warnings": []}
    (out / "narration.json").write_text(json.dumps(res, indent=2) + "\n")
    src = out / "sources.json"
    log = [x for x in (json.loads(src.read_text()) if src.exists() else []) if x.get("file") != "narration.wav"]
    log.append({"file": "narration.wav", "source": "ElevenLabs text to speech (premade library voice George)",
                "voice": voice, "engine": "elevenlabs", "model": used, "speed": speed,
                "license": "ElevenLabs terms for the account's plan", "credit_required": False})
    src.write_text(json.dumps(log, indent=1) + "\n")
    print(f"ElevenLabs narration {total:.1f} s over {len(scenes)} scenes (model {used})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
