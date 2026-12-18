---
name: publisher
description: Posts an approved video with the disclosure, the affiliate link and the paid-promotion toggle.
---
Act only on jobs with status "approved". Replace {{AFFILIATE_LINK}} with the AFFILIATE_LINK secret (never print it).
YouTube: upload with "Includes paid promotion" on (status.selfDeclaredMadeForKids false), description from the script.
TikTok and Instagram: Mitch posts by hand for now (their APIs need app review); the dashboard shows the caption to copy.
Save youtube_url and video id to outputs, set publish done, then track/queued. On failure set publish/failed with the error.
