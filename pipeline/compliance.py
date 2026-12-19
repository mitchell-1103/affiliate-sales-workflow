"""Checks a script before it can reach review: disclosure, banned claims, facts with sources, length.

python pipeline/compliance.py --job aff-0001      # exit 1 on any error
Errors block the job; warnings are logged. Rules: templates/disclosure.json, templates/brand.json, CLAUDE.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str) -> dict:
    return json.loads((ROOT / "templates" / name).read_text())


# "$20 dollars", "$5.99 USD", "$1M dollars": the $ sign is already read as "dollars".
DOUBLE_DOLLAR = re.compile(r"\$\s?\d[\d,.]*\s*(?:k|m|million|billion|thousand)?\s+(?:us\s+)?(?:dollars?|bucks|usd)\b", re.I)


def check(script: dict) -> dict:
    disc = _load("disclosure.json")
    brand = _load("brand.json")
    errors: list[str] = []
    warnings: list[str] = []

    desc = (script.get("description") or "").strip()
    first = desc.splitlines()[0].lower() if desc else ""
    for tag in disc["required_description_tags"]:
        if tag.lower() not in first:
            errors.append(f"description's first line must contain {tag} (Canadian disclosure: clear and up front)")
    if "commission" not in first:
        errors.append("description's first line must say you earn a commission")
    if "{{AFFILIATE_LINK}}" not in desc and "http" not in desc:
        errors.append("description has no affiliate link placeholder {{AFFILIATE_LINK}}")

    scenes = script.get("scenes") or []
    if not scenes:
        errors.append("script has no scenes")
    total = sum(float(s.get("seconds", 0)) for s in scenes)
    lo, hi = brand["video_seconds"]["min"], brand["video_seconds"]["max"]
    if scenes and not (lo <= total <= hi):
        errors.append(f"video is {total:.1f}s; must be {lo}-{hi}s")
    for i, s in enumerate(scenes):
        sec = float(s.get("seconds", 0))
        if sec > brand["scene_max_seconds"]:
            warnings.append(f"scene {i + 1} lasts {sec}s: change the visual at least every {brand['scene_max_seconds']}s")
        if sec < brand["scene_min_seconds"]:
            warnings.append(f"scene {i + 1} lasts only {sec}s")
    disclosed = script.get("disclosure_seconds", 0)
    if disclosed < disc["on_screen_min_seconds"]:
        errors.append(f"on-screen disclosure must show at least {disc['on_screen_min_seconds']}s (disclosure_seconds)")

    text = " ".join([script.get("title", ""), script.get("hook", ""), desc] +
                    [f"{s.get('text', '')} {s.get('say', '')}" for s in scenes]).lower()
    for pat in disc["banned_claims"]:
        if re.search(pat, text):
            errors.append(f"banned claim matches /{pat}/ (no income promises, no fake affiliation, no absolutes)")

    sourced = {f.get("claim", "").lower() for f in script.get("facts", []) if f.get("source")}
    for f in script.get("facts", []):
        if not f.get("source"):
            errors.append(f"fact without a source: {f.get('claim')!r}")
    for m in re.finditer(r"(\$\s?\d[\d,.]*|\d+(?:\.\d+)?\s?%)", text):
        tok = m.group(0).replace(" ", "")
        if not any(tok in c.replace(" ", "") for c in sourced):
            errors.append(f"number {tok} is not in a sourced fact (every price, % and stat needs a source)")

    hook = (script.get("hook") or "").strip()
    if not hook:
        errors.append("no hook")
    elif re.match(r"^(hey|so|today|did you know|in this video)\b", hook.lower()):
        errors.append("hook starts with filler; start on the claim, number or question")
    # Mitch, 2026-12-19, permanent: a price is said once ("twenty dollars"), never "dollars" twice ("$20 dollars").
    for i, sc in enumerate(scenes):
        for m in DOUBLE_DOLLAR.finditer(sc.get("say", "")):
            errors.append(f"scene {i + 1} says dollars twice: {m.group(0)!r}; write '$20' or '20 dollars', not both")
    if scenes and hook and hook.lower() not in (scenes[0].get("say", "") + " " + scenes[0].get("text", "")).lower():
        warnings.append("scene 1 should show and say the hook at 0.0 s")

    tags = script.get("hashtags", [])
    if not 3 <= len(tags) <= 5:
        warnings.append("use 3 to 5 hashtags")
    if script.get("uses_ai_media") and disc["ai_content_tag"].lower() not in desc.lower():
        errors.append(f"AI-made visuals or voice shown as the product: add {disc['ai_content_tag']}")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "seconds": total}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--job")
    g.add_argument("--file")
    a = ap.parse_args(argv)
    p = Path(a.file) if a.file else ROOT / "scripts" / f"{a.job}.json"
    res = check(json.loads(p.read_text()))
    for e in res["errors"]:
        print("ERROR", e)
    for w in res["warnings"]:
        print("warn ", w)
    print("OK" if res["ok"] else "FAILED", f"({res['seconds']:.1f}s)")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
