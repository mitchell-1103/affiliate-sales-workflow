"""Job records: one JSON file per video in jobs/<id>.json, same shape as the Shorts repo.

Stages run in order; statuses follow CLAUDE.md. Only the dashboard's Approve button or Mitch's
own "approve" reply may set "approved" (set_status refuses it unless by_human=True).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOBS = ROOT / "jobs"
STAGES = ["research", "script", "video", "review", "publish", "track"]
STATUSES = ["queued", "running", "done", "failed", "awaiting", "approved", "rejected"]
ID_RE = re.compile(r"^aff-\d{4}$")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def path(job_id: str, root: Path | None = None) -> Path:
    if not ID_RE.match(job_id):
        raise ValueError(f"bad job id {job_id!r} (want aff-0001)")
    return (root or ROOT) / "jobs" / f"{job_id}.json"


def load(job_id: str, root: Path | None = None) -> dict:
    return json.loads(path(job_id, root).read_text())


def save(job: dict, root: Path | None = None) -> None:
    job["timestamps"]["updated"] = now()
    p = path(job["id"], root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=2) + "\n")
    tmp.replace(p)


def all_jobs(root: Path | None = None) -> list[dict]:
    d = (root or ROOT) / "jobs"
    out = []
    for p in sorted(d.glob("aff-*.json"), reverse=True):
        try:
            out.append(json.loads(p.read_text()))
        except json.JSONDecodeError:
            continue
    return out


def next_id(root: Path | None = None) -> str:
    nums = [int(j["id"][4:]) for j in all_jobs(root)]
    return f"aff-{(max(nums) + 1 if nums else 1):04d}"


def create(topic: str = "", root: Path | None = None) -> dict:
    job = {
        "id": next_id(root),
        "topic": topic,
        "program": "elevenlabs",
        "stage": "research",
        "status": "queued",
        "inputs": {},
        "outputs": {},
        "checks": {},
        "logs": [],
        "timestamps": {"created": now(), "updated": now()},
    }
    save(job, root)
    return job


def set_status(job: dict, stage: str, status: str, msg: str = "", by_human: bool = False) -> dict:
    if stage not in STAGES or status not in STATUSES:
        raise ValueError(f"bad stage/status {stage}/{status}")
    if status in ("approved", "rejected") and not by_human:
        raise PermissionError("only Mitch (dashboard button or his issue reply) may approve or reject")
    if status in ("approved", "rejected") and not (stage == "review" or (stage == "publish" and job.get("status") == "failed")):
        raise ValueError("approve/reject only at review (or to retry a failed publish)")
    job["stage"], job["status"] = stage, status
    job["logs"].append({"at": now(), "stage": stage, "status": status, "msg": msg})
    return job
