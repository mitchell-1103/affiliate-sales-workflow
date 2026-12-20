"""Turns scripts/<id>.json into a HyperFrames composition (video/<id>/index.html), 1080x1920.

python pipeline/compose.py --job aff-0001
Every text box sits inside templates/brand.json safe_zone_px; the #ad disclosure stays on screen
for disclosure_seconds from 0.0 s (Canadian rule: clear, up front). Render with pipeline/render.py.
The video-maker agent may restyle the composition with the /hyperframes skill, but must keep the
safe zone, the disclosure and the scene timing.
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def column(brand: dict) -> dict:
    """The centred content column: axis = true centre moved left by composition.center_shift_left_percent, and the
    column reaches the safe zone's right edge with the same distance on the left (never past the left safe edge)."""
    W, sz = brand["width"], brand["safe_zone_px"]
    axis = W / 2 - W * float((brand.get("composition") or {}).get("center_shift_left_percent", 0)) / 100
    half = min(axis - sz["left"], (W - sz["right"]) - axis)
    left = round(axis - half)
    return {"axis": round(axis, 1), "left": left, "right": W - round(axis + half), "width": round(2 * half)}


def build(script: dict, audio: str | None = None) -> str:
    brand = json.loads((ROOT / "templates" / "brand.json").read_text())
    disc = json.loads((ROOT / "templates" / "disclosure.json").read_text())
    c, sz = brand["colors"], brand["safe_zone_px"]
    W, H = brand["width"], brand["height"]
    col = column(brand)
    scenes = script["scenes"]
    total = round(sum(float(s["seconds"]) for s in scenes), 2)
    # The badge is timed on the build clock; the finished video plays final_speed faster, so it stays long enough there.
    k = float((brand.get("final_speed") or {}).get("factor", 1.0)) or 1.0
    dsec = max(float(script.get("disclosure_seconds", disc["on_screen_min_seconds"])), disc["on_screen_min_seconds"]) * k
    dsec = min(dsec, total)
    clips, anims, t = [], [], 0.0
    for i, s in enumerate(scenes):
        d = float(s["seconds"])
        big = "big" if i == 0 else ""
        sub = f'<p class="sub">{html.escape(s.get("sub", ""))}</p>' if s.get("sub") else ""
        clips.append(
            f'<section id="s{i}" class="clip scene {big}" data-start="{t:.2f}" data-duration="{d:.2f}" data-track-index="1">'
            f'<h1>{html.escape(s["text"])}</h1>{sub}</section>')
        # first scene is on screen at 0.0 s with no fade (hook rule); later scenes pop in fast
        if i:
            anims.append(f'tl.fromTo("#s{i} h1",{{y:40,opacity:0}},{{y:0,opacity:1,duration:.25,ease:"power3.out"}},{t:.2f});')
        anims.append(f'tl.fromTo("#s{i} h1",{{scale:1}},{{scale:1.04,duration:{d:.2f},ease:"none"}},{t:.2f});')
        t += d
    audio_tag = (f'<audio class="clip" src="{html.escape(audio)}" data-start="0" data-duration="{total}" data-track-index="3"></audio>'
                 if audio else "")
    return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head><meta charset="UTF-8"><meta name="viewport" content="width={W}, height={H}">
<script src="gsap.min.js"></script>
<style>
:root{{--ground:{c['ground']};--ink:{c['ink']};--accent:{c['accent']};--muted:{c['muted']};
 --axis:{col['axis']}px;--col-left:{col['left']}px;--col-right:{col['right']}px}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:radial-gradient(1200px 900px at 50% 20%,#1a2140,var(--ground))}}
#root{{position:relative;width:100%;height:100%;font-family:{brand['fonts']['display']};color:var(--ink)}}
.scene{{position:absolute;top:{sz['top']}px;bottom:{sz['bottom']}px;left:var(--col-left);right:var(--col-right);
 display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:28px}}
.scene h1{{font-size:92px;font-weight:800;line-height:1.08;letter-spacing:-.02em}}
.scene.big h1{{font-size:110px;color:#fff}}
.scene .sub{{font-size:46px;color:var(--muted);font-family:{brand['fonts']['body']}}}
#ad{{position:absolute;top:{sz['top'] + 10}px;left:var(--col-left);font:700 34px {brand['fonts']['body']};
 background:#000c;color:#fff;border:2px solid var(--accent);border-radius:14px;padding:8px 16px}}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">
{''.join(clips)}
<div id="ad" class="clip" data-start="0" data-duration="{dsec:.2f}" data-track-index="2">{html.escape(disc['on_screen_text'])}</div>
{audio_tag}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(anims)}
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body></html>
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--script", help="default scripts/<job>.json")
    a = ap.parse_args(argv)
    script = json.loads(Path(a.script or ROOT / "scripts" / f"{a.job}.json").read_text())
    timing = ROOT / "assets" / a.job / "timing.json"
    if timing.exists():  # scenes stretch to fit the spoken lines (pipeline/narrate.py)
        for s, sec in zip(script["scenes"], json.loads(timing.read_text())["scene_seconds"]):
            s["seconds"] = sec
    out = ROOT / "video" / a.job
    out.mkdir(parents=True, exist_ok=True)
    audio = None
    voice = ROOT / "assets" / a.job / "voice.mp3"
    if voice.exists():
        shutil.copy(voice, out / "voice.mp3")
        audio = "voice.mp3"
    shutil.copy(ROOT / "assets" / "vendor" / "gsap.min.js", out / "gsap.min.js")
    (out / "index.html").write_text(build(script, audio))
    meta = {"id": a.job, "name": a.job}
    (out / "meta.json").write_text(json.dumps(meta) + "\n")
    print(out / "index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
