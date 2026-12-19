"""Marks a job failed with a plain reason (from /tmp/why if a step wrote one) and the link to the run.

python tools/fail.py <job> "<what failed>" <run url>
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pipeline import jobrecord as J  # noqa: E402

job, what, url = sys.argv[1], sys.argv[2], sys.argv[3]
j = J.load(job)
if j["status"] not in ("failed", "awaiting"):
    why = open("/tmp/why").read().strip() if os.path.exists("/tmp/why") else f"{what} stopped with an error."
    log = open("/tmp/claude.log", errors="replace").read() if os.path.exists("/tmp/claude.log") else ""
    m = re.search(r"hit your ([^\n]*?limit)[^\n]*?resets ([^\n]+)", log)
    if not os.path.exists("/tmp/why") and m:
        why = (f"The robot used up its Claude {m.group(1)} (it resets {m.group(2).strip()}). "
               "Nothing is broken: tap Try again after that time.")
    stage = "publish" if j["status"] == "approved" else j["stage"]
    J.set_status(j, stage, "failed", f"{why} Run: {url}")
    J.save(j)
print(j["stage"], j["status"])
