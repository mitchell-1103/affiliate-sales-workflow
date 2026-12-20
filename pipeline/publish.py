"""Uploads an APPROVED job to YouTube with the disclosure, the affiliate link and the paid-promotion flag.

pip install -r pipeline/requirements-publish.txt
python pipeline/publish.py --auth                 # once: sign in (client_secret.json -> token-youtube.json, both gitignored)
python pipeline/publish.py --job aff-0001 --dry-run
python pipeline/publish.py --job aff-0001
Sets paidProductPlacementDetails.hasPaidProductPlacement=true (YouTube's "Includes paid promotion") and
status.containsSyntheticMedia=true when the script shows AI voice or visuals as real (uses_ai_media).
Refuses any job that is not approved, or whose script fails pipeline/compliance.py.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import compliance, jobrecord  # noqa: E402

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
# Asked for only at sign-in, so pipeline/retention.py can read the audience-retention curve (read only).
# Uploads keep refreshing with SCOPES alone, so a token signed in before this still posts.
SIGN_IN_SCOPES = SCOPES + ["https://www.googleapis.com/auth/yt-analytics.readonly"]
SECRET = ROOT / os.environ.get("YOUTUBE_CLIENT_SECRET", "client_secret.json")
TOKEN = ROOT / os.environ.get("YOUTUBE_TOKEN", "token-youtube.json")


def build_body(script: dict, link: str, privacy: str = "public") -> dict:
    if not link.startswith("https://"):
        raise ValueError("AFFILIATE_LINK is not set (or not https): add it to .env or the repo secrets")
    desc = script["description"].replace("{{AFFILIATE_LINK}}", link)
    tags = [t.lstrip("#") for t in script.get("hashtags", [])]
    if "#shorts" not in desc.lower():
        desc += "\n#shorts"
    return {
        "snippet": {"title": script["title"][:100], "description": desc[:5000], "tags": tags, "categoryId": "28"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": bool(script.get("uses_ai_media"))},
        "paidProductPlacementDetails": {"hasPaidProductPlacement": True},
    }


def client():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    if not TOKEN.exists():
        raise RuntimeError("not signed in: run python pipeline/publish.py --auth")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def publish(job_id: str, dry_run: bool = False, root: Path = ROOT) -> dict:
    job = jobrecord.load(job_id, root)
    if job["status"] != "approved":
        raise PermissionError(f"{job_id} is {job['stage']}/{job['status']}: only approved jobs are posted")
    script = json.loads((root / "scripts" / f"{job_id}.json").read_text())
    res = compliance.check(script)
    if not res["ok"]:
        raise ValueError("compliance failed: " + "; ".join(res["errors"]))
    from pipeline.links import link
    body = build_body(script, link(script.get("offer") or "elevenlabs", root), os.environ.get("YOUTUBE_PRIVACY", "public"))
    video = root / "output" / f"{job_id}.mp4"
    if dry_run:
        return {"dry_run": True, "body": body, "video_exists": video.exists()}
    from googleapiclient.http import MediaFileUpload
    yt = client()
    req = yt.videos().insert(part="snippet,status,paidProductPlacementDetails", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    job["outputs"].setdefault("youtube_uploads", []).append(jobrecord.now())   # counts toward YouTube's daily limit
    job["outputs"].update({"youtube_video_id": vid, "youtube_url": f"https://youtube.com/shorts/{vid}"})
    jobrecord.set_status(job, "publish", "done", f"Posted: https://youtube.com/shorts/{vid}")
    jobrecord.set_status(job, "track", "running", "Counting views and sales")
    jobrecord.save(job, root)
    return {"video_id": vid}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth", action="store_true")
    ap.add_argument("--job")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.auth:
        from google_auth_oauthlib.flow import InstalledAppFlow
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET), SIGN_IN_SCOPES).run_local_server(port=0)
        TOKEN.write_text(creds.to_json())
        print("signed in; saved", TOKEN.name)
        return 0
    if not a.job:
        ap.error("--job or --auth")
    try:
        print(json.dumps(publish(a.job, a.dry_run), indent=1))
        return 0
    except Exception as e:  # noqa: BLE001 - one line for the job log
        job = jobrecord.load(a.job)
        if job["status"] == "approved" and not a.dry_run:
            jobrecord.set_status(job, "publish", "failed", f"Upload failed: {e}")
            jobrecord.save(job)
        print("ERROR", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
