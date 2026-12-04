---
name: away
description: Unattended work session for when the user is leaving the PC for a long time. Works on the current project with no one at the keyboard (finishes the milestone, adds ideas to the PRD, audits when due), parks questions in DECISIONS_NEEDED.md, writes AWAY_REPORT.md, pushes an away/<date> branch, then shuts the PC down unless told not to. Only the user starts it, with /away <notes>.
argument-hint: "[what to focus on] [no shutdown] [no ideas] [audit | no audit] [dead-man Nh]"
disable-model-invocation: true
hooks:
  Stop:
    - hooks:
        - type: command
          command: python "${USERPROFILE:-$HOME}/.claude/skills/away/scripts/away.py" stop-hook
          timeout: 30
---

# /away: work while the user is gone

The user typed `/away` and is about to leave. **From the launch card on, nobody is at the keyboard.** Nobody will answer a question and nobody will approve a prompt. Anything you wait for, you wait for until they're back.

Launch notes: `$ARGUMENTS`

Helper: `python "${USERPROFILE:-$HOME}/.claude/skills/away/scripts/away.py" <cmd>` (called `away.py` below). Run it with the Bash tool exactly in that form, which works on Windows Git Bash and macOS/Linux.

## 1. Read the notes (they outrank everything below)

The notes decide the work. The phases in section 4 are only the default for whatever the notes don't cover.
- **Tasks named** ("fix the login bug", "do M4") → do those first. Run the default phases afterwards only if the notes don't say "only" or "just".
- **Shutdown:** on by default. "no shutdown", "leave it on", "don't turn off" → off. That also turns the dead-man timer off.
- **Phases:** "no ideas" skips Phase 2. "audit" forces Phase 3. "no audit" skips it.
- **Dead-man window:** default 3h. "dead-man 5h" changes it. Raise it when a single task can legitimately run longer than 3h without a commit, such as a long training run.
- **Anything else** (a priority, a constraint, "don't touch the UI") is a rule for the whole run.

## 2. Launch checks (the user may still be at the desk)

Stop before arming anything only if:
- **Permission mode is manual/default.** Every unapproved tool call would stall until they return. Say: "Restart with `claude --permission-mode auto` (or bypassPermissions) and run /away again." Auto or bypass mode → continue.
- **There's no project to work on.** The current folder isn't a project and the notes don't name one (look it up in MEMORY.md / the global CLAUDE.md projects folder). Say so and stop.

Otherwise, don't ask anything. Print this **launch card** and keep going:
```
/away · <project> · branch away/<date> from <base>
Plan: <3–6 bullets in order>
Ends with: report + push branch + <shutdown in 60s | PC stays on>
Dead-man: shuts down if no progress for <N>h
Back early? run: python ~/.claude/skills/away/scripts/away.py cancel   (or: shutdown /a)
Phone alerts: connect Remote Control (/remote-control) before leaving to get them
```

## 3. Preflight

1. **Context:** the project's memory file (from MEMORY.md), its CLAUDE.md, and the PRD (`PRD*.md`, `docs/`, `braindumps/*/02-prd.md`). Also BACKLOG.md and the last AWAY_REPORT.md. Note each project-specific rule: deploys on push, protected branches, collaborators, PRD-gated milestones.
2. **Answered decisions:** if DECISIONS_NEEDED.md has entries the user answered, apply those answers first and move the entries to its "Resolved" section.
3. **Git:** `git fetch`, then fast-forward the current branch if you can. Create `away/YYYY-MM-DD` from it, adding `-2`, `-3` if the name exists. If the tree was dirty, commit those changes first on the new branch as `wip: uncommitted changes found at /away start` and say so in the report. Never work on main/master/training directly.
4. **Baseline:** find the verify command (the project's CLAUDE.md, then package.json/pyproject/Makefile) and run it once. Record what already fails so you don't blame yourself for it later, and don't "fix" it by weakening tests.
5. **Arm:** `away.py start --project "<abs path>" [--hours N] [--no-shutdown]`. It writes `.away/run-log.md` and arms the dead-man timer.
6. **Plan:** append the ordered work list to `.away/run-log.md`. Order: answered decisions → notes' tasks → Phase 1 → Phase 2 → Phase 3 if due → wrap-up.

## 4. Default phases

Details for each phase are in `references/phases.md`. Read it at the start of a phase.
- **Phase 1, finish the current milestone:** only the milestone in progress. Don't start the next one unless the notes say to, or the PRD marks it approved and unblocked. Go in dependency order. Verify each requirement before moving on. Commit per task.
- **Phase 2, ideas and PRD:** research-backed ideas that fit the project. Confident ones go into the PRD, marked as proposed. Uncertain ones go into BACKLOG.md. Decisions go into DECISIONS_NEEDED.md. How many to add depends on the project (see the reference). There's no fixed cap and no quota.
- **Phase 3, audit (only when due):** run `away.py audit-due --project .`. It's due after 14 days or 30 commits since the last audit, or when the notes say "audit". Run the full suite, cover critical paths, lint/types/dead code and security, then fix what's safe. Finish with `away.py audit-done --project .`.

## 5. Unattended rules (every step)

- **Never ask, never wait.** Don't use AskUserQuestion, don't end a turn with a question, and don't stop to "check in". When something needs the user: write it to DECISIONS_NEEDED.md, take the safest reversible default, note the default there, and move to other work.
- **After each finished item:** verify it, commit with a clear message and no attribution lines, run `away.py beat --note "<what finished>"`, and update AWAY_REPORT.md. The report is written as you go, so a run that dies still leaves one.
- **Push the away branch at the end of each phase.** It's a backup. Pushing that branch is pre-approved. Never push main/master/training, and never force-push.
- **Debug limit:** before a second fix attempt, read the code/logs and write down the root cause. After two failed attempts, stop on that item, log what you learned in DECISIONS_NEEDED.md, and move on.
- **Never:** deploy, publish, merge, open PRs to main, delete user data or branches, rewrite history, change secrets or .env files, spend money (paid APIs, purchases), email or message anyone, or change things outside the project folder, except the project's memory file.
- **Scope:** only what the notes and the PRD ask for. No drive-by rewrites, renames, or restyling.
- **Collaborator work:** if a pull brought in someone else's changes, build on them. Don't revert them.
- **Stuck everywhere:** if every remaining item is blocked, go to the wrap-up early. An honest short report beats busywork.
- **Phone alerts (PushNotification, to the user only):** send one when a decision blocks a whole phase, and one at the end (step 6.5). One line, under 200 characters, lead with what they'd act on. No progress pings. It reaches the phone only if Remote Control is connected; a "not sent" result is fine, keep going. This is the one exception to "never message anyone".

The skill's Stop hook keeps the session going while the run is active. If it says "continue", re-read `.away/run-log.md` and pick up the next item. If it says "wrap-up now", do the wrap-up.

## 6. Wrap-up

1. Run the full verify command once. If it fails because of your changes, fix it or revert that change. Never leave the branch worse than the baseline.
2. Finish **AWAY_REPORT.md** (template: `templates/AWAY_REPORT.md`) and **DECISIONS_NEEDED.md** (template: `templates/DECISIONS_NEEDED.md`) at the project root. Plain words, headings, TL;DR at the end.
3. Update the project's **memory file**: branch, state, next step, new gotchas. Update its line in MEMORY.md.
4. Commit and push the away branch.
5. Final chat message: the TL;DR, the top decisions needed (one line each), the branch name, and whether the PC is shutting down. Then send it as a PushNotification in one line: `/away <project> done: <result>; <N> decisions; branch <name>; <shutting down | PC on>`.
6. Run `away.py finish`, adding `--no-shutdown` if the notes said so. This is the last action: it schedules shutdown in 60s.
