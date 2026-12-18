# Project: AI-voice affiliate Shorts (ElevenLabs)

Sister project of the stock-market Shorts repo: same job records, same stages-and-approve flow, same dashboard look.
Goal (Mitch's master prompt): an audience on YouTube Shorts, TikTok and Reels that converts into affiliate sales,
about 80-90% automated, with Mitch deciding the topic and approving every video.

## The offer
The program, its terms, sources and the date they were checked live only in templates/program.json. Never quote a
commission, price or plan detail that is not there or in a script's sourced facts. Re-check the terms every 30 days.

## Disclosure (Canada, every video, never optional)
- Description first line: templates/disclosure.json description_first_line (#ad #affiliate, "I earn a commission").
- On screen: the "#ad · affiliate link" badge from 0.0 s for at least 3 s, inside the safe zone.
- YouTube "Includes paid promotion" on; TikTok and Instagram branded-content toggles on.
- AI voice or AI visuals shown as the product: #MadeWithAI.
pipeline/compliance.py enforces it and blocks the job.

## Honesty
- No income claims, no "get rich", no guarantees, no fake urgency, no implied partnership with ElevenLabs.
- Every number comes from a source. Funnel numbers come only from real exports (pipeline/funnel.py); missing = grey.
- Never clone or imitate a real person's, celebrity's or creator's voice. Mitch's own voice or library voices only.

## Content (master prompt flaws 1 and 3)
Useful or entertaining first, the product second. Mix per 7 videos: about 3 reach, 2 consideration, 2 buyer
(templates/formats.json). Formats are "unvalidated" until our own YouTube Studio numbers prove them.

## Hook, length and layout (same as the Shorts channel)
Hook shown and spoken at 0.0 s, passes the stranger test, no filler. 20-45 s. New visual every 4 s at most.
1080x1920. All text inside templates/brand.json safe_zone_px. Loopable ending, one comment question.

## Job records
jobs/aff-NNNN.json. Stages: research, script, video, review, publish, track (pipeline/jobrecord.py).
Statuses: queued, running, done, failed, awaiting, approved, rejected. research and review end in "awaiting".
Only the dashboard's Approve button or Mitch's own "approve" reply may set approved. No agent ever approves.

## Files per job
data/research/<date>/candidates.json · data/<id>/topic.json · scripts/<id>.json · assets/<id>/ (voice.mp3, sources.json)
· video/<id>/ (HyperFrames project) · output/<id>.mp4

## Skills (installed from skills-lock.json by tools/install-skills.sh)
- /last30days: research (researcher). /hyperframes: video (video-maker). /impeccable: any change to the dashboard or a landing page.
- Claude's loop is NOT set up (Mitch, 2026-12-18: hold for now).

## Secrets
.env locally, GitHub secrets in Actions: CLAUDE_CODE_OAUTH_TOKEN, AFFILIATE_LINK, ELEVENLABS_API_KEY (optional),
SCRAPECREATORS_API_KEY (optional, more last30days sources). Never print or commit them.
