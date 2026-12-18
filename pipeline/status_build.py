"""Builds dashboard/status/status.json, the one file the dashboard reads.

python pipeline/status_build.py [--out dashboard/status/status.json]
Only real files go in: jobs, the newest candidates list, data/metrics.json, the program terms and
which skills are installed. A missing piece is null, and the page shows it grey.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = {"last30days": "Last 30 Days (research)", "hyperframes": "HyperFrames (video)", "impeccable": "Impeccable (design)"}


def _read(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def newest_candidates(root: Path) -> dict | None:
    d = root / "data" / "research"
    days = sorted([p for p in d.glob("*/candidates.json")], reverse=True) if d.exists() else []
    for p in days:
        c = _read(p)
        if c:
            c["date"] = p.parent.name
            return c
    return None


def build(root: Path = ROOT) -> dict:
    from pipeline import jobrecord  # noqa: E402
    jobs = jobrecord.all_jobs(root)
    program = _read(root / "templates" / "program.json") or {}
    checked = program.get("checked_on")
    age = (date.today() - date.fromisoformat(checked)).days if checked else None
    skills = {k: {"label": v, "installed": (root / ".claude" / "skills" / k / "SKILL.md").exists()} for k, v in SKILLS.items()}
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stages": jobrecord.STAGES,
        "jobs": [{k: j.get(k) for k in ("id", "topic", "stage", "status", "outputs", "checks", "timestamps")} |
                 {"last_log": (j.get("logs") or [{}])[-1].get("msg", "")} for j in jobs[:30]],
        "candidates": newest_candidates(root),
        "metrics": _read(root / "data" / "metrics.json"),
        "program": {"chosen": program.get("chosen"), "runners_up": program.get("runners_up"),
                    "ruled_out": program.get("ruled_out"), "checked_on": checked, "age_days": age},
        "skills": skills,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dashboard" / "status" / "status.json"))
    a = ap.parse_args(argv)
    s = build()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(s, indent=1) + "\n")
    print(a.out)
    return 0


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
