# claude-away

Personal Claude Code skill (`/away`). Installed as a junction: `~/.claude/skills/away` → this folder.

- **Verify:** `python -m unittest discover -s tests` (tests use AWAY_DRY_RUN=1, never a real shutdown)
- Never run `away.py start`/`finish`/`beat` outside tests without AWAY_DRY_RUN=1: they really schedule a shutdown.
- Skill-frontmatter hooks don't expand `${CLAUDE_SKILL_DIR}` (checked on v2.1.335). Hooks run in Git Bash on Windows: use `${USERPROFILE:-$HOME}/...` so the path works even when MSYS path conversion is off.
- From Git Bash, run `claude -p "/away ..."` with `MSYS_NO_PATHCONV=1` or the slash command gets rewritten into a path.
