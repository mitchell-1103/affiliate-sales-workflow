#!/usr/bin/env bash
# Restores the skills pinned in skills-lock.json. `skills install` may put them
# in .agents/skills (it did in GitHub Actions), so copy any of them into
# .claude/skills, where Claude Code looks.
set -euo pipefail
cd "$(dirname "$0")/.."
npx -y skills install
mkdir -p .claude/skills
if [ -d .agents/skills ]; then
  for d in .agents/skills/*/; do
    n=$(basename "$d")
    [ -f ".claude/skills/$n/SKILL.md" ] || { rm -rf ".claude/skills/$n"; cp -r "$d" ".claude/skills/$n"; }
  done
fi
python3 tools/check_yt_skills.py
for s in last30days hyperframes impeccable; do
  test -f ".claude/skills/$s/SKILL.md" && echo "ok  $s" || { echo "MISSING $s"; ls -la .claude/skills .agents/skills 2>&1 | head -40; exit 1; }
done
