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
- YouTube agent skills (Mitch, 2026-12-19: all 12 of pedrambuilds/youtube-agent-skill, "apply whenever helpful"), copied
  unchanged at a pinned commit (.claude/skills/yt-skills.lock.json; tools/check_yt_skills.py fails on any change). In the flow:
  yt-retention (weekly "Retention notes" workflow + pipeline/retention.py -> data/retention/notes.md, read by script-writer
  and researcher), yt-script (its read-the-notes-first step), yt-hook (three openings), yt-human, yt-title, yt-seo
  (pipeline/yt_checks.py), yt-ideas (researcher outliers), yt-shorts (shorts.py check on every render: 9:16, length, sound).
  Local, with Claude in Chrome or in chat: yt-stats, yt-reply (drafts; posts only on Mitch's yes; any reply that names the
  product or link starts with "#ad"), yt-plan (a week plan that keeps the 3 reach / 2 consideration / 2 buyer mix), yt-script
  and yt-thumb when Mitch makes a video by hand, yt-retention by hand.
  This file wins where a skill differs (hook at 0.0 s, 20-45 s, Mitch approves every video).

## YouTube upload limit (Mitch, 2026-12-19, permanent, every dashboard that uploads)
The page (and the local one) shows YouTube's daily upload limit as a chip at the top, shared with the stock Shorts channel
(same Google project, about 6 uploads a day, resets at midnight Pacific = 3 AM Toronto). At the limit Approve and "Approve again"
go grey with the reason, and issuebot answers "approve" with "Can't post now" (nothing changes). templates/youtube-limit.json
holds the budget and the Shorts status.json address; status.json carries "youtube_limit"; publish.py records each upload.
pipeline/youtube_limit.py and dashboard/status/yt-limit.js are identical in both repos (templates/youtube-limit.lock.json).

## Secrets
.env locally, GitHub secrets in Actions: CLAUDE_CODE_OAUTH_TOKEN, AFFILIATE_LINK, ELEVENLABS_API_KEY (optional),
SCRAPECREATORS_API_KEY (optional, more last30days sources). Never print or commit them.

## No conflicts (Mitch, 2026-12-18, permanent)
- Research runs one at a time (job group affiliate-research); each issue's commands run one at a time (affiliate-issue-N).
  Only the approver's own pick/approve/reject/retry comments enter that queue. Reply runs check out the newest main,
  so a second "pick" is ignored. State is saved with tools/save.sh (rebase + 4 retries), failures with tools/fail.py
  (plain reason + run link). Every build step is its own named step: the dashboard reads them live.
- Commands: pick N, retry (re-runs a failed build), approve (also re-tries a failed post), reject.

## Dashboard robots (Mitch, 2026-12-18)
Helper (tools), Scout (ideas), Writer (script), Director (voice + video), Checker (review), Poster (YouTube), Counter (sales).
Each has its own colour and tool and moves only while it is really working. The page updates by itself (6 s while a
run is going); it never needs a refresh. Every problem names the cause and links to the exact failing step.
Unapproved videos never go anywhere public: the page plays the private build artifact with Mitch's token.

## Prices aloud (Mitch, 2026-12-19, permanent, every video)
Say a price once: "$20" or "twenty dollars", never "dollars" twice ("$20 dollars", "$5 USD"). compliance.py rejects it
in any scene's spoken line, and narrate.py strips a doubled word before the voice is made.

## Fill the screen (Mitch, 2026-12-19, permanent, every video)
Clean, efficient, and it fills up the space well. pipeline/space_check.py measures the finished pixels: the tallest empty
band inside the safe zone at the middle of each scene. The video-maker fixes anything over 20 percent (bigger text, a bigger
or extra real visual); the reviewer fails over 30 percent. Clean beats crowded: one idea per scene, three stacked elements at most.

## Centred (Mitch, 2026-12-20, permanent, every video)
Everything lines up on one vertical axis 0.5 percent left of the true centre (templates/brand.json composition, same as the
Shorts channel). The safe zone's own middle sat about 4 percent too far left; Mitch: "bring all elements right like 3%".
compose.py builds the column (--col-left/--col-right); space_check.py reports each scene's centre and flags more than
1.5 percent off the axis. The video-maker fixes it; the reviewer fails it.

## Show, don't claim (2026-12-19)
A demo line plays the real thing: scene "voice" (premade library voice) or "design" (Voice Design from a description) in
pipeline/narrate.py. Never say a voice, accent or effect is playing when the audio is only George.

## Everything plays faster: HARD RULE (Mitch, 2026-12-20, permanent, every short-form video, both repos)
"Speed up everything 5-10%, hard rule, to help with low attention span." templates/brand.json final_speed.factor 1.075:
pipeline/render.py speeds the finished mp4 up once after the HyperFrames render (setpts + atempo, pitch kept), so voice,
burned-in captions, cuts and animations get faster together and stay in sync. George stays at voice.speed 1.13 (never
sped up twice; heard about 1.21x, same as the Shorts channel at 1.08 x 1.13). Lengths (20-45 s, 4 s per visual, the 3 s #ad
badge) are measured on the finished video: compliance.py divides scene seconds by the factor, compose.py stretches the
badge. Always render with render.py; the build fails otherwise (`render.py --check`). Never lower it; change only on Mitch's
ask (pipeline/tests/test_speed_rule.py).

## Script bank (Mitch, 2026-12-20, permanent)
Build 12, then up to 24 evergreen scripts (bank/<id>/script.json, 3 hooks each, the 3/2/2 mix), voiced once by George and
reused with new visuals, hook, title, description and scene order each time. Every build tries a fresh script first
(`bank.py can-fresh`); when ElevenLabs can't voice one, it uses the best banked script (`bank.py choose`, `assemble`).
The "Fill the script bank" workflow writes a few scripts a day. Audio for a real video is made only on a paid ElevenLabs
plan: the free plan is non-commercial with attribution (billing docs, checked 2026-12-20); narrate.py and bank.py refuse it.
Settings: templates/script-bank.json. Everything still lines up: same offer, disclosure, honesty and George-only rules.

## Voice ranking (Mitch, 2026-12-28, permanent, both repos)
Mitch's voice ranking, every earlier voice one place down, none removed: 1 Chatterbox's own built-in voice (Resemble AI,
MIT, free; the bedtime shorts' narrator; exaggeration 0.5, cfg_weight 0.5; the Shorts repo's narrate.py
`--engine chatterbox --voice default`), 2 ElevenLabs George, 3 Qwen3-TTS Aiden, 4 Kokoro (bm_george, then am_michael).
On THIS channel George stays the narrator: the videos promote and demo ElevenLabs, and no video may present a voice as
made by ElevenLabs when it was not (Honesty, "Show, don't claim"). Chatterbox here only after Mitch asks for it, and then
only in a video that never says or implies its voice is ElevenLabs (for example a DataCamp video), with no ElevenLabs
demo lines in that voice. This pipeline has no Chatterbox engine yet.

## Voice (Mitch, 2026-12-18)
ElevenLabs premade "George" (JBFqnCBsd6RMkjVDRZzb), faster: speed 1.13 since 2026-12-19 (ffmpeg atempo, pitch kept; the whole video then plays 1.075x, see above), 0.2 s
between scenes, scenes as long as the voice. Settings in templates/brand.json voice. Change only when Mitch asks.

## Quality bar (Mitch, 2026-12-19, before production)
High-quality videos and animations only: captions synced word by word (words.json), motion in every scene, a real
visual per beat, no plain text on a flat background. Details in .claude/agents/video-maker.md; the reviewer fails it otherwise.
A preview of the current look is made by the "Sample video" workflow and plays on the dashboard.
