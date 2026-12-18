"""Reads Mitch's reply on a job's GitHub issue: "pick N", "approve" or "reject".

python pipeline/issuebot.py --job aff-0001 --body "pick 3" --author mitchell-1103 --approver mitchell-1103 --association OWNER
Prints the action taken (or "ignored"). Only the approver's own reply with owner rights counts (same rule as the Shorts repo).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dashboard.server import decide, pick, retry  # noqa: E402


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
