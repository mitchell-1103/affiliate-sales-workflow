# Affiliate sales workflow

Automated short-form videos that sell one affiliate offer: **ElevenLabs** (AI voice), 22% of every payment for
12 months through PartnerStack, open to Canadians. Why this program: templates/program.json.

Pipeline (same shape as the Shorts repo):
research (Last 30 Days) -> **you pick** -> script (compliance check) -> video (ElevenLabs voice + HyperFrames) -> review -> **you approve** -> publish -> track sales.

```
tools/install-skills.sh                 # Last 30 Days, HyperFrames, Impeccable (pinned in skills-lock.json)
python dashboard/server.py              # dashboard with buttons: http://127.0.0.1:8766
python pipeline/compliance.py --job aff-0001
python pipeline/compose.py --job aff-0001 && python pipeline/render.py --job aff-0001
python pipeline/funnel.py               # after dropping exports into data/imports/
python -m pytest pipeline/tests -q
```

Live dashboard: https://mitchell-1103.github.io/affiliate-sales-workflow/ (refreshes every 30 min and after every run).

Dashboard: the same dark status page as the Shorts channel: current video with step pills, the sales funnel
(views -> clicks -> sign-ups -> paying customers -> commission in USD and CAD), the agent crew, topic candidates with
Pick, the video list, the program card and skill status. It is also built by .github/workflows/status.yml for GitHub Pages (read-only).

Setup checklist: docs/setup.md. Rules: CLAUDE.md.
