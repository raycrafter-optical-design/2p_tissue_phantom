# Decision log

Append-only. See `CLAUDE.md` ("Decision log") for the format.

## 2026-12-07: Repository set-up
**Decision:** Validation, Zemax NSC scripts and pages live in this repo, not in `evaluation`.
RayCrafter changes go on its long-lived `tissue-phantom` branch (off `dev`); Rob merges that into
`dev`. Agents may merge PRs into this repo's `main` after tests pass and an independent review
has been answered.
**Why:** Rob's decisions at the start of the project. The work goes beyond the `evaluation` repo's
remit (Zemax-vs-Optiland per design) and would crowd it.

## 2026-12-07: Z1 modes mirror RayCrafter's Fresnel modes; ZRD files are not kept
**Decision:** The two Zemax modes are `fresnel` (Split NSC Rays and Use Polarization on) and
`no_fresnel` (both off), matching RayCrafter `fresnel=True` and `fresnel=False` (analogue Fresnel
with reflected photons returning to the tissue; no partial reflection, total internal reflection
kept). Splitting off with polarisation on is not run. The Z1 script deletes each ZRD after writing
the escaping rays to `rays.csv.gz` unless `--zrd-dir` is given. Source depth is the top face of the
1 um slab, as RayCrafter's emitter `depth_um`.
**Why:** Splitting off with polarisation on keeps weight T on the transmitted ray and discards the
reflection, which matches neither RayCrafter mode (review of raycrafter PR #306). An unfiltered ZRD of
5 x 10^5 scattered rays is gigabytes per run, which Dropbox and git cannot hold.
