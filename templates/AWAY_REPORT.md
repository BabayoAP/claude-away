# Away report: <project>, <YYYY-MM-DD>
_Branch `away/<date>` from `<base>` · <start time> → <end time> · Notes: "<launch notes>"_

## What got done
- <item>: <one plain sentence on what changed and how it was checked> (`<short sha>`)

## What didn't get done
- <item>: <why: blocked / ran out of time / failed twice>. See decision D<n>.

## Tests and checks
- Baseline at start: <pass / N failing (list)>
- At the end: <pass / N failing> · Not visually checked: <list, if any>

## PRD and backlog
- Added to PRD: <n> (<names>). Why this many: <one line>
- Added to backlog: <n> (<names>)

## Audit
<Ran / not due (reason)>. <Findings and fixes, or "n/a">

## Decisions waiting for you
<count>, see DECISIONS_NEEDED.md. Most important: <D1 title>

## How to review
`git log --oneline <base>..away/<date>` · merge when happy: `git checkout <base> && git merge away/<date>`

## TL;DR
<2–3 plain sentences: the most important outcome, the biggest open question, the state of the branch.>
