# Setup (once)

1. **Join the program**: apply at https://elevenlabs.io/affiliate (PartnerStack). Payout: direct deposit to a Canadian bank or PayPal.
   Copy your referral link. Ask PartnerStack for the cookie length and put it in templates/program.json.
2. **Secrets** (repo Settings > Secrets and variables > Actions):
   - CLAUDE_CODE_OAUTH_TOKEN (same as the Shorts repo; `claude setup-token`)
   - AFFILIATE_LINK (your PartnerStack link)
   - ELEVENLABS_API_KEY (optional: narration from the API; without it the video-maker leaves the voice for you)
   - SCRAPECREATORS_API_KEY (optional: TikTok, Instagram, YouTube in Last 30 Days; Reddit, HN, GitHub work free)
3. **Pages**: Settings > Pages > Source: GitHub Actions. Run "Status page" once.
4. **YouTube upload**: reuse the Shorts repo's Google project and `publish.py` setup (dashboard/README.md there) for a second channel, or post by hand at first.
5. **Platform toggles**: YouTube "Includes paid promotion", TikTok "Branded content", Instagram "Paid partnership".
6. **Weekly**: export PartnerStack report and YouTube Studio CSV into data/imports/ (partnerstack-YYYY-MM-DD.csv, youtube-YYYY-MM-DD.csv).
