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

## 2026-12-07: Z1 scene follows RayCrafter's sample (review of PR #43)
**Decision:** The tissue cube's sides and bottom are absorbing in Zemax (only the top face, to the
coverslip, is open), and so is the detector. Water is 1.33588 and N-BK7 1.52016 at 520 nm (RayCrafter's
values), read back and checked. `SimpleRaySplitting` is pinned off and recorded. Failed runs,
superseded output and session logs are kept in `failed_runs/`, `superseded/` and `sessions/` beside
`Zemax_reference_output/`, which holds only complete runs. A run whose counts show the numbers cannot
be trusted (energy budget not closed, ray errors, detector flux not matching the ZRD, light coming back
through the detector) is failed, not warned. Whether `no_fresnel` keeps the full weight or the weight T is
settled by the interface probe, not assumed (see `mapping_verdict`).
**Why:** The independent review found the cube would have reflected photons back from its sides (air),
the detector was transparent, and several warnings could let a wrong scene look like a result.
**Not done:** a numpy parser of the uncompressed ZRD (reading goes through the ZOS-API, which is slow
for a full grid; `--quick` prints the projected time).

## 2026-12-07: Z0 results: OpticStudio caps intersections per ray at 4000
**Decision:** Z1 asks for large limits but accepts what OpticStudio gives (Z0: 4000 intersections per
ray, 500 segments and 100 intersections by default, minimum relative ray intensity 1e-3 by default),
records the cap, and counts rays that reach it (`meta.json` `truncation`; a warning, not a failure).
`NCE.GetIndex` is called with the system's number of wavelengths (a new system has three) and a .NET
array; the system is reduced to one wavelength; if it still fails, indices come from Snell's law
(`snell_index.py`). The HG DLL has two parameters, `Transmission` and `g`, counted from 0; the mean free
path is the volume's `MeanPath`.
**Why:** A bulk scatter counts as an intersection (Zemax community, Jeff Wilde), so a photon that scatters
more than 4000 times is cut off. A random-walk estimate puts that at about 6 to 9 % of photons for the 1000 um
source at l_s 48.95 um (RayCrafter averages about 213 events per escaping photon at 1200 um, with a
long tail), 3 % at 400 um. Fallbacks if Z0's measured fraction matters: apply the same 4000-event cap in
RayCrafter's Monte Carlo (like for like), or relaunch the truncated rays from their last segment with a
Source File.
