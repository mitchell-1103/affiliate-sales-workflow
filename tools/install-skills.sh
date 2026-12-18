#!/usr/bin/env bash
# Installs the third-party skills pinned in skills-lock.json into .claude/skills/ (project scope, Claude Code).
#   Last 30 Days (mvanhorn/last30days-skill, MIT) - research
#   HyperFrames  (heygen-com/hyperframes, Apache-2.0) - HTML to video
#   Impeccable   (pbakaus/impeccable, Apache-2.0) - design review for the dashboard and pages
# Claude's loop is deliberately not installed (Mitch, 2026-12-18).
set -euo pipefail
cd "$(dirname "$0")/.."
npx -y skills install
for s in last30days hyperframes impeccable; do
  test -f ".claude/skills/$s/SKILL.md" && echo "ok  $s" || { echo "MISSING $s"; exit 1; }
done
