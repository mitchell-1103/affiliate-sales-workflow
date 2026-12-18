"""Renders video/<id>/ with the HyperFrames CLI (pinned version) to output/<id>.mp4, then checks it.

python pipeline/render.py --job aff-0001 [--quality draft|looks|delivery]
Needs Node 22.19+, FFmpeg and Chrome (`npx hyperframes browser ensure`).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HF_VERSION = os.environ.get("HYPERFRAMES_VERSION", "0.10.46")


def hf(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "HYPERFRAMES_SKIP_SKILLS": "1"}
    return subprocess.run(["npx", "-y", f"hyperframes@{HF_VERSION}", *args], cwd=cwd, env=env,
                          capture_output=True, text=True)


def probe(mp4: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(mp4)],
                       capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    return {"width": j["streams"][0]["width"], "height": j["streams"][0]["height"],
            "seconds": round(float(j["format"]["duration"]), 2)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--quality", default="looks", choices=["draft", "looks", "delivery"])
    a = ap.parse_args(argv)
    proj = ROOT / "video" / a.job
    if not (proj / "index.html").exists():
        print(f"no {proj}/index.html: run pipeline/compose.py --job {a.job} first")
        return 1
    lint = hf(["lint"], proj)
    print(lint.stdout[-1500:] or lint.stderr[-1500:])
    out = ROOT / "output" / f"{a.job}.mp4"
    out.parent.mkdir(exist_ok=True)
    r = hf(["render", "--quality", a.quality, "-o", str(out)], proj)
    if r.returncode or not out.exists() or out.stat().st_size == 0:
        print((r.stdout + r.stderr)[-3000:])
        return 1
    info = probe(out)
    print(json.dumps(info))
    if (info["width"], info["height"]) != (1080, 1920):
        print("ERROR: not 1080x1920")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
