"""Does every scene fill the screen? Measures empty space inside the safe zone of the finished video.

    python pipeline/space_check.py --job aff-0001            (or --video file.mp4)

Mitch (2026-12-19): videos must look clean and fill up the space well. For the middle frame of every scene this finds
the tallest horizontal band inside templates/brand.json safe_zone_px with nothing in it (no edges: a flat or softly
graded background), as a percent of the safe zone's height. It looks at the finished pixels, so it also
catches what a layout plan misses (a card that faded out, an animation that ended early). Same limit as the Shorts channel (composition
max_empty_band_percent, 20 percent): above it the video-maker makes text bigger or adds a real visual; above
FAIL_PERCENT the reviewer fails the video. Free: ffmpeg only, no extra packages. Writes output/<id>.space.json.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1920
SCALE = 5                   # measure on a 216x384 copy: fast, and still finer than any caption line
EDGE = 18                   # grey-level step that counts as an edge (soft gradients and grain stay under it)
MIN_EDGES = 2               # edges a row needs to count as "something is here"
WARN_PERCENT = 20
FAIL_PERCENT = 30
AXIS_WARN_PERCENT = 1.5     # content centre may sit at most this far (percent of width) from the layout axis


def frame_gray(video: Path, t: float) -> bytes:
    w, h = W // SCALE, H // SCALE
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True)
    if len(r.stdout) < w * h:
        raise RuntimeError(f"no frame at {t:.2f}s")
    return r.stdout[: w * h]


def empty_band(px: bytes, safe: dict) -> tuple[float, int, int]:
    """(percent of the safe height, band top px, band bottom px) for the tallest empty band."""
    w, h = W // SCALE, H // SCALE
    top, bottom = safe["top"] // SCALE, (H - safe["bottom"]) // SCALE
    left, right = safe["left"] // SCALE, (W - safe["right"]) // SCALE
    best, run, start, best_at = 0, 0, top, top
    for y in range(top, bottom):
        row, nxt = y * w, min(y + 1, h - 1) * w
        edges = 0
        for x in range(left, right - 1):
            p = px[row + x]
            if abs(p - px[row + x + 1]) > EDGE or abs(p - px[nxt + x]) > EDGE:
                edges += 1
                if edges >= MIN_EDGES:
                    break
        if edges >= MIN_EDGES:
            run = 0
            continue
        if run == 0:
            start = y
        run += 1
        if run > best:
            best, best_at = run, start
    pct = 100.0 * best / max(bottom - top, 1)
    return round(pct, 1), best_at * SCALE, (best_at + best) * SCALE


def axis_x(b: dict) -> float:
    """The vertical axis everything lines up on: true centre shifted left by composition.center_shift_left_percent
    (Mitch: thumbs and the right-side buttons are on the right; 0.5 percent, same as the Shorts channel)."""
    shift = float((b.get("composition") or {}).get("center_shift_left_percent", 0))
    return W / 2 - W * shift / 100


def content_center(px: bytes, safe: dict) -> float | None:
    """Median horizontal centre (px) of the rows that hold something inside the safe zone: for each row, the middle
    of its leftmost and rightmost edge. Median, so a small corner badge does not pull it."""
    w = W // SCALE
    top, bottom = safe["top"] // SCALE, (H - safe["bottom"]) // SCALE
    left, right = safe["left"] // SCALE, (W - safe["right"]) // SCALE
    mids = []
    for y in range(top, bottom):
        row, nxt = y * w, (y + 1) * w
        xs = [x for x in range(left, right - 1)
              if abs(px[row + x] - px[row + x + 1]) > EDGE or abs(px[row + x] - px[nxt + x]) > EDGE]
        if len(xs) >= MIN_EDGES and xs[-1] - xs[0] > 6:
            mids.append((xs[0] + xs[-1] + 1) / 2 * SCALE)
    if not mids:
        return None
    mids.sort()
    return mids[len(mids) // 2]


def scene_middles(job: str | None, video: Path) -> list[float]:
    if job:
        t = ROOT / "assets" / job / "timing.json"
        n = ROOT / "assets" / job / "narration.json"
        if n.exists() and not t.exists():           # Shorts: scene times before the final speed-up
            k = speed()
            return [round((sc["start"] + sc["end"]) / 2 / k, 2) for sc in json.loads(n.read_text())["scenes"]]
        if t.exists():                              # affiliate: build clock; render.py records the final speed-up
            tj = json.loads(t.read_text())
            secs, out, at, k = tj["scene_seconds"], [], 0.0, float(tj.get("final_speed") or 1.0)
            for s in secs:
                out.append(round((at + s / 2) / k, 2))
                at += s
            return out
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True, check=True)
    dur = float(r.stdout.strip())
    return [round(x + 1.5, 2) for x in range(0, int(dur - 1), 3)]


def brand(root: Path = ROOT) -> dict:
    return json.loads((root / "templates" / "brand.json").read_text())


def speed(root: Path = ROOT) -> float:
    return float((brand(root).get("final_speed") or {}).get("factor", 1.0)) or 1.0


def safe_px(b: dict) -> dict:
    """safe_zone_px (affiliate) or safe_zone percents (Shorts), as pixels."""
    if "safe_zone_px" in b:
        return b["safe_zone_px"]
    z = b["safe_zone"]
    return {"top": round(H * z["top_percent"] / 100), "bottom": round(H * z["bottom_percent"] / 100),
            "left": round(W * z["left_percent"] / 100), "right": round(W * z["right_percent"] / 100)}


def check(video: Path, job: str | None = None, root: Path = ROOT) -> dict:
    b = brand(root)
    safe = safe_px(b)
    warn_at = float((b.get("composition") or {}).get("max_empty_band_percent", WARN_PERCENT))
    axis = axis_x(b)
    scenes = []
    for i, t in enumerate(scene_middles(job, video), 1):
        px = frame_gray(video, t)
        pct, top, bot = empty_band(px, safe)
        level = "fail" if pct > FAIL_PERCENT else "warn" if pct > warn_at else "ok"
        cx = content_center(px, safe)
        off = None if cx is None else round(100 * (cx - axis) / W, 1)
        scenes.append({"scene": i, "at_s": t, "empty_percent": pct, "band_px": [top, bot], "level": level,
                       "center_px": cx, "off_axis_percent": off,
                       "centered": off is None or abs(off) <= AXIS_WARN_PERCENT})
    worst = max(scenes, key=lambda s: s["empty_percent"]) if scenes else None
    res = {"ok": all(s["level"] != "fail" for s in scenes), "warn_percent": warn_at, "fail_percent": FAIL_PERCENT,
           "worst": worst, "axis_px": round(axis, 1), "centered": all(s["centered"] for s in scenes), "scenes": scenes}
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job")
    ap.add_argument("--video")
    a = ap.parse_args(argv)
    if not (a.job or a.video):
        ap.error("--job or --video")
    video = Path(a.video) if a.video else ROOT / "output" / f"{a.job}.mp4"
    res = check(video, a.job)
    for s in res["scenes"]:
        print(f"scene {s['scene']:>2} at {s['at_s']:>5.1f}s: {s['empty_percent']:>5.1f}% empty "
              f"(y {s['band_px'][0]}-{s['band_px'][1]} px) {s['level'].upper() if s['level'] != 'ok' else 'ok'}"
              + ("" if s["off_axis_percent"] is None else
                 f", centre {s['off_axis_percent']:+.1f}% from axis{'' if s['centered'] else ' OFF-CENTRE'}"))
    if a.job:
        (ROOT / "output").mkdir(exist_ok=True)
        (ROOT / "output" / f"{a.job}.space.json").write_text(json.dumps(res, indent=1) + "\n")
    w = res["worst"]
    print(("OK" if res["ok"] else "FAIL") + (f": worst scene {w['scene']} is {w['empty_percent']}% empty "
          f"(limit {res['warn_percent']:g}%, fail above {FAIL_PERCENT}%)" if w else ""))
    if not res["centered"]:
        print(f"WARN: content is not centred on the axis at x={res['axis_px']:g} px "
              f"(more than {AXIS_WARN_PERCENT:g}% of the width off): move the column, see templates/brand.json composition")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
