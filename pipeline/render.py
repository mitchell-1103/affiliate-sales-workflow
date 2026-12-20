"""Renders video/<id>/ with the HyperFrames CLI (pinned version) to output/<id>.mp4, then checks it.

Hard rule (Mitch, 2026-12-20, every short-form video): the finished video plays templates/brand.json final_speed
(1.075) times faster. The speed-up runs once, here, on the rendered mp4: picture, voice, burned-in captions, cuts and
animations together (setpts + atempo, pitch kept), so everything stays in sync. assets/<id>/timing.json records it.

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


def final_speed(root: Path = ROOT) -> float:
    try:
        v = float((json.loads((root / "templates" / "brand.json").read_text()).get("final_speed") or {}).get("factor", 1.0))
    except (OSError, ValueError, TypeError):
        return 1.0
    return v if 1.0 <= v <= 1.2 else 1.0


def has_audio(mp4: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
                        str(mp4)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def speed_up(src: Path, dst: Path, k: float) -> None:
    """The whole video k times faster, once: picture (setpts) and sound (atempo keeps the pitch)."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter:v", f"setpts=PTS/{k:.4f}"]
    cmd += ["-filter:a", f"atempo={k:.4f}", "-c:a", "aac", "-b:a", "192k"] if has_audio(src) else ["-an"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18", "-movflags", "+faststart", str(dst)]
    subprocess.run(cmd, check=True)


def record_speed(job: str, k: float, root: Path = ROOT) -> None:
    """timing.json and words.json are on the build clock; readers divide by this to get the finished video's clock."""
    t = root / "assets" / job / "timing.json"
    if t.exists():
        j = json.loads(t.read_text())
        j["final_speed"] = k
        t.write_text(json.dumps(j, indent=1) + "\n")


def check_speed(job: str, root: Path = ROOT) -> list[str]:
    """Build gate: the finished mp4 went through the final speed-up (an agent must never render around render.py)."""
    k, t, out = final_speed(root), root / "assets" / job / "timing.json", root / "output" / f"{job}.mp4"
    if k == 1.0:
        return []
    if not t.exists():
        return [f"no assets/{job}/timing.json: run pipeline/narrate.py, then pipeline/render.py"]
    tj = json.loads(t.read_text())
    if float(tj.get("final_speed") or 1.0) != k:
        return [f"output/{job}.mp4 was not sped up {k}x: render it with pipeline/render.py --job {job} (hard rule, Mitch 2026-12-20)"]
    want = sum(float(s) for s in tj.get("scene_seconds", [])) / k
    got = probe(out)["seconds"] if out.exists() else 0.0
    if want and abs(got - want) > 1.0:
        return [f"output/{job}.mp4 is {got:.1f} s but the voice at {k}x is {want:.1f} s: re-render with pipeline/render.py"]
    return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--quality", default="looks", choices=["draft", "looks", "delivery"])
    ap.add_argument("--check", action="store_true", help="only check that the finished video got the final speed-up")
    a = ap.parse_args(argv)
    if a.check:
        errs = check_speed(a.job)
        print("\n".join(errs) if errs else f"OK: plays {final_speed()}x")
        return 1 if errs else 0
    proj = ROOT / "video" / a.job
    if not (proj / "index.html").exists():
        print(f"no {proj}/index.html: run pipeline/compose.py --job {a.job} first")
        return 1
    lint = hf(["lint"], proj)
    print(lint.stdout[-1500:] or lint.stderr[-1500:])
    out = ROOT / "output" / f"{a.job}.mp4"
    out.parent.mkdir(exist_ok=True)
    raw = out.with_name(f"{a.job}.build.mp4")
    raw.unlink(missing_ok=True)
    r = hf(["render", "--quality", a.quality, "-o", str(raw)], proj)
    if r.returncode or not raw.exists() or raw.stat().st_size == 0:
        print((r.stdout + r.stderr)[-3000:])
        return 1
    k = final_speed()
    if k != 1.0:
        speed_up(raw, out, k)
        raw.unlink()
    else:
        raw.replace(out)
    record_speed(a.job, k)
    print(f"finished video plays {k}x (templates/brand.json final_speed)")
    info = probe(out)
    print(json.dumps(info))
    if (info["width"], info["height"]) != (1080, 1920):
        print("ERROR: not 1080x1920")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
