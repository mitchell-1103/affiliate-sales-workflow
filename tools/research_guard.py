"""Exit 1 (skip) when ideas are already being found or were just made, so two idea runs never overlap.

Started right after the newest main is checked out, inside the one-at-a-time research queue.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
now = datetime.now(timezone.utc)
for p in sorted((ROOT / "jobs").glob("aff-*.json")):
    j = json.loads(p.read_text())
    if j.get("stage") != "research":
        continue
    age = (now - datetime.fromisoformat(j["timestamps"]["updated"].replace("Z", "+00:00"))).total_seconds() / 60
    if j.get("status") in ("queued", "running") and age < 60:
        print(f"skip: {j['id']} is already finding ideas")
        sys.exit(1)
    if j.get("status") == "awaiting" and age < 15:
        print(f"skip: {j['id']} got new ideas {age:.0f} min ago")
        sys.exit(1)
print("ok: no other idea run")
