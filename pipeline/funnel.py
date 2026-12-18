"""Builds the sales funnel from real exports only: views -> link clicks -> sign-ups -> paying customers -> commission.

python pipeline/funnel.py            # reads data/imports/*.csv (+ data/metrics-manual.json), writes data/metrics.json
Put exports in data/imports/:
  partnerstack-*.csv   PartnerStack > Reports export (columns matched by name: clicks, leads/signups, customers, commission)
  youtube-*.csv        YouTube Studio > Analytics > Advanced > Export (Views column; per-video rows)
A number we have no export for stays null and the dashboard shows it grey. Never invented, never projected.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALIASES = {
    "views": ["views"],
    "clicks": ["clicks", "link clicks", "external clicks"],
    "signups": ["signups", "sign ups", "sign-ups", "leads", "referrals"],
    "customers": ["customers", "paid customers", "conversions", "paying customers"],
    "commission_usd": ["commission", "commissions", "earnings", "rewards", "commission (usd)", "amount"],
}


def _num(v) -> float | None:
    if v is None:
        return None
    s = re.sub(r"[^\d.\-]", "", str(v))
    try:
        return float(s) if s not in ("", "-", ".") else None
    except ValueError:
        return None


def _col(header: list[str], key: str) -> int | None:
    low = [h.strip().lower() for h in header]
    for alias in ALIASES[key]:
        if alias in low:
            return low.index(alias)
    return None


def read_csv(p: Path, keys: list[str]) -> dict:
    out: dict[str, float | None] = {k: None for k in keys}
    with p.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        return out
    header, body = rows[0], rows[1:]
    for k in keys:
        i = _col(header, k)
        if i is None:
            continue
        total = 0.0
        for r in body:
            if i < len(r) and r and not str(r[0]).strip().lower().startswith("total"):
                n = _num(r[i])
                total += n or 0
        out[k] = total
    return out


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return a + b


def build(root: Path = ROOT) -> dict:
    imp = root / "data" / "imports"
    m: dict = {k: None for k in ALIASES}
    used = []
    for p in sorted(imp.glob("youtube-*.csv")) if imp.exists() else []:
        r = read_csv(p, ["views", "clicks"])
        m["views"] = _add(m["views"], r["views"])
        m["clicks"] = _add(m["clicks"], r["clicks"])
        used.append(p.name)
    for p in sorted(imp.glob("partnerstack-*.csv")) if imp.exists() else []:
        r = read_csv(p, ["clicks", "signups", "customers", "commission_usd"])
        for k in ("signups", "customers", "commission_usd"):
            m[k] = _add(m[k], r[k])
        if r["clicks"] is not None:  # the program's own click count is the better number
            m["clicks"] = r["clicks"] if m["clicks"] is None else max(m["clicks"], r["clicks"])
        used.append(p.name)
    manual = root / "data" / "metrics-manual.json"
    if manual.exists():
        for k, v in json.loads(manual.read_text()).items():
            if k in m and v is not None:
                m[k] = float(v)
        used.append(manual.name)

    def rate(a, b):
        return round(a / b, 4) if a is not None and b else None

    fx = json.loads((root / "templates" / "money.json").read_text()) if (root / "templates" / "money.json").exists() else {}
    usd_cad = fx.get("usd_to_cad")
    m.update({
        "click_rate": rate(m["clicks"], m["views"]),
        "signup_rate": rate(m["signups"], m["clicks"]),
        "paid_rate": rate(m["customers"], m["signups"]),
        "earnings_per_click_usd": rate(m["commission_usd"], m["clicks"]),
        "commission_per_1000_views_usd": round(m["commission_usd"] / m["views"] * 1000, 2) if m["commission_usd"] is not None and m["views"] else None,
        "commission_cad": round(m["commission_usd"] * usd_cad, 2) if m["commission_usd"] is not None and usd_cad else None,
        "usd_to_cad": usd_cad, "usd_to_cad_date": fx.get("date"),
        "sources": used,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    return m


def main() -> int:
    m = build()
    out = ROOT / "data" / "metrics.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(m, indent=2) + "\n")
    print(json.dumps({k: m[k] for k in ("views", "clicks", "signups", "customers", "commission_usd")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
