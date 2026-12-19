"""YouTube's daily upload limit, shown the same on every dashboard (Mitch, 2026-12-19)."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pipeline import issuebot, jobrecord, status_build, youtube_limit as yl

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 19, 20, 0, tzinfo=timezone.utc)


def test_the_shared_files_match_the_shorts_repo():
    """pipeline/youtube_limit.py and dashboard/status/yt-limit.js are identical in both repos (same lock file)."""
    got = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:16] for p in ("pipeline/youtube_limit.py", "dashboard/status/yt-limit.js")}
    assert got == json.loads((ROOT / "templates" / "youtube-limit.lock.json").read_text())["sha256_16"]


def test_limit_resets_at_midnight_pacific_and_adds_the_shorts_channel():
    own = yl.report("AI voice", [{"id": "aff-0001", "outputs": {"youtube_uploads": ["2026-12-19T07:00:00Z", "2026-12-19T12:00:00Z"]}}], 6, now=NOW)
    assert own["uploads"] == ["2026-12-19T12:00:00Z"]
    shorts = {"name": "Stock Shorts", "uploads": ["2026-12-19T09:00:00Z"] * 5}
    c = yl.combine(own, shorts, NOW)
    assert c["full"] and c["used"] == 6 and "1 here, 5 on Stock Shorts" in c["reason"] and c["resets_et"] == "3 AM"


def _job(root, jid, stage, status, outputs=None):
    j = {"id": jid, "topic": "t", "program": "elevenlabs", "stage": stage, "status": status, "inputs": {},
         "outputs": outputs or {}, "logs": [], "timestamps": {"created": "2026-12-19T00:00:00Z", "updated": "2026-12-19T00:00:00Z"}}
    jobrecord.save(j, root)
    return j


def _cfg(root):
    (root / "templates").mkdir(exist_ok=True)
    (root / "templates" / "youtube-limit.json").write_text(json.dumps({"daily_upload_budget": 6, "shared_with": None}))


def test_approve_waits_at_the_limit_and_nothing_changes(tmp_path):
    _cfg(tmp_path)
    now = jobrecord.now()
    _job(tmp_path, "aff-0001", "track", "running", {"youtube_uploads": [now] * 6})
    _job(tmp_path, "aff-0002", "review", "awaiting")
    out = issuebot.handle("aff-0002", "approve", "mitchell-1103", "mitchell-1103", "OWNER", tmp_path)
    assert out.startswith("Can't post now") and "6 of 6" in out
    assert jobrecord.load("aff-0002", tmp_path)["status"] == "awaiting"
    assert issuebot.handle("aff-0002", "reject", "mitchell-1103", "mitchell-1103", "OWNER", tmp_path) == "Rejected"


def test_status_json_carries_the_limit(tmp_path):
    _cfg(tmp_path)
    _job(tmp_path, "aff-0001", "review", "approved", {"youtube_uploads": [jobrecord.now()]})
    part = status_build.youtube_limit_part(tmp_path, jobrecord.all_jobs(tmp_path))
    assert len(part["uploads"]) == 1 and part["pending"] == ["aff-0001"] and part["budget"] == 6


def test_page_greys_approve_and_shows_the_chip():
    page = (ROOT / "dashboard/status/index.html").read_text()
    assert '<script src="yt-limit.js"></script>' in page and 'id="ytchip"' in page
    assert 'id="apr2" ${ytNo()' in page and "YTL.load(REAL.youtube_limit)" in page
    assert "yt-limit.js" in (ROOT / ".github/workflows/status.yml").read_text()
