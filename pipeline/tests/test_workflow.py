import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline import compliance, compose, funnel, jobrecord, status_build  # noqa: E402
from pipeline.issuebot import handle  # noqa: E402

SAMPLE = json.loads((ROOT / "scripts" / "aff-0000.json").read_text())


@pytest.fixture
def root(tmp_path):
    shutil.copytree(ROOT / "templates", tmp_path / "templates")
    (tmp_path / "jobs").mkdir()
    return tmp_path


def test_sample_script_passes():
    assert compliance.check(SAMPLE)["ok"]


@pytest.mark.parametrize("mutate,needle", [
    (lambda s: s.update(description="Try it: {{AFFILIATE_LINK}}"), "#ad"),
    (lambda s: s.update(disclosure_seconds=1), "on-screen disclosure"),
    (lambda s: s["scenes"].append({"text": "Make $500 a day", "say": "x", "seconds": 3}), "banned claim"),
    (lambda s: s["scenes"].append({"text": "Plans from $5", "say": "x", "seconds": 3}), "not in a sourced fact"),
    (lambda s: s.update(hook="So, is this voice real?"), "filler"),
    (lambda s: s.update(scenes=s["scenes"][:2]), "must be 20-45s"),
    (lambda s: s.update(description=s["description"].replace("#MadeWithAI", "")), "#MadeWithAI"),
])
def test_compliance_blocks(mutate, needle):
    s = copy.deepcopy(SAMPLE)
    mutate(s)
    r = compliance.check(s)
    assert not r["ok"] and any(needle in e for e in r["errors"]), r["errors"]


def test_compose_disclosure_and_safe_zone():
    h = compose.build(SAMPLE)
    assert "#ad · affiliate link" in h and 'data-duration="4.30"' in h  # 4 s x final_speed 1.075
    assert "top:250px" in h and "bottom:538px" in h and f'data-duration="{round(sum(float(x["seconds"]) for x in SAMPLE["scenes"]), 2)}"' in h


def test_agents_cannot_approve(root):
    job = jobrecord.create("x", root)
    jobrecord.set_status(job, "review", "awaiting")
    with pytest.raises(PermissionError):
        jobrecord.set_status(job, "review", "approved")


def _candidates(root, sample=False):
    d = root / "data" / "research" / "2026-12-18"
    d.mkdir(parents=True)
    (d / "candidates.json").write_text(json.dumps({"sample": sample, "candidates": [
        {"title": "Guess the voice", "intent": "reach", "format": "A01"},
        {"title": "Bad", "rejected": True}]}))


def test_issue_reply_flow(root):
    _candidates(root)
    job = jobrecord.create("", root)
    jobrecord.set_status(job, "research", "awaiting")
    jobrecord.save(job, root)
    assert handle(job["id"], "pick 1", "someone", "mitchell-1103", "OWNER", root).startswith("ignored")
    assert handle(job["id"], "pick 1", "Mitchell-1103", "mitchell-1103", "CONTRIBUTOR", root).startswith("ignored")
    with pytest.raises(ValueError):
        handle(job["id"], "pick 2", "mitchell-1103", "mitchell-1103", "OWNER", root)
    assert handle(job["id"], "pick 1", "mitchell-1103", "mitchell-1103", "OWNER", root).startswith("Picked")
    j = jobrecord.load(job["id"], root)
    assert (j["stage"], j["status"]) == ("script", "queued")
    assert (root / "data" / job["id"] / "topic.json").exists()
    with pytest.raises(ValueError):
        handle(job["id"], "approve", "mitchell-1103", "mitchell-1103", "OWNER", root)
    jobrecord.set_status(j, "review", "awaiting")
    jobrecord.save(j, root)
    assert handle(job["id"], "Approve!", "mitchell-1103", "mitchell-1103", "OWNER", root).startswith("Approved")


def test_sample_candidates_cannot_be_picked(root):
    _candidates(root, sample=True)
    job = jobrecord.create("", root)
    jobrecord.set_status(job, "research", "awaiting")
    jobrecord.save(job, root)
    with pytest.raises(ValueError):
        handle(job["id"], "pick 1", "mitchell-1103", "mitchell-1103", "OWNER", root)


def test_funnel_only_real_numbers(root):
    m = funnel.build(root)
    assert m["views"] is None and m["click_rate"] is None and m["commission_cad"] is None
    imp = root / "data" / "imports"
    imp.mkdir(parents=True)
    (imp / "youtube-2026-12-18.csv").write_text("Content,Video title,Views\nTotal,,\nabc,Guess,12000\ndef,Clone,8000\n")
    (imp / "partnerstack-2026-12-18.csv").write_text("Date,Clicks,Leads,Customers,Commission\n2026-12-01,200,20,4,\"$26.40\"\n")
    (root / "templates" / "money.json").write_text(json.dumps({"usd_to_cad": 1.4, "date": "2026-12-18"}))
    m = funnel.build(root)
    assert m["views"] == 20000 and m["clicks"] == 200 and m["signups"] == 20 and m["customers"] == 4
    assert m["click_rate"] == 0.01 and m["paid_rate"] == 0.2 and m["commission_cad"] == 36.96


def test_status_build(root):
    s = status_build.build(root)
    assert s["program"]["offers"][0]["id"] == "elevenlabs" and s["jobs"] == [] and s["metrics"] is None


def test_next_action_setup_first(root, monkeypatch):
    for k in ("AFFILIATE_LINK", "CLAUDE_CODE_OAUTH_TOKEN", "YOUTUBE_TOKEN_JSON"):
        monkeypatch.delenv(k, raising=False)
        monkeypatch.delenv("HAS_" + k, raising=False)
    s = status_build.build(root)
    assert s["next"]["step"] == 0 and s["next"]["title"] == "Robot key"
    assert next(c for c in s["checks"] if c["id"] == "join")["ok"]  # referral link in program.json
    assert all(c["links"] for c in s["checks"] if c["state"] != "ok")
    assert s["next"]["left"] == 1


def test_next_action_follows_job(root, monkeypatch):
    for k in ("AFFILIATE_LINK", "CLAUDE_CODE_OAUTH_TOKEN", "YOUTUBE_TOKEN_JSON"):
        monkeypatch.setenv("HAS_" + k, "true")
    s = status_build.build(root)
    assert s["next"]["step"] == 1 and s["next"]["who"] == "robot"
    _candidates(root)
    job = jobrecord.create("", root)
    jobrecord.set_status(job, "research", "awaiting")
    job["outputs"]["issue_url"] = "https://github.com/x/y/issues/1"
    jobrecord.save(job, root)
    s = status_build.build(root)
    assert (s["next"]["step"], s["next"]["who"]) == (2, "you") and s["next"]["links"] == []  # picking happens on the dashboard
    jobrecord.set_status(job, "video", "failed", "render crashed")
    jobrecord.save(job, root)
    s = status_build.build(root)
    assert s["current"]["state"] == "fail" and "render crashed" in s["next"]["why"]


def test_publish_body_flags():
    from pipeline.publish import build_body
    b = build_body(SAMPLE, "https://try.elevenlabs.io/abc")
    assert b["paidProductPlacementDetails"]["hasPaidProductPlacement"] is True
    assert b["status"]["containsSyntheticMedia"] is True
    assert "https://try.elevenlabs.io/abc" in b["snippet"]["description"]
    with pytest.raises(ValueError):
        build_body(SAMPLE, "")


def test_fx_parse():
    from pipeline.fx import parse
    assert parse({"observations": [{"d": "2026-12-17", "FXUSDCAD": {"v": "1.3790"}}]}) == (1.379, "2026-12-17")


def test_second_pick_and_retry(root, capsys):
    """A second pick is ignored (no second build); a failed build can be retried, a healthy one can't."""
    from pipeline import issuebot
    _candidates(root)
    job = jobrecord.create("", root)
    jobrecord.set_status(job, "research", "awaiting")
    jobrecord.save(job, root)
    assert handle(job["id"], "pick 1", "mitchell-1103", "mitchell-1103", "OWNER", root).startswith("Picked")
    issuebot.ROOT = root
    import dashboard.server as srv
    old = srv.ROOT
    srv.ROOT = root
    try:
        args = ["--job", job["id"], "--body", "pick 1", "--author", "mitchell-1103", "--approver", "mitchell-1103", "--association", "OWNER"]
        assert issuebot.main(args) == 0
        assert capsys.readouterr().out.startswith("ignored")
    finally:
        srv.ROOT = old
    with pytest.raises(ValueError):
        handle(job["id"], "retry", "mitchell-1103", "mitchell-1103", "OWNER", root)
    j = jobrecord.load(job["id"], root)
    jobrecord.set_status(j, "video", "failed", "The video maker finished without rendering a video. Run: https://github.com/x/actions/runs/1")
    jobrecord.save(j, root)
    assert handle(job["id"], "retry", "mitchell-1103", "mitchell-1103", "OWNER", root).startswith("Picked (retry)")
    assert jobrecord.load(job["id"], root)["stage"] == "script"


def test_failure_shows_exact_run(root, monkeypatch):
    monkeypatch.setattr(status_build, "checks", lambda *a, **k: [])
    job = jobrecord.create("", root)
    jobrecord.set_status(job, "video", "failed", "The video maker finished without rendering a video. Run: https://github.com/x/actions/runs/7")
    n = status_build.next_action([], job, None)
    assert n["title"] == "Make the video failed" and ["See the error", "https://github.com/x/actions/runs/7"] in n["links"]
    jobrecord.set_status(job, "script", "failed", "The robot key saved in GitHub is not a Claude key. Run: https://github.com/x/actions/runs/8")
    assert status_build.next_action([], job, None)["title"] == "Fix the robot key"


def test_price_never_says_dollars_twice():
    from pipeline import narrate
    s = json.loads((ROOT / "scripts" / "aff-0000.json").read_text())
    s = copy.deepcopy(s)
    s["scenes"][1]["say"] = "It costs $22 dollars a month."
    assert any("dollars twice" in e for e in compliance.check(s)["errors"])
    assert narrate.spoken("It costs $22 dollars a month.") == "It costs $22 a month."
    assert narrate.spoken("twenty dollars") == "twenty dollars"


def test_tested_hook_needs_proof_and_column_is_centred():

    s = json.loads((ROOT / "scripts" / "aff-0000.json").read_text())
    assert compliance.check(s)["ok"]
    s.pop("tested_proof")
    assert any("tested_proof" in e for e in compliance.check(s)["errors"])
    brand = json.loads((ROOT / "templates" / "brand.json").read_text())
    col = compose.column(brand)
    sz = brand["safe_zone_px"]
    assert col["left"] >= sz["left"] and col["right"] >= sz["right"]
    assert abs((col["left"] + (1080 - col["right"])) / 2 - col["axis"]) <= 1
    assert col["axis"] == 534.6          # 0.5 percent left of centre, like the Shorts channel
    html = compose.build(json.loads((ROOT / "scripts" / "aff-0000.json").read_text()))
    assert "--col-left:140px" in html and "left:var(--col-left)" in html
