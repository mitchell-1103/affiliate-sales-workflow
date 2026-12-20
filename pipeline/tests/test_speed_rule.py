"""Hard rule (Mitch, 2026-12-20, every short-form video): everything plays 5-10 percent faster for low attention spans.

render.py speeds the finished video up once (templates/brand.json final_speed 1.075): picture, voice, captions, cuts and
animations together. George stays at voice.speed 1.13, so he is never sped up twice (heard ~1.21x, like the Shorts channel).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipeline import compliance, compose, render  # noqa: E402


def brand():
    return json.loads((ROOT / "templates" / "brand.json").read_text())


def test_finished_video_speed_is_the_hard_rule():
    assert brand()["final_speed"]["factor"] == 1.075
    assert render.final_speed() == 1.075
    assert brand()["voice"]["speed"] == 1.13          # the voice is not sped up a second time


def test_lengths_are_measured_on_the_finished_video():
    script = json.loads((ROOT / "scripts" / "aff-0004.json").read_text())
    res = compliance.check(script)
    build = sum(float(s["seconds"]) for s in script["scenes"])
    assert abs(res["seconds"] - build / 1.075) < 0.01


def test_ad_badge_lasts_3_s_after_the_speed_up():
    script = json.loads((ROOT / "scripts" / "aff-0004.json").read_text())
    script["disclosure_seconds"] = 3
    page = compose.build(script)
    assert 'id="ad" class="clip" data-start="0" data-duration="3.2' in page   # 3 x 1.075 = 3.225 s build clock


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_speed_up_shortens_picture_and_sound_together(tmp_path):
    src, dst = tmp_path / "a.mp4", tmp_path / "b.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=108x192:rate=25:duration=4.3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=4.3", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(src)], check=True)
    render.speed_up(src, dst, 1.075)
    assert abs(render.probe(dst)["seconds"] - 4.3 / 1.075) < 0.1
    a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration",
                        "-of", "csv=p=0", str(dst)], capture_output=True, text=True).stdout.strip()
    assert abs(float(a) - 4.3 / 1.075) < 0.1


def test_check_fails_a_video_that_skipped_the_speed_up(tmp_path):
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "brand.json").write_text(json.dumps({"final_speed": {"factor": 1.075}}))
    (tmp_path / "assets" / "j").mkdir(parents=True)
    t = tmp_path / "assets" / "j" / "timing.json"
    t.write_text(json.dumps({"scene_seconds": [3, 3]}))
    assert render.check_speed("j", tmp_path)
    render.record_speed("j", 1.075, tmp_path)
    assert json.loads(t.read_text())["final_speed"] == 1.075
