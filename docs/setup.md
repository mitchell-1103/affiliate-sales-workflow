# Setup (once)

1. **Join the program**: apply at https://elevenlabs.io/affiliate (PartnerStack). Payout: direct deposit to a Canadian bank or PayPal.
   Copy your referral link. Ask PartnerStack for the cookie length and put it in templates/program.json.
2. **Secrets** (repo Settings > Secrets and variables > Actions):
   - CLAUDE_CODE_OAUTH_TOKEN (same as the Shorts repo; `claude setup-token`)
   - AFFILIATE_LINK (your PartnerStack link)
   - AFFILIATE_LINK_DATACAMP (optional, later: DataCamp second offer)
   - ELEVENLABS_API_KEY (optional: narration from the API; without it the video-maker leaves the voice for you)
   - SCRAPECREATORS_API_KEY (optional: TikTok, Instagram, YouTube in Last 30 Days; Reddit, HN, GitHub work free)
3. **Pages**: Settings > Pages > Source: GitHub Actions. Run "Status page" once.
4. <a id="youtube"></a>**YouTube upload** (5 steps, once): in Google Cloud Console make a project, enable "YouTube Data API v3", set up the OAuth consent screen (External, add yourself as test user), create a Desktop OAuth client and save it as client_secret.json here, then run `pip install -r pipeline/requirements-publish.txt` and `python pipeline/publish.py --auth`. Save the contents of token-youtube.json as the secret YOUTUBE_TOKEN_JSON. (Same steps as the Shorts repo; you can reuse that Google project.)
5. **Platform toggles**: YouTube "Includes paid promotion", TikTok "Branded content", Instagram "Paid partnership".
6. **Weekly**: export PartnerStack report and YouTube Studio CSV into data/imports/ (partnerstack-YYYY-MM-DD.csv, youtube-YYYY-MM-DD.csv).
7. <a id="retention"></a>**Where viewers stop watching** (once, about 2 minutes): in the same Google Cloud project, enable "YouTube Analytics API". Then sign in again with `python pipeline/publish.py --auth` (it now also asks to *view* your YouTube Analytics; it can't change anything) and replace the YOUTUBE_TOKEN_JSON secret with the new token-youtube.json. Every Monday the "Retention notes" workflow then finds the second people stopped watching each posted video and writes the fix into data/retention/notes.md, which the script-writer reads before every script. Until you do this, uploads keep working and the workflow just says it needs the sign-in.
   No sign-in wanted? With Claude connected to your Chrome, ask Claude to run **/yt-retention** on a video, save the curve with `python pipeline/retention.py curve --job aff-NNNN --file curve.txt`, then `drops` and `note` (see pipeline/retention.py).
