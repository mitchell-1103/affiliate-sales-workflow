"""Builds dashboard/status/status.json, the one file the dashboard reads, plus links.html (link in bio).

python pipeline/status_build.py [--out dashboard/status/status.json]
Only real files and settings go in: jobs, the newest candidates, data/metrics.json, the program terms,
the setup checks. Every check that is not green carries a plain fix and a link straight to where you fix it.
The page itself does no thinking: "where we are" and "what to do next" are decided here.
"""
from __future__ import annotations

import argparse
import re
import html
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "mitchell-1103/affiliate-sales-workflow")
GH = f"https://github.com/{REPO}"

# The 8 steps of the process, in plain words. who: "you" or "robot".
FLOW = [
    {"key": "setup", "name": "Get ready", "who": "you", "what": "One-time setup: join the program and save your link.",
     "detail": "You do this once. Follow the red items in the Setup checklist from top to bottom; each has its own buttons.",
     "links": [["Repo settings: secrets", f"{GH}/settings/secrets/actions"], ["Setup guide", f"{GH}/blob/main/docs/setup.md"]]},
    {"key": "ideas", "name": "Find ideas", "who": "robot", "what": "Every morning at 8 AM it finds 10 video ideas people care about.",
     "detail": "The robot searches what people talked about in the last 30 days (Reddit, YouTube, TikTok and more), scores 10 ideas and shows them here on the dashboard.",
     "links": []},
    {"key": "pick", "name": "Pick an idea", "who": "you", "what": "You choose the idea you like best.",
     "detail": "Tap Pick on the idea you like, here on the dashboard (tap twice to confirm). The robots start within a minute.",
     "links": []},
    {"key": "write", "name": "Write", "who": "robot", "what": "It writes the script, with the #ad note and no fake promises.",
     "detail": "The robot writes the hook, scenes, title and description. A checker blocks it if the #ad line is missing, a number has no source, or it promises money.",
     "links": [["Scripts folder", f"{GH}/tree/main/scripts"], ["The rules it follows", f"{GH}/blob/main/CLAUDE.md"]]},
    {"key": "make", "name": "Make the video", "who": "robot", "what": "It makes the voice and the video, then checks it.",
     "detail": "ElevenLabs makes the voice, HyperFrames turns the scenes into a 1080x1920 video, and a reviewer robot checks every frame.",
     "links": [["See the run and video file", f"{GH}/actions/workflows/daily-affiliate.yml"]]},
    {"key": "approve", "name": "Watch & approve", "who": "you", "what": "You watch it. Approve to post, or reject.",
     "detail": "Tap Watch the video in the main box: it plays right here. Then tap Approve or Reject. Nothing is ever posted without your approve.",
     "links": []},
    {"key": "post", "name": "Post", "who": "robot", "what": "It posts to YouTube with your link and the paid-promotion box ticked.",
     "detail": "The robot uploads to YouTube with the #ad line first, your link, and YouTube's paid-promotion box ticked. TikTok and Instagram: post the same file yourself and put the link-in-bio page in your profile.",
     "links": [["YouTube Studio", "https://studio.youtube.com/"], ["Link-in-bio page", f"{GH}/blob/main/dashboard/status/links.html"]]},
    {"key": "sales", "name": "Count sales", "who": "robot", "what": "It counts views, clicks, sign-ups and money earned.",
     "detail": "Once a week, download the PartnerStack report and the YouTube Studio export and upload them. The Money box then fills in by itself.",
     "links": [["PartnerStack", "https://dash.partnerstack.com/home?intent=login"], ["YouTube Studio", "https://studio.youtube.com/"], ["Upload exports", f"{GH}/upload/main/data/imports"]]},
]


def _read(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _has(name: str) -> bool:
    return bool(os.environ.get(name, "").strip()) or os.environ.get(f"HAS_{name}", "").lower() == "true"


def newest_candidates(root: Path) -> dict | None:
    d = root / "data" / "research"
    for p in sorted(d.glob("*/candidates.json"), reverse=True) if d.exists() else []:
        c = _read(p)
        if c:
            c["date"] = p.parent.name
            return c
    return None


def step_of(job: dict) -> tuple[int, str]:
    """Which of the 8 steps a job is on, and its state there: now (robot working), you (waiting for Mitch), fail, done."""
    st, s = job["stage"], job["status"]
    if s == "failed":
        return {"research": 1, "script": 3, "video": 4, "review": 4, "publish": 6, "track": 7}[st], "fail"
    if st == "research":
        return (2, "you") if s == "awaiting" else (1, "now")
    if st == "script":
        return 3, "now"
    if st == "video":
        return 4, "now"
    if st == "review":
        if s == "awaiting":
            return 5, "you"
        if s == "approved":
            return 6, "now"
        if s == "rejected":
            return 5, "done"
        return 4, "now"
    if st == "publish":
        return 6, "now" if s != "done" else "done"
    return 7, "now"


def checks(root: Path, metrics: dict | None, program: dict, jobs: list[dict]) -> list[dict]:
    secrets = f"{GH}/settings/secrets/actions"
    checked = program.get("checked_on")
    age = (date.today() - date.fromisoformat(checked)).days if checked else None
    money = _read(root / "templates" / "money.json") or {}
    lock = _read(root / "skills-lock.json") or {"skills": {}}
    posted = any(j.get("outputs", {}).get("youtube_url") for j in jobs)
    yt = (root / "token-youtube.json").exists() or _has("YOUTUBE_TOKEN_JSON")
    from pipeline.links import link
    el, dc = link("elevenlabs", root), link("datacamp", root)
    ps = "https://dash.partnerstack.com/home?intent=login"
    out = [
        {"id": "join", "name": "Join ElevenLabs affiliates", "required": True, "ok": el.startswith("https://"),
         "says": f"Your referral link is in every video: {el}" if el.startswith("https://") else "No affiliate link saved yet, so videos can't earn money.",
         "fix": "1. Apply (free). 2. When accepted, copy your link from PartnerStack. 3. Save it as the secret AFFILIATE_LINK.",
         "links": [["Apply to ElevenLabs", "https://elevenlabs.io/affiliate"], ["Open PartnerStack", ps],
                   ["Save the secret", f"{secrets}/new"]]},
        {"id": "claude", "name": "Robot key", "required": True, "ok": _has("CLAUDE_CODE_OAUTH_TOKEN") or _has("AFFILIATE_CLAUDE_CODE_OAUTH_TOKEN"),
         "says": "The robot can run." if (_has("CLAUDE_CODE_OAUTH_TOKEN") or _has("AFFILIATE_CLAUDE_CODE_OAUTH_TOKEN")) else "The robot has no key, so the 8 AM run can't start.",
         "fix": "Use the same CLAUDE_CODE_OAUTH_TOKEN as your Shorts repo (or run: claude setup-token) and save it here.",
         "links": [["Save the secret", f"{secrets}/new"]]},
        {"id": "youtube", "name": "YouTube sign-in", "required": False, "ok": yt,
         "says": "Signed in to YouTube." if yt else "Needed before your first video is posted (step 6). You can pick and approve before this.",
         "fix": "Run once on your PC: python pipeline/publish.py --auth, then save token-youtube.json as the secret YOUTUBE_TOKEN_JSON.",
         "links": [["How to (5 steps)", f"{GH}/blob/main/docs/setup.md#youtube"], ["Save the secret", f"{secrets}/new"]]},
        {"id": "terms", "name": "Program terms up to date", "required": False, "ok": age is not None and age <= 30,
         "says": f"Checked {age} days ago." if age is not None else "Never checked.",
         "fix": "Open the ElevenLabs affiliate page, compare the commission, and update templates/program.json.",
         "links": [["ElevenLabs terms", "https://elevenlabs.io/affiliate"], ["Edit the file", f"{GH}/edit/main/templates/program.json"]]},
        {"id": "cad", "name": "Money shown in CAD", "required": False, "ok": bool(money.get("usd_to_cad")),
         "says": f"1 USD = {money['usd_to_cad']} CAD ({money.get('date')})." if money.get("usd_to_cad") else "No exchange rate yet; it fills in by itself on the next run.",
         "fix": "Nothing to do: the status run gets the Bank of Canada rate every time. If it stays empty, run the Status page workflow.",
         "links": [["Run it now", f"{GH}/actions/workflows/status.yml"]]},
        {"id": "skills", "name": "Helper tools", "required": False,
         "ok": all(k in lock["skills"] for k in ("last30days", "hyperframes", "impeccable")),
         "says": "Last 30 Days, HyperFrames and Impeccable are pinned and install on every run.",
         "fix": "Run tools/install-skills.sh on your PC.", "links": [["Install script", f"{GH}/blob/main/tools/install-skills.sh"]]},
        {"id": "voice", "name": "ElevenLabs voice key", "required": False, "ok": _has("ELEVENLABS_API_KEY"),
         "says": "The robot makes the voice itself." if _has("ELEVENLABS_API_KEY") else "Optional: without it you add the voice yourself.",
         "fix": "Free account > Profile > API keys > Create. Save it as ELEVENLABS_API_KEY.",
         "links": [["Get a key", "https://elevenlabs.io/app/settings/api-keys"], ["Save the secret", f"{secrets}/new"]]},
    ]
    out.append({"id": "datacamp", "name": "DataCamp affiliates (second offer)", "required": False, "ok": dc.startswith("https://"),
                "says": "DataCamp link saved; learn-AI videos can earn too." if dc.startswith("https://") else "Optional now: apply after your first 10 videos so DataCamp sees a real channel.",
                "fix": "Apply on DataCamp's affiliate page (paid through Impact), then save the link as AFFILIATE_LINK_DATACAMP.",
                "links": [["Apply to DataCamp", "https://www.datacamp.com/affiliates"], ["Save the secret", f"{secrets}/new"]]})
    has_sales = bool(metrics and metrics.get("sources"))
    out.append({"id": "sales", "name": "Sales numbers", "required": False, "ok": has_sales or not posted,
                "says": ("Imported from " + ", ".join(metrics["sources"])) if has_sales else
                ("Waiting for your first video." if not posted else "Videos are live but no sales numbers are imported."),
                "fix": "Once a week: download the PartnerStack report and the YouTube Studio export, upload them to data/imports/.",
                "links": [["PartnerStack report", ps], ["YouTube Studio", "https://studio.youtube.com/"],
                          ["Upload here", f"{GH}/upload/main/data/imports"]]})
    for c in out:
        c["state"] = "ok" if c["ok"] else ("fail" if c["required"] else "warn")
    return out


# What the hero says while a robot works (same words as the page's WORKING map in dashboard/status/index.html).
WORKING = {1: "Finding today's ideas…", 3: "Writing the script…", 4: "Making the video…", 6: "Posting to YouTube…", 7: "Counting sales…"}
STEP_BOTS = {1: "scout", 3: "writer", 4: "director", 5: "checker", 6: "poster", 7: "counter"}


def mark_used(cands: dict | None, jobs: list[dict]) -> dict | None:
    """Ideas a job already took (picked from this list) are marked used, so the page never offers them again."""
    if not cands:
        return cands
    taken = {(j.get("inputs", {}).get("candidate") or {}).get("index") for j in jobs
             if (j.get("inputs", {}).get("candidate") or {}).get("date") == cands.get("date")}
    for i, c in enumerate(cands.get("candidates", [])):
        if i in taken:
            c["used"] = True
    return cands


def bank_part(root: Path) -> dict | None:
    """Script bank counts for the dashboard chip (no ElevenLabs call: the status build has no key)."""
    try:
        from pipeline import bank
        its, c = bank.items(root), bank.cfg(root)
    except (FileNotFoundError, ValueError, KeyError):
        return None
    return {"scripts": len(its), "voiced": sum(i["voiced"] for i in its), "target": c["target"],
            "uses": sum(len(i["uses"]) for i in its)}


def next_action(chk: list[dict], job: dict | None, cands: dict | None) -> dict:
    bad = [c for c in chk if c["state"] == "fail"]
    if bad:
        c = bad[0]
        return {"step": 0, "who": "you", "title": c["name"], "why": c["says"], "fix": c["fix"], "links": c["links"],
                "left": len(bad)}
    if not job:
        return {"step": 1, "who": "robot", "idle": True, "title": "Wait for the 8 AM ideas", "why": "Nothing is in progress. New ideas arrive every morning at 8 AM Toronto time.",
                "fix": "Want them now? Press Run workflow.", "links": [["Start now", f"{GH}/actions/workflows/daily-affiliate.yml"]]}
    step, state = step_of(job)
    issue = job.get("outputs", {}).get("issue_url") or f"{GH}/issues"
    if state == "fail":
        log = (job.get("logs") or [{}])[-1].get("msg", "")
        m = re.search(r"Run: (https://\S+)", log)
        run = m.group(1) if m else f"{GH}/actions"
        why = log[: m.start()].strip() if m else log
        if "robot key" in log.lower():
            return {"step": step, "who": "you", "title": "Fix the robot key", "why": "The robot key saved in GitHub is not a Claude key, so the robot can't log in.",
                    "fix": "On your computer run: claude setup-token. Copy the line it prints (starts with sk-ant-oat01-) and save it as the AFFILIATE_CLAUDE_CODE_OAUTH_TOKEN secret (Update). Then tap Try again.",
                    "links": [["Open the secrets page", f"{GH}/settings/secrets/actions"], ["See the error", run]]}
        if "youtube" in log.lower() and "connect" in log.lower():
            return {"step": 6, "who": "you", "title": "Connect YouTube to post", "why": "Your video is approved, but the robot can't post until YouTube is connected.",
                    "fix": "Follow the YouTube steps (about 10 minutes, once), save the YOUTUBE_TOKEN_JSON secret, then tap Approve again.",
                    "links": [["YouTube steps", f"{GH}/blob/main/docs/setup.md#youtube"], ["Open the secrets page", f"{GH}/settings/secrets/actions"]]}
        if "used up its claude" in log.lower():
            return {"step": step, "who": "you", "bot": STEP_BOTS.get(step), "title": "The robot hit its Claude limit",
                    "why": why, "fix": "",
                    "links": [["See the error", run]]}
        if step == 6:
            return {"step": 6, "who": "you", "title": "Posting failed", "why": why or "The upload stopped with an error.",
                    "fix": "Open the error to see what YouTube said. When it's fixed, tap Approve again.",
                    "links": [["See the error", run]]}
        return {"step": step, "who": "you", "title": f"{FLOW[step]['name']} failed", "why": why or "The robot stopped with an error.",
                "fix": "Tap Try again. If it fails twice in a row, open the error and send it to Claude.",
                "links": [["See the error", run]]}
    if state == "done":
        return {"step": step, "who": "robot", "bot": "scout", "title": "Rejected. Nothing was posted." if step == 5 else "Posted to YouTube" if step == 6 else "Done",
                "why": "The Scout robot finds new ideas every morning at 8 AM. Want them sooner? Tap Get ideas now.", "fix": "", "links": [], "idle": True}
    if step == 2:
        rec = next((i + 1 for i, c in enumerate((cands or {}).get("candidates", [])) if c.get("recommended") and not c.get("used")), None)
        return {"step": 2, "who": "you", "title": "Pick an idea", "why": f"{job['id']} has 10 ideas ready" + (f"; the robot suggests #{rec}." if rec else "."),
                "fix": "", "links": []}
    if step == 5:
        rid = job.get("outputs", {}).get("build_run_id")
        watch = f"{GH}/actions/runs/{rid}#artifacts" if rid else issue
        return {"step": 5, "who": "you", "title": "Watch and approve", "why": f"The video for {job['id']} is ready and passed the checks.",
                "fix": "Tap Watch the video: it plays right here. Then Approve or Reject.",
                "links": [["Watch the video", watch], ["Open the issue", issue]]}
    return {"step": step, "who": "robot", "title": WORKING.get(step, FLOW[step]["name"] + "…"), "why": f"The robot is working on {job['id']}. Nothing to do.",
            "fix": "", "links": []}


def links_page(root: Path, jobs: list[dict], out_dir: Path) -> None:
    disc = _read(root / "templates" / "disclosure.json") or {}
    from pipeline.links import link as _link
    link = _link("elevenlabs", root)
    vids = [j for j in jobs if j.get("outputs", {}).get("youtube_url")][:12]
    btn = (f'<a class="b" href="{html.escape(link)}">Try ElevenLabs free</a>' if link.startswith("https://")
           else "<p>Link coming soon.</p>")
    items = "".join(f'<li><a href="{html.escape(j["outputs"]["youtube_url"])}">{html.escape(j.get("topic") or j["id"])}</a></li>' for j in vids)
    (out_dir / "links.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Links</title>
<style>body{{margin:0;background:#0b0d12;color:#eef0f6;font:17px/1.5 system-ui,sans-serif;display:grid;place-items:center;min-height:100vh;padding:20px}}
main{{max-width:440px;width:100%;text-align:center}}.d{{color:#c3c8d6;font-size:14px;background:#151922;border-radius:12px;padding:10px}}
.b{{display:block;margin:18px 0;background:#7c5cff;color:#fff;font-weight:800;padding:16px;border-radius:14px;text-decoration:none;font-size:19px}}
ul{{text-align:left;padding-left:20px}}a{{color:#9fc4ff}}</style></head><body><main>
<h1>AI voice tools</h1><p class="d">{html.escape(disc.get('description_first_line', '#ad'))}</p>{btn}
{f'<h2>Latest videos</h2><ul>{items}</ul>' if items else ''}</main></body></html>
""")


def youtube_limit_part(root: Path, jobs: list[dict]) -> dict:
    """YouTube's daily upload limit (Mitch, 2026-12-19): our posts today, the approved videos about to post, and any
    "quota used up" YouTube said today. The page adds the stock Shorts channel's count (same Google project)."""
    from pipeline import youtube_limit
    cfg = _read(root / "templates" / "youtube-limit.json") or {}
    waiting = [j["id"] for j in jobs if j.get("status") == "approved"]
    return youtube_limit.report("AI voice channel", jobs, int(cfg.get("daily_upload_budget") or 6), waiting,
                                shared_with=cfg.get("shared_with", None))


def build(root: Path = ROOT) -> dict:
    from pipeline import jobrecord
    jobs = jobrecord.all_jobs(root)
    program = _read(root / "templates" / "program.json") or {}
    metrics = _read(root / "data" / "metrics.json")
    cands = mark_used(newest_candidates(root), jobs)
    chk = checks(root, metrics, program, jobs)
    live = next((j for j in jobs if not (j["status"] == "rejected" or (j["stage"] == "track"))), None)
    nxt = next_action(chk, live, cands)
    cur = None
    if live:
        s, state = step_of(live)
        cur = {"id": live["id"], "topic": live.get("topic"), "step": s, "state": state,
               "issue_url": live.get("outputs", {}).get("issue_url"), "updated": live["timestamps"]["updated"]}
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": GH,
        "flow": FLOW,
        "next": nxt,
        "current": cur,
        "checks": chk,
        "jobs": [{k: j.get(k) for k in ("id", "topic", "stage", "status", "timestamps")} |
                 {"step": step_of(j)[0], "url": j.get("outputs", {}).get("youtube_url")} for j in jobs[:20]],
        "candidates": cands,
        "youtube_limit": youtube_limit_part(root, jobs),
        "bank": bank_part(root),
        "metrics": metrics,
        "program": {"chosen": program.get("chosen"), "runners_up": program.get("runners_up"), "checked_on": program.get("checked_on"),
                    "niche": program.get("niche"), "offers": program.get("offers")},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dashboard" / "status" / "status.json"))
    a = ap.parse_args(argv)
    s = build()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s, indent=1) + "\n")
    from pipeline import jobrecord
    links_page(ROOT, jobrecord.all_jobs(ROOT), out.parent)
    print(out)
    return 0


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
