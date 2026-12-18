#!/usr/bin/env bash
# Gets a GitHub Actions runner ready for the robot: checks the robot key, installs Claude Code and the skills,
# and (with "video") the HyperFrames browser. On a problem it writes the plain reason to /tmp/why and exits 1.
set -euo pipefail
cd "$(dirname "$0")/.."
key="$(printf %s "${CLAUDE_CODE_OAUTH_TOKEN:-}" | tr -d '[:space:]')"
case "$key" in
  sk-ant-oat01-*) echo "Robot key looks right (${#key} characters)" ;;
  "") echo "There is no robot key in GitHub. On your computer run: claude setup-token, then save the sk-ant-oat01-... line as the AFFILIATE_CLAUDE_CODE_OAUTH_TOKEN secret." > /tmp/why; cat /tmp/why; exit 1 ;;
  *) echo "The robot key saved in GitHub is not a Claude key. On your computer run: claude setup-token, then save the sk-ant-oat01-... line it prints as the AFFILIATE_CLAUDE_CODE_OAUTH_TOKEN secret (and delete CLAUDE_CODE_OAUTH_TOKEN if you have one)." > /tmp/why; cat /tmp/why; exit 1 ;;
esac
echo "::add-mask::$key"
[ -n "${GITHUB_ENV:-}" ] && echo "CLAUDE_CODE_OAUTH_TOKEN=$key" >> "$GITHUB_ENV"
npm i -g -q @anthropic-ai/claude-code >/dev/null || { echo "Installing Claude Code failed (npm). This is usually a short GitHub hiccup: try again." > /tmp/why; exit 1; }
tools/install-skills.sh || { echo "Installing the helper skills (last30days, hyperframes, impeccable) failed. This is usually a short hiccup: try again." > /tmp/why; exit 1; }
if [ "${1:-}" = "video" ]; then
  npx -y hyperframes@0.10.46 browser ensure >/dev/null || { echo "Getting the video renderer's browser failed. Try again." > /tmp/why; exit 1; }
fi
echo "robot ready"
