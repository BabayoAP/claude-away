# /away phases: details

## Phase 1: Finish the current milestone

1. **Find the milestone.** Look for the PRD's milestone/roadmap section and the memory file's "next step". If they disagree, the newer one wins. Log the conflict in DECISIONS_NEEDED.md. No PRD and no next step → skip Phase 1 and log it.
2. **List what's left.** Compare each requirement and acceptance criterion with the code, tests, and git log. Mark each as done, partly done, or not started. Don't trust checkboxes alone.
3. **Order by dependency.** Data/model → logic → API → UI → docs. Do the work that unblocks others first, and the riskiest unknown early, so a dead end shows up while there's still time.
4. **Per task:**
   - Write or extend a test that encodes the acceptance criterion.
   - Make it pass, then run the targeted tests.
   - If it's a UI change and the project has a run skill or dev server, check it renders. Otherwise say "not visually checked" in the report.
   - Commit, then `away.py beat`.
5. **Done means:** every requirement of the milestone is verified, or explicitly blocked with a DECISIONS_NEEDED.md entry. Update the PRD's milestone status. Only start the next milestone if the notes say so, or the PRD marks it approved with no open questions. PRD-gated projects (e.g. SimView) need the user's approval to start a milestone. Draft the next milestone's plan instead.

## Phase 2: Ideas and PRD updates

1. **Ground it first.** Read the PRD's problem, users, and non-goals, BACKLOG.md, and earlier "proposed by /away" items, so you don't repeat ideas. Look at what comparable real products and tools do. A few web searches are fine. Note your sources in the backlog.
2. **Generate, then cut.** Brainstorm broadly. Keep only ideas that serve the PRD's stated users and problem, that the current stack can build, and that don't contradict a non-goal.
3. **Decide how many go into the PRD.** There's no fixed number. Read the situation:
   - Lots of unbuilt scope already, or a deadline coming (hackathon, client delivery) → add 0–1. Put the rest in the backlog. More scope hurts here.
   - Current milestone finished and the roadmap nearly empty → add enough to form the next milestone, usually 3–6 related items.
   - Early-stage project with a thin PRD → favor a few foundational gaps over many features.
   - Client or boss projects (anything a third party tests or pays for) → never add to the PRD directly. Everything goes to the backlog plus a decision entry.

   Write the reasoning for the number into the report: "added 2 because …".
4. **PRD additions:** add under the right section, each with a problem statement, user/value, and acceptance criteria (Given/When/Then). Tag each `_Proposed by /away YYYY-MM-DD, needs review_`. Never edit or delete existing approved requirements. Propose those changes in DECISIONS_NEEDED.md.
5. **BACKLOG.md:** use the PRD's parking-lot section if it has one, otherwise create `BACKLOG.md` at the root. Each idea gets one line of pitch, why it's uncertain, and what would make it confident.
6. **Decisions:** product questions the ideas raise go to DECISIONS_NEEDED.md.

## Phase 3: Audit, testing, security (only when due)

Due = `away.py audit-due` says DUE, or the notes say "audit". Otherwise log "audit not due: <reason>" and skip.

1. **Tests:** run the full suite. Find untested critical paths: the current/latest milestone, anything touching user data, auth, payments, and file or network input. Write unit/integration tests for them.
2. **Code health:**
   - Run the project's linter and type checker if configured. Don't introduce a new tool or config.
   - Look for bugs and unhandled edge cases (empty/null input, error paths, timezones, large inputs).
   - Find dead code. Remove only what you've proven is unused. Report the rest.
3. **Security:**
   - **Secrets:** `git grep` for keys/tokens/passwords and check `.env*` is gitignored. If a secret is committed, **don't rewrite history**. Add a top-priority entry in DECISIONS_NEEDED.md saying to rotate it.
   - **Input validation** at trust boundaries: forms, API routes, file parsing, URL params.
   - **Auth/permissions,** if any: server-side checks and IDOR.
   - **Dependencies:** run `npm audit` / `pip-audit` / `cargo audit` if available. Apply patch/minor fixes. Major bumps go to DECISIONS_NEEDED.md.
4. **Fix** what's safe and verifiable. Commit fixes separately from tests (`test: …`, `fix: …`, `security: …`).
5. Make sure the build passes cleanly, then run `away.py audit-done --project .`.
