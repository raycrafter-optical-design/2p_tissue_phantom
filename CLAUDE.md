# 2p_tissue_phantom: instructions for coding agents (and humans)

This repository rebuilds the scattering tissue-phantom Monte Carlo of Zinter & Levene (2011,
Opt. Express 19(16):15348), validates it against the paper and against Zemax OpticStudio
(non-sequential mode), and holds the evidence for the scattering features added to RayCrafter.
The code is written mainly by coding agents, but it must be readable and maintainable by people
who use little or no AI. The generated HTML pages are served by GitHub Pages from `main`.

The plan is `../Claude_collection_path_challenge/scattering_plan.md` (outside this repo). The
GitHub issues and milestones are the working record; the plan is crossed off as issues close.


# Who owns what

- **RayCrafter owns the calculations.** The Monte Carlo (`raycrafter/core/tissue_scattering.py`),
  the scattered-collection analysis and the new tools live in RayCrafter, on its long-lived
  `tissue-phantom` branch (off `dev`). This repo calls `raycrafter`, pinned to a commit in
  `pyproject.toml`. Never reimplement a RayCrafter analysis here.
- **This repository owns the evidence:** the paper's digitised values, the Zemax NSC scripts and
  their reference output, the comparison scripts, tolerances, verdicts and pages.
- **Optiland and other outside projects: never post anything upstream.** No issues, PRs,
  comments or pushes to Optiland or its forks' upstream, ever. Rob files every upstream report.
  Drafts go in an `Upstream` issue in the `evaluation` repo.


# Failures must be prominent

As in `evaluation`: a failure is never hidden, worked round or left to the reader. Disagreements
with the paper or with Zemax are reported, not tuned away. A calibrated or adjusted model is
extra, never a substitute, and is labelled as such ("calibrated, not independent").
Values read off the paper's figures are labelled **digitised** wherever they are shown.


# Layout

Described once, in `README.md` ("Layout"). Keep it up to date in the same commit when you add,
move or remove a file or module.


# Rules

- **Zemax reference files are ground truth.** Never edit or regenerate them. Folders named
  `*_reference_output/` are append-only (the `reference-output-unchanged` pre-commit hook,
  `phantom_tools/reference_guard.py`, enforces it). Only when a person has deliberately re-run Zemax may an output be replaced,
  with the reason in the commit message.
- **Tables, charts and chips come from files** (analysis JSON or reference output), never typed in.
- **Statistical comparisons** state the replicate count, the standard error and the tolerance,
  and give each tolerance its reason in `log.md`.
- **Keep page text short:** at most 3–4 short sentences per note, box or caption (what is
  compared, key numbers, cause with an issue link). Detail goes in a collapsed "More detail".
- **Generated HTML is committed.** CI does not build anything.
- Files under about 1000 lines.


# Code style (from RayCrafter)

- Descriptive variable names; no abbreviations a newcomer would have to guess.
- White space between functions and logical blocks.
- Lines aim for 100 chars (`ruff format`); up to 120 allowed.
- NumPy-style docstrings on every public module, class and function; type hints on public ones.
- Comment the physics and any non-obvious intent. Units go in names or comments
  (`_mm`, `_um`, degrees).
- Remove dead code once a feature is complete.


# Tests

- `uv run pytest`. `tests/test_unit` uses small synthetic data and needs neither Zemax nor long
  Monte Carlo runs. A new analysis needs a check against a known value; a bug fix comes with a
  test that would have caught it.


# Workflow

- **Issues and milestones.** Each work package is a milestone; each piece of work is an issue in
  it. Open the issue before starting, reference it in commits and PRs, and close it with a
  hand-off comment: what was done, what was tried and rejected (and why), what is left, test
  results. Put plots and screenshots in issue comments where they help. Cross off the issue in the
  plan when it closes.
- **Branches.** Work happens on short-lived branches with a pull request into `main`. Trivial
  changes (typos, a log entry, a link) may go straight to `main`.
- **Review.** Each PR gets an independent adversarial review by a fresh agent session (Opus) that
  did not write it. Once tests pass and the review's findings are answered, the coordinating
  agent may merge into `main` (Rob, 2026-12-07). Push-notify Rob before merging anything that
  changes how a verdict is reached (tolerances, comparison or reader code).
- **RayCrafter changes** go on sub-branches off RayCrafter's `tissue-phantom` branch, follow
  RayCrafter's own `CLAUDE.md` and `agent_docs` rules, are reviewed, and are then merged into
  `tissue-phantom` by the coordinating agent. Rob merges `tissue-phantom` into `dev`. Never push to
  RayCrafter `dev` or `main`.
- **Before committing:** `uv run pre-commit run --all-files` and `uv run pytest`.
- Commit messages end with the attribution lines given in the session.
- Re-read a file before modifying it; other people and agents work here too.
- **Questions for Rob:** send a push notification, and keep working on whatever is not blocked.


# Running Zemax

Rob runs Zemax (OpticStudio 2024 R1.03, ZOSPy 2.2.0) on the Windows PC, which sees this repo
through Dropbox. Agents cannot run it.

- **Everything is scripted.** Scripts are uv single-file scripts using
  `zos.connect("standalone")`, modelled on evaluation's
  `evaluation_tools/from_zemax/make_zemax_reference.py`, with `--check` and `--list` modes and a
  `run.json`/`run.log` beside each output. Never ask Rob to read, set or save anything in
  OpticStudio by hand: if a step is missing, add it to the script.
- `RUN_ZEMAX_SCATTERING.md` gives the exact commands. Merge the scripts into `main` first.
- Label the issue `needs-zemax`, say which runs to do, the numbers expected and what counts as a
  pass, and batch several runs per Zemax session.
- Never say something works in Zemax unless a Zemax run has shown it.


# Environment

- Use `uv`. The venv lives **outside Dropbox**:
  `export UV_PROJECT_ENVIRONMENT=~/uv_venvs/2p_tissue_phantom_mac` then `uv sync --extra dev`.
  Agents in worktrees use `~/uv_venvs/2p_tissue_phantom_<slug>`.
- Agents work in their own worktree outside Dropbox (`~/worktrees/2p_tissue_phantom-<slug>`,
  `~/worktrees/raycrafter-<slug>`), never in the Dropbox checkout.
- `rm`, `mv` and `cp` are aliased to interactive versions: use `rm -f` / `mv -f` / `cp -f`.
- `gh` commands that post (issue create/comment/edit/close, pr comment) are run bare, with the
  body in a file (`--body-file`): no `cd &&`, pipes or `$(...)` in the same call.


# Decision log (`log.md`)

Append-only, short entries for decisions someone might later ask "why?" about:

```
## YYYY-MM-DD: Short title
**Decision:** what was decided.
**Why:** the reason, including alternatives rejected.
**Supersedes:** (optional) the earlier entry.
```
Search it before starting on a topic. Ask Rob before logging a decision he has not made or agreed.
