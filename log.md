# Decision log

Append-only. See `CLAUDE.md` ("Decision log") for the format.

## 2026-12-07: Repository set-up
**Decision:** Validation, Zemax NSC scripts and pages live in this repo, not in `evaluation`.
RayCrafter changes go on its long-lived `tissue-phantom` branch (off `dev`); Rob merges that into
`dev`. Agents may merge PRs into this repo's `main` after tests pass and an independent review
has been answered.
**Why:** Rob's decisions at the start of the project. The work goes beyond the `evaluation` repo's
remit (Zemax-vs-Optiland per design) and would crowd it.
