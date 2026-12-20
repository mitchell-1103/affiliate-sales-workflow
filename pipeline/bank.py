"""Script bank: evergreen scripts voiced once by George, reused with new visuals, hooks, titles and order.

    python pipeline/bank.py status                  # what is banked, voiced, used; ElevenLabs plan and credits
    python pipeline/bank.py voice [--id B] [--max N] # voice unvoiced bank scripts (paid ElevenLabs plan only)
    python pipeline/bank.py can-fresh               # exit 0 if a fresh script can be voiced right now, else 1 + reason
    python pipeline/bank.py choose --job aff-0007   # fallback: turn the best banked script into scripts/<job>.json
    python pipeline/bank.py assemble --job aff-0007 # build assets/<job>/voice.mp3, words.json, timing.json from clips

Mitch (2026-12-20): build 12, then up to 24 scripts; production tries a fresh script first and falls back to the bank.
Settings: templates/script-bank.json. Audio is made only on a paid plan: ElevenLabs' free plan is non-commercial.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import narrate  # noqa: E402

SUB = "https://api.elevenlabs.io/v1/user/subscription"


def cfg(root: Path = ROOT) -> dict:
    return json.loads((root / "templates" / "script-bank.json").read_text())


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def account(key: str) -> dict:
    """ElevenLabs plan and credits: {"tier", "used", "limit", "left", "resets"}; {"error": ...} when it can't be read."""
    try:
        with urllib.request.urlopen(urllib.request.Request(SUB, headers={"xi-api-key": key}), timeout=30) as r:
            j = json.loads(r.read())
    except (urllib.error.HTTPError, urllib.error.URLError, ValueError) as e:
        return {"error": f"couldn't read the ElevenLabs plan ({getattr(e, 'code', e)})"}
    used, limit = int(j.get("character_count", 0)), int(j.get("character_limit", 0))
    return {"tier": str(j.get("tier", "")).lower(), "used": used, "limit": limit, "left": max(0, limit - used),
            "resets": j.get("next_character_count_reset_unix")}


def commercial(acct: dict) -> bool:
    return bool(acct.get("tier")) and acct["tier"] != "free" and "error" not in acct


def cost(script: dict) -> int:
    """Credits a script needs: one per spoken character (eleven_multilingual_v2), every line and every hook."""
    lines = [s["say"] for s in script.get("scenes", [])] + [h["say"] for h in script.get("hooks", [])]
    return sum(len(narrate.spoken(x)) for x in lines)


def items(root: Path = ROOT) -> list[dict]:
    out = []
    for p in sorted((root / "bank").glob("*/script.json")):
        d = p.parent
        s = json.loads(p.read_text())
        uses = json.loads((d / "uses.json").read_text()) if (d / "uses.json").exists() else []
        out.append({"id": d.name, "dir": d, "script": s, "voiced": (d / "clips.json").exists(), "uses": uses})
    return out


def status(root: Path = ROOT, key: str | None = None) -> dict:
    c, its = cfg(root), items(root)
    acct = account(key) if key else {"error": "no ELEVENLABS_API_KEY"}
    by = {}
    for it in its:
        k = it["script"].get("intent", "?")
        by[k] = by.get(k, 0) + 1
    return {"scripts": len(its), "voiced": sum(i["voiced"] for i in its), "target": c["target"], "first_goal": c["first_goal"],
            "by_intent": by, "uses": sum(len(i["uses"]) for i in its), "plan": acct,
            "can_voice": commercial(acct) or not c["commercial_plans_only"],
            "credits_needed_unvoiced": sum(cost(i["script"]) for i in its if not i["voiced"]),
            "items": [{"id": i["id"], "title": i["script"].get("title"), "intent": i["script"].get("intent"),
                       "voiced": i["voiced"], "uses": len(i["uses"])} for i in its]}


def gate(key: str, need: int, root: Path = ROOT) -> str:
    """'' when `need` credits of commercial audio can be made now, else the plain reason."""
    c = cfg(root)
    if not key:
        return "no ElevenLabs key is saved"
    acct = account(key)
    if "error" in acct:
        return acct["error"]
    if c["commercial_plans_only"] and not commercial(acct):
        return ("ElevenLabs is on the free plan, which only allows non-commercial use, so no new voice can be made "
                "for an affiliate video")
    if acct["left"] - need < c["credit_reserve"]:
        return f"ElevenLabs has {acct['left']} credits left this month; this needs {need} plus a {c['credit_reserve']} reserve"
    return ""


def _clip(text: str, out: Path, key: str, brand: dict) -> dict:
    v = brand.get("voice", {})
    audio, model, words = narrate.tts(text, v.get("voice_id", "JBFqnCBsd6RMkjVDRZzb"), v.get("models", ["eleven_multilingual_v2"]), key)
    sp = float(v.get("speed", 1.0))
    raw = out.with_suffix(".raw.mp3")
    raw.write_bytes(audio)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"atempo={sp}", "-c:a", "libmp3lame", "-q:a", "2", str(out)], check=True)
    raw.unlink()
    return {"file": out.name, "seconds": round(narrate.seconds(out), 3), "model": model,
            "words": [{"w": w["w"], "start": round(w["start"] / sp, 3), "end": round(w["end"] / sp, 3)} for w in words]}


def voice(bid: str, key: str, root: Path = ROOT) -> dict:
    d = root / "bank" / bid
    s = json.loads((d / "script.json").read_text())
    why = gate(key, cost(s), root)
    if why:
        raise RuntimeError(why)
    brand = json.loads((root / "templates" / "brand.json").read_text())
    (d / "clips").mkdir(exist_ok=True)
    clips = {"hooks": [_clip(h["say"], d / "clips" / f"hook-{i + 1}.mp3", key, brand) for i, h in enumerate(s["hooks"])],
             "scenes": [_clip(x["say"], d / "clips" / f"s{i + 1:02d}.mp3", key, brand) for i, x in enumerate(s["scenes"])],
             "voice_id": brand["voice"]["voice_id"], "speed": brand["voice"].get("speed", 1.0), "made": now(),
             "plan": account(key).get("tier"), "credits": cost(s)}
    (d / "clips.json").write_text(json.dumps(clips, indent=1) + "\n")
    return clips


def check(root: Path = ROOT) -> list[str]:
    """Every bank script, tried with each of its hooks, must pass compliance.py; plus the bank's own shape rules."""
    from pipeline import compliance
    errs, titles = [], {}
    for it in items(root):
        s, bid = it["script"], it["id"]
        if s.get("intent") not in cfg(root)["mix"]:
            errs.append(f"{bid}: intent must be reach, consideration or buyer")
        if len(s.get("hooks", [])) < 2:
            errs.append(f"{bid}: needs at least 2 hooks (3 wanted)")
        if any(x.get("voice") or x.get("design") for x in s.get("scenes", [])):
            errs.append(f"{bid}: George only, no voice or design scenes")
        t = (s.get("title") or "").lower()
        if t in titles:
            errs.append(f"{bid}: same title as {titles[t]}")
        titles[t] = bid
        for k, h in enumerate(s.get("hooks", [])):
            trial = {k2: v for k2, v in s.items() if k2 not in ("hooks", "scenes")}
            trial.update({"hook": h["say"], "hook_style": h.get("style"),
                          "scenes": [{"text": h.get("text", h["say"]), "say": h["say"], "seconds": 3}] + s.get("scenes", [])})
            for e in compliance.check(trial)["errors"]:
                errs.append(f"{bid} hook {k + 1}: {e}")
    return errs


def _recent_intents(root: Path, n: int = 6) -> list[str]:
    out = []
    for p in sorted((root / "scripts").glob("aff-*.json"), reverse=True):
        if p.stem == "aff-0000":
            continue
        out.append(json.loads(p.read_text()).get("intent"))
        if len(out) == n:
            break
    return out


def wanted_intent(root: Path = ROOT) -> str:
    """The intent the 3 reach / 2 consideration / 2 buyer mix is most short of over the last 6 videos."""
    mix, recent = cfg(root)["mix"], _recent_intents(root)
    return max(mix, key=lambda k: mix[k] / 7 - recent.count(k) / max(len(recent) + 1, 1))


def _words(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if len(w) > 3}


def choose(job: str, topic: str = "", root: Path = ROOT, voiced_only: bool = True) -> dict:
    """Builds scripts/<job>.json from the best banked script: the intent the mix needs, closest to the picked topic,
    least used, not used in the last min_days_between_uses days; the least-used hook; movable scenes reshuffled."""
    c = cfg(root)
    want, today = wanted_intent(root), datetime.now(timezone.utc)
    pool = [i for i in items(root) if i["voiced"] or not voiced_only]
    def days(i):
        if not i["uses"]:
            return 999
        return (today - datetime.strptime(i["uses"][-1]["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).days
    pool = [i for i in pool if days(i) >= c["min_days_between_uses"]] or pool
    if not pool:
        raise RuntimeError("the script bank has no voiced scripts yet")
    tw = _words(topic)
    def score(i):
        s = i["script"]
        overlap = len(tw & _words(s.get("title", "") + " " + " ".join(x["say"] for x in s["scenes"]))) / max(len(tw), 1)
        return (s.get("intent") == want) * 3 + overlap * 4 - len(i["uses"]) + min(days(i), 60) / 60
    it = max(pool, key=score)
    s = it["script"]
    hook_uses = [sum(1 for u in it["uses"] if u.get("hook") == k) for k in range(len(s["hooks"]))]
    h = hook_uses.index(min(hook_uses))
    rng = random.Random(f"{it['id']}-{len(it['uses'])}")
    scenes = [dict(x, clip=f"s{k + 1:02d}") for k, x in enumerate(s["scenes"])]
    mov = [k for k, x in enumerate(scenes) if x.get("movable")]
    if len(it["uses"]) and len(mov) > 1:
        picked = [scenes[k] for k in mov]
        rng.shuffle(picked)
        for k, x in zip(mov, picked):
            scenes[k] = x
    hook = s["hooks"][h]
    out = {k: v for k, v in s.items() if k not in ("hooks", "scenes")}
    out.update({"job": job, "from_bank": it["id"], "hook_index": h, "hook": hook["say"], "hook_style": hook.get("style"),
                "use_number": len(it["uses"]) + 1,
                "scenes": [{"text": hook.get("text", hook["say"]), "say": hook["say"], "clip": f"hook-{h + 1}"}] + scenes})
    (root / "scripts" / f"{job}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    it["uses"].append({"job": job, "at": now(), "hook": h})
    (it["dir"] / "uses.json").write_text(json.dumps(it["uses"], indent=1) + "\n")
    return out


def assemble(job: str, root: Path = ROOT) -> float:
    """voice.mp3, words.json, timing.json and sources.json for a banked script, from its saved clips (no credits used)."""
    s = json.loads((root / "scripts" / f"{job}.json").read_text())
    d = root / "bank" / s["from_bank"]
    clips = json.loads((d / "clips.json").read_text())
    by = {f"hook-{i + 1}": c for i, c in enumerate(clips["hooks"])} | {f"s{i + 1:02d}": c for i, c in enumerate(clips["scenes"])}
    pause = json.loads((root / "templates" / "brand.json").read_text())["voice"].get("pause_s", 0.2)
    out = root / "assets" / job
    out.mkdir(parents=True, exist_ok=True)
    timing, words, parts = [], [], []
    for i, sc in enumerate(s["scenes"]):
        c = by[sc["clip"]]
        sec = round(max(1.5, c["seconds"] + pause), 2)
        start = sum(timing)
        words += [{"w": w["w"], "scene": i, "start": round(start + w["start"], 3), "end": round(start + w["end"], 3)} for w in c["words"]]
        pad = out / f"bank-{i:02d}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "clips" / c["file"]), "-af", "apad", "-t", f"{sec}", "-ar", "44100", "-ac", "1", str(pad)], check=True)
        parts.append(pad)
        timing.append(sec)
    lst = out / "bank-list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst.name, "-c:a", "libmp3lame", "-q:a", "2", "voice.mp3"], check=True, cwd=out)
    for p in parts + [lst]:
        p.unlink()
    (out / "words.json").write_text(json.dumps({"words": words, "speed": clips["speed"]}, indent=0) + "\n")
    (out / "timing.json").write_text(json.dumps({"scene_seconds": timing, "voice_id": clips["voice_id"], "model": clips["hooks"][0]["model"],
                                                 "speed": clips["speed"], "pause_s": pause, "demo_voices": [], "from_bank": s["from_bank"]}, indent=1) + "\n")
    src = out / "sources.json"
    log = json.loads(src.read_text()) if src.exists() else []
    log.append({"file": "voice.mp3", "source": f"ElevenLabs text to speech (premade voice), banked script {s['from_bank']}",
                "voice_id": clips["voice_id"], "made": clips["made"], "plan": clips["plan"],
                "license": "ElevenLabs paid plan: commercial rights", "credit_required": False})
    src.write_text(json.dumps(log, indent=1) + "\n")
    return sum(timing)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "check", "voice", "can-fresh", "choose", "assemble"])
    ap.add_argument("--id")
    ap.add_argument("--job")
    ap.add_argument("--topic", default="")
    ap.add_argument("--max", type=int, default=99)
    ap.add_argument("--need", type=int, default=700, help="can-fresh: credits a fresh script needs")
    a = ap.parse_args(argv)
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if a.cmd == "status":
        print(json.dumps(status(ROOT, key or None), indent=1))
        return 0
    if a.cmd == "check":
        errs = check()
        print("\n".join(errs) or f"OK: {len(items())} bank scripts pass")
        return 1 if errs else 0
    if a.cmd == "can-fresh":
        why = gate(key, a.need)
        print("yes" if not why else f"no: {why}")
        return 0 if not why else 1
    if a.cmd == "voice":
        todo = [i for i in items() if not i["voiced"] and (not a.id or i["id"] == a.id)][: a.max]
        for it in todo:
            try:
                c = voice(it["id"], key)
                print(f"voiced {it['id']}: {len(c['hooks'])} hooks, {len(c['scenes'])} lines, {c['credits']} credits")
            except RuntimeError as e:
                print(f"stopped before {it['id']}: {e}")
                return 0
        print(f"{len(todo)} to voice")
        return 0
    if not a.job:
        ap.error("--job")
    if a.cmd == "choose":
        s = choose(a.job, a.topic)
        print(f"{a.job} uses banked script {s['from_bank']} (use #{s['use_number']}, hook {s['hook_index'] + 1}): {s.get('title')}")
        return 0
    print(f"voice.mp3 {assemble(a.job):.1f}s from the bank")
    return 0


if __name__ == "__main__":
    sys.exit(main())
