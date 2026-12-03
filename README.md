# away

A Claude Code skill for when you're leaving the PC for a while. Type `/away` plus any notes in a project. Claude then works unattended: it finishes the current milestone, proposes features, and audits when one is due. Questions it can't answer go into `DECISIONS_NEEDED.md`. It writes `AWAY_REPORT.md` and pushes an `away/<date>` branch. Then it shuts the PC down, unless your notes say not to.

```
/away
/away finish the export feature, no ideas
/away just fix the flaky tests, no shutdown
/away audit, dead-man 5h
```

## How it stays safe while you're gone
- **Keeps going:** a Stop hook in the skill's frontmatter blocks the session from ending while a run is active. It backs off after repeated stops with no progress (no new commit, log line or beat).
- **Dead-man shutdown:** at the start it schedules a shutdown N hours out (default 3). Every finished task pushes that back. If the run dies (usage limit, crash), the PC still turns off within N hours of the last progress.
- **Git:** works on its own `away/<date>` branch and pushes only that branch. It never touches main, never force-pushes, never deploys.
- **Needs** auto or bypass permission mode. Otherwise the first permission prompt stalls the run until you're back, so the launch check refuses to start.

## Back early?
`python ~/.claude/skills/away/scripts/away.py cancel` (or `shutdown /a` on Windows).

## Install
Junction or symlink this folder to `~/.claude/skills/away`. The Stop hook calls `$HOME/.claude/skills/away/scripts/away.py`, so that path has to exist. Needs Python 3.9+.

## Files
- `SKILL.md`: the workflow (notes → launch checks → preflight → phases → wrap-up)
- `references/phases.md`: phase details (milestone, ideas, audit)
- `templates/`: report and decisions formats
- `scripts/away.py`: run state, dead-man timer, audit timing, Stop hook
