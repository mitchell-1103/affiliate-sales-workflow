"""The affiliate link for an offer: the env/secret if set, else the public link in templates/program.json."""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def link(offer: str = "elevenlabs", root: Path = ROOT) -> str:
    prog = json.loads((root / "templates" / "program.json").read_text())
    o = next((x for x in prog.get("offers", []) if x["id"] == offer), {})
    env = os.environ.get(o.get("link_env") or "", "").strip()
    return env or (o.get("link") or "")
