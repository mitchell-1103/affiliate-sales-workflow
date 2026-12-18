"""Fills templates/money.json with today's USD->CAD rate from the Bank of Canada (free, no key).

python pipeline/fx.py        # keeps the old value if the Bank can't be reached
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=1"


def parse(payload: dict) -> tuple[float, str]:
    obs = payload["observations"][-1]
    return float(obs["FXUSDCAD"]["v"]), obs["d"]


def main(root: Path = ROOT) -> int:
    p = root / "templates" / "money.json"
    cur = json.loads(p.read_text())
    try:
        with urllib.request.urlopen(URL, timeout=20) as r:
            rate, day = parse(json.load(r))
    except Exception as e:  # noqa: BLE001
        print(f"Bank of Canada not reachable ({e}); kept {cur.get('usd_to_cad')}")
        return 0
    cur.update({"usd_to_cad": rate, "date": day, "source": "Bank of Canada daily rate (Valet API)"})
    p.write_text(json.dumps(cur, indent=2) + "\n")
    print(f"USD->CAD {rate} ({day})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
