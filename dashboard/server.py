"""Local dashboard: python dashboard/server.py  ->  http://127.0.0.1:8766

Serves dashboard/status/ and rebuilds status.json on every load. Buttons (Pick, Approve, Reject,
Start research) work only here, on your own computer, and only from this page (Origin check).
Standard library only.
"""
from __future__ import annotations

import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import jobrecord, status_build  # noqa: E402

STATIC = ROOT / "dashboard" / "status"
HOST, PORT = "127.0.0.1", 8766


def pick(job_id: str, index: int, root: Path = ROOT) -> str:
    job = jobrecord.load(job_id, root)
    if not (job["stage"] == "research" and job["status"] == "awaiting"):
        raise ValueError(f"{job_id} is not waiting for a pick")
    c = status_build.newest_candidates(root)
    if not c or c.get("sample"):
        raise ValueError("no real candidates list")
    cand = c["candidates"][index]
    if any((j.get("inputs", {}).get("candidate") or {}) == {"date": c["date"], "index": index} for j in jobrecord.all_jobs(root)):
        raise ValueError("that idea was already made into a video; pick another")
    if cand.get("rejected"):
        raise ValueError("that candidate was rejected by the researcher")
    topic = root / "data" / job_id / "topic.json"
    topic.parent.mkdir(parents=True, exist_ok=True)
    topic.write_text(json.dumps(cand, indent=2) + "\n")
    job["topic"] = cand["title"]
    job["inputs"]["candidate"] = {"date": c["date"], "index": index}
    jobrecord.set_status(job, "research", "done", f"Mitch picked #{index + 1}")
    jobrecord.set_status(job, "script", "queued", "")
    jobrecord.save(job, root)
    return f"Picked: {cand['title']}"


def retry(job_id: str, root: Path = ROOT) -> str:
    """Re-queues a picked job whose build failed (script, video or review stage)."""
    job = jobrecord.load(job_id, root)
    if not (job["stage"] in ("script", "video", "review") and job["status"] == "failed"):
        raise ValueError(f"{job_id} has no failed build to retry")
    jobrecord.set_status(job, "script", "queued", "Mitch asked to retry the build")
    jobrecord.save(job, root)
    return f"Picked (retry): {job.get('topic', job_id)}"


def decide(job_id: str, approve: bool, root: Path = ROOT) -> str:
    job = jobrecord.load(job_id, root)
    retry = job["stage"] == "publish" and job["status"] == "failed"
    if not ((job["stage"] == "review" and job["status"] == "awaiting") or retry):
        raise ValueError(f"{job_id} is not waiting for a decision")
    jobrecord.set_status(job, job["stage"], "approved" if approve else "rejected",
                         "Mitch clicked " + ("Approve" if approve else "Reject"), by_human=True)
    jobrecord.save(job, root)
    return ("Approved: the publisher posts it next" if approve else "Rejected")


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(STATIC), **k)

    def log_message(self, *a):
        pass

    def _json(self, code: int, obj: dict):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/ping":
            return self._json(200, {"ok": True})
        if self.path.startswith("/status.json"):
            (STATIC / "status.json").write_text(json.dumps(status_build.build(ROOT), indent=1) + "\n")
        return super().do_GET()

    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if origin not in (f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"):
            return self._json(403, {"error": "only this page can change a job"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
            kind = self.path.removeprefix("/api/")
            if kind == "pick":
                msg = pick(body["id"], int(body["index"]))
            elif kind in ("approve", "reject"):
                msg = decide(body["id"], kind == "approve")
            elif kind == "new":
                job = jobrecord.create()
                msg = f"Created {job['id']}: run the researcher (see README)"
            else:
                return self._json(404, {"error": "unknown action"})
            return self._json(200, {"message": msg})
        except (ValueError, KeyError, IndexError, PermissionError) as e:
            return self._json(400, {"error": str(e)})


if __name__ == "__main__":
    print(f"Dashboard: http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
