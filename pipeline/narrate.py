"""Makes the voice-over with the ElevenLabs API: one clip per scene, then assets/<id>/voice.mp3 + timing.json.

python pipeline/narrate.py --job aff-0001
Needs ELEVENLABS_API_KEY (a restricted key with Text to Speech access is enough). The voice is a premade
ElevenLabs library voice (templates/brand.json voice.voice_id), never a real person's clone. Each scene lasts
at least as long as its spoken line plus a short pause, so compose.py never cuts a sentence.
"""
from __future__ import annotations

import argparse
import base64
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


TIMED = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128"

# Premade ElevenLabs library voices (stock voices, not real people's clones). Used for demo lines when a scene asks
# for a voice by name and the key can't list voices.
LIBRARY = {"george": "JBFqnCBsd6RMkjVDRZzb", "rachel": "21m00Tcm4TlvDq8ikWAM", "daniel": "onwK4e9ZLuTAKqWW03F9",
           "charlie": "IKne3meq5aSn9XLyUdCD", "charlotte": "XB0fDUnXU5powFXDhCwa", "lily": "pFZP5JQG7iQjIQuC4Bku",
           "matilda": "XrExE9yKIg1WjnnlVkGX", "liam": "TX3LPaxmHKxFdv7VOQHJ", "aria": "9BWtsMINqrJLrRacOk9x"}


def _post(url: str, body: dict, key: str) -> dict:
    req = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def voice_for(name: str, key: str) -> str:
    """A scene's demo voice: a voice id, or a library voice name looked up in the account's voices, then LIBRARY."""
    if re.fullmatch(r"[A-Za-z0-9]{20}", name):
        return name
    try:
        req = urllib.request.Request("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": key})
        with urllib.request.urlopen(req, timeout=60) as r:
            for v in json.loads(r.read()).get("voices", []):
                if v.get("name", "").split(" ")[0].lower() == name.lower():
                    return v["voice_id"]
    except (urllib.error.HTTPError, urllib.error.URLError, ValueError):
        pass
    if name.lower() in LIBRARY:
        return LIBRARY[name.lower()]
    raise RuntimeError(f"no library voice called {name!r}; use one of {', '.join(LIBRARY)}")


def designed(description: str, text: str, key: str, models: list[str]) -> tuple[bytes, list[dict]]:
    """A Voice Design demo: ElevenLabs makes a new voice from a text description, then that voice speaks the line.
    Previews need 100+ characters of text, so a short line gets an auto-written preview; the new voice is saved for a
    moment, speaks the real line (with word timings), and is deleted again so the voice library stays clean."""
    if len(description) < 20:
        description = description + ", clear and natural, speaking to a friend"
    last, j = "", None
    for url, body in (("https://api.elevenlabs.io/v1/text-to-voice/design", {"voice_description": description, "model_id": "eleven_ttv_v3"}),
                      ("https://api.elevenlabs.io/v1/text-to-voice/create-previews", {"voice_description": description})):
        body.update({"text": text} if len(text) >= 100 else {"auto_generate_text": True})
        try:
            j = _post(url, body, key)
            break
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.read()[:200].decode(errors='replace')}"
    if not j or not j.get("previews"):
        raise RuntimeError("Voice Design refused (" + last + "). Give the ElevenLabs key the Voice Generation permission, "
                           "or use library voices (scene 'voice': 'Charlie') and say they are library voices.")
    pv = j["previews"][0]
    gid = pv.get("generated_voice_id")
    try:
        v = _post("https://api.elevenlabs.io/v1/text-to-voice", {"voice_name": f"affiliate demo {gid[:8]}", "voice_description": description,
                                                               "generated_voice_id": gid}, key)
    except urllib.error.HTTPError as e:
        if len(text) >= 100:  # the preview already speaks the exact line
            return base64.b64decode(pv.get("audio_base_64") or pv.get("audio_base64")), []
        raise RuntimeError(f"Voice Design made the voice but could not save it to speak a short line (HTTP {e.code}). "
                           "Give the ElevenLabs key the Voices: write permission, or make the line 100+ characters.") from e
    vid = v["voice_id"]
    try:
        audio, _, words = tts(text, vid, models, key)
        return audio, words
    finally:
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/voices/{vid}", method="DELETE", headers={"xi-api-key": key}), timeout=60)
        except (urllib.error.HTTPError, urllib.error.URLError):
            print(f"note: could not delete the temporary designed voice {vid}")


def words_of(alignment: dict) -> list[dict]:
    """Character timings from ElevenLabs -> one entry per word: {"w", "start", "end"} in seconds."""
    out, cur = [], None
    for ch, a, b in zip(alignment["characters"], alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                out.append(cur)
            cur = None
            continue
        if cur is None:
            cur = {"w": ch, "start": a, "end": b}
        else:
            cur["w"] += ch
            cur["end"] = b
    if cur:
        out.append(cur)
    return out


def tts(text: str, voice: str, models: list[str], key: str) -> tuple[bytes, str, list[dict]]:
    """Returns (mp3 bytes, model used, word timings). Word timings come from the with-timestamps endpoint
    (for captions synced to the voice); if that endpoint refuses, the plain one is used and words is []."""
    text = spoken(text)
    last = None
    for model in models:
        body = json.dumps({"text": text, "model_id": model}).encode()
        hdr = {"xi-api-key": key, "Content-Type": "application/json"}
        try:
            with urllib.request.urlopen(urllib.request.Request(TIMED.format(voice=voice), method="POST", data=body, headers=hdr), timeout=120) as r:
                j = json.loads(r.read())
            return base64.b64decode(j["audio_base64"]), model, words_of(j.get("alignment") or j.get("normalized_alignment") or {"characters": [], "character_start_times_seconds": [], "character_end_times_seconds": []})
        except (urllib.error.HTTPError, KeyError, ValueError):
            pass
        req = urllib.request.Request(API.format(voice=voice), method="POST", data=body, headers={**hdr, "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read(), model, []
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
    if script.get("from_bank"):
        print(f"{a.job} uses banked script {script['from_bank']}: run python pipeline/bank.py assemble --job {a.job} (no credits)")
        return 3
    # ElevenLabs' free plan is non-commercial only (billing docs, checked 2026-12-20): a real affiliate video needs a paid
    # plan. The private sample preview (never posted) may use the free plan.
    if not (script.get("sample") or script.get("_sample")):
        from pipeline import bank
        why = bank.gate(key, bank.cost(script))
        if why:
            print(f"No new voice made: {why}. Use the script bank instead: python pipeline/bank.py choose --job {a.job}")
            return 4
    out = ROOT / "assets" / a.job
    out.mkdir(parents=True, exist_ok=True)
    clips, timing, all_words, demo, narrator_model = [], [], [], [], ""
    for i, s in enumerate(script["scenes"]):
        raw = out / f"voice-{i:02d}-raw.mp3"
        # A demo line can use another voice: "voice" = a library voice name or id, "design" = a Voice Design description.
        # Demo voices are not sped up (they show the product as it sounds); words still come from the timings when given.
        if s.get("design"):
            audio, words = designed(s["design"], spoken(s["say"]), key, models)
            used = "voice-design"
            demo.append({"scene": i + 1, "design": s["design"]})
        elif s.get("voice"):
            vid = voice_for(s["voice"], key)
            audio, used, words = tts(s["say"], vid, models, key)
            demo.append({"scene": i + 1, "voice": s["voice"], "voice_id": vid})
        else:
            audio, used, words = tts(s["say"], voice, models, key)
            narrator_model = used
        sp = 1.0 if (s.get("design") or s.get("voice")) else speed
        start = sum(timing)
        all_words += [{"w": w["w"], "scene": i, "start": round(start + w["start"] / sp, 3), "end": round(start + w["end"] / sp, 3)} for w in words]
        raw.write_bytes(audio)
        clip = out / f"voice-{i:02d}.wav"
        # slightly faster, same pitch (Mitch, 2026-12-18)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"atempo={sp}", str(clip)], check=True)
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
    # word-by-word timings on the final track, for captions that light up as each word is spoken
    (out / "words.json").write_text(json.dumps({"words": all_words, "speed": speed}, indent=0) + "\n")
    (out / "timing.json").write_text(json.dumps({"scene_seconds": timing, "voice_id": voice, "model": narrator_model, "speed": speed, "pause_s": pause, "demo_voices": demo}, indent=1) + "\n")
    src = out / "sources.json"
    log = json.loads(src.read_text()) if src.exists() else []
    log.append({"file": "voice.mp3", "source": "ElevenLabs text to speech (premade library voice)", "voice_id": voice, "model": narrator_model, "speed": speed, "demo_voices": demo,
                "license": "ElevenLabs terms for the account's plan", "credit_required": False})
    src.write_text(json.dumps(log, indent=1) + "\n")
    print(f"voice.mp3 {sum(timing):.1f}s over {len(timing)} scenes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
