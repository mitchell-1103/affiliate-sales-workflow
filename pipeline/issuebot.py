"""Reads Mitch's reply on a job's GitHub issue: "pick N", "approve" or "reject".

python pipeline/issuebot.py --job aff-0001 --body "pick 3" --author mitchell-1103 --approver mitchell-1103 --association OWNER
Prints the action taken (or "ignored"). Only the approver's own reply with owner rights counts (same rule as the Shorts repo).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dashboard.server import decide, pick, retry  # noqa: E402
from pipeline import jobrecord, youtube_limit  # noqa: E402


def limit_refusal(root: Path = ROOT, sister=False) -> str | None:
    """Approve posts the video, so it waits while YouTube's daily upload limit is reached (Mitch, 2026-12-19). The
    limit is shared with the stock Shorts channel (same Google project): templates/youtube-limit.json."""
    try:
        cfg = json.loads((root / "templates" / "youtube-limit.json").read_text())
    except (OSError, ValueError):
        cfg = {}
    shared = cfg.get("shared_with")
    own = youtube_limit.report("AI voice channel", jobrecord.all_jobs(root), int(cfg.get("daily_upload_budget") or 6),
                               shared_with=shared)
    if sister is False:
        sister = youtube_limit.fetch_sister((shared or {}).get("status_url"))
    return youtube_limit.refusal(own, sister)


def handle(job: str, body: str, author: str, approver: str, association: str, root: Path = ROOT) -> str:
    if author.lower() != approver.lower() or association.upper() != "OWNER":
        return "ignored: not the approver"
    text = body.strip().lower()
    m = re.match(r"^pick\s+(\d{1,2})\b", text)
    if m:
        return pick(job, int(m.group(1)) - 1, root)
    if re.match(r"^retry\b", text):
        return retry(job, root)
    if re.match(r"^approve\b", text):
        why = limit_refusal(root)
        if why:
            return f"Can't post now, nothing changed. {why}"
        return decide(job, True, root)
    if re.match(r"^reject\b", text):
        return decide(job, False, root)
    return "ignored: not a command"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("job", "body", "author", "approver", "association"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    try:
        print(handle(a.job, a.body, a.author, a.approver, a.association))
        return 0
    except (ValueError, IndexError) as e:
        # A second tap or a stale command is not a failure: say so and do nothing.
        print(f"ignored: {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
