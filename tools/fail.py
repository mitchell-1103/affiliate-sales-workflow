"""Marks a job failed with a plain reason (from /tmp/why if a step wrote one) and the link to the run.

python tools/fail.py <job> "<what failed>" <run url>
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pipeline import jobrecord as J  # noqa: E402

job, what, url = sys.argv[1], sys.argv[2], sys.argv[3]
j = J.load(job)
if j["status"] not in ("failed", "awaiting"):
    why = open("/tmp/why").read().strip() if os.path.exists("/tmp/why") else f"{what} stopped with an error."
    stage = "publish" if j["status"] == "approved" else j["stage"]
    J.set_status(j, stage, "failed", f"{why} Run: {url}")
    J.save(j)
print(j["stage"], j["status"])
