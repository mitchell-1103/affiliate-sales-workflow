"""Script bank (Mitch, 2026-12-20): fallback choice, hook rotation, audio assembly without credits, plan gate."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline import bank  # noqa: E402

DISC = json.loads((ROOT / "templates" / "disclosure.json").read_text())


def _script(title, intent):
    return {"title": title, "intent": intent, "format": "A03",
            "description": DISC["description_first_line"] + "\nTry ElevenLabs: {{AFFILIATE_LINK}}\n#MadeWithAI", "uses_ai_media": True,
            "hashtags": ["#ai", "#elevenlabs", "#shorts"], "disclosure_seconds": 4,
            "facts": [{"claim": "ElevenLabs has a free plan", "source": "https://elevenlabs.io/pricing"}],
            "hooks": [{"style": "tested", "say": "I tested an AI voice so you don't have to.", "text": "I tested an AI voice"},
                      {"style": "guess", "say": "Is this voice real or AI?", "text": "Real or AI?"}],
            "scenes": [{"text": "Step 1", "say": "Paste your script.", "seconds": 6, "movable": True},
                       {"text": "Step 2", "say": "Pick a voice and hit generate.", "seconds": 6, "movable": True},
                       {"text": "Free plan", "say": "There's a free plan to try it, link in the description.", "seconds": 6},
                       {"text": "Could you tell?", "say": "Could you tell? Tell me in the comments.", "seconds": 6}],
            "tested_proof": ["the George narration"]}


@pytest.fixture
def root(tmp_path):
    for d in ("templates", "scripts"):
        shutil.copytree(ROOT / d, tmp_path / d)
    for p in (tmp_path / "scripts").glob("aff-*.json"):
        p.unlink()
    for bid, intent in (("bank-001", "reach"), ("bank-002", "buyer")):
        d = tmp_path / "bank" / bid / "clips"
        d.mkdir(parents=True)
        s = _script(f"How to voice a video {bid}", intent)
        (d.parent / "script.json").write_text(json.dumps(s))
        clips = {"voice_id": "JBFqnCBsd6RMkjVDRZzb", "speed": 1.13, "made": "2026-12-20T00:00:00Z", "plan": "starter", "credits": 1}
        for kind, n in (("hooks", 2), ("scenes", 4)):
            clips[kind] = []
            for i in range(n):
                f = d / (f"hook-{i + 1}.mp3" if kind == "hooks" else f"s{i + 1:02d}.mp3")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=300:duration=2", "-c:a", "libmp3lame", str(f)], check=True)
                clips[kind].append({"file": f.name, "seconds": 2.0, "model": "m", "words": [{"w": "hi", "start": 0.1, "end": 0.4}]})
        (d.parent / "clips.json").write_text(json.dumps(clips))
    return tmp_path


def test_check_passes_and_catches_problems(root):
    assert bank.check(root) == []
    p = root / "bank" / "bank-002" / "script.json"
    s = json.loads(p.read_text())
    s["scenes"][0]["say"] = "It's only $20 dollars."
    s["scenes"][1]["voice"] = "Charlie"
    p.write_text(json.dumps(s))
    errs = " ".join(bank.check(root))
    assert "dollars twice" in errs and "George only" in errs


def test_choose_rotates_hooks_and_assembles_without_credits(root):
    a = bank.choose("aff-0010", "voice a video", root)
    assert a["from_bank"] and a["scenes"][0]["clip"] == f"hook-{a['hook_index'] + 1}" and len(a["scenes"]) == 5
    secs = bank.assemble("aff-0010", root)
    out = root / "assets" / "aff-0010"
    assert (out / "voice.mp3").exists() and secs == pytest.approx(5 * 2.2, abs=0.05)
    w = json.loads((out / "words.json").read_text())["words"]
    assert len(w) == 5 and w[1]["start"] == pytest.approx(2.2 + 0.1, abs=0.01)
    # next videos: the other script first (fewer uses), then a different hook of the first one
    b = bank.choose("aff-0011", "", root)
    c = bank.choose("aff-0012", "", root)
    assert b["from_bank"] != a["from_bank"]
    first_again = c if c["from_bank"] == a["from_bank"] else b
    assert first_again["hook_index"] != a["hook_index"] or first_again["from_bank"] != a["from_bank"]


def test_free_plan_never_makes_commercial_audio(root, monkeypatch):
    monkeypatch.setattr(bank, "account", lambda key: {"tier": "free", "used": 0, "limit": 10000, "left": 10000})
    assert "free plan" in bank.gate("k", 500, root)
    monkeypatch.setattr(bank, "account", lambda key: {"tier": "starter", "used": 29000, "limit": 30000, "left": 1000})
    assert "credits left" in bank.gate("k", 500, root)
    monkeypatch.setattr(bank, "account", lambda key: {"tier": "starter", "used": 0, "limit": 30000, "left": 30000})
    assert bank.gate("k", 500, root) == ""
    assert "no ElevenLabs key" in bank.gate("", 500, root)
