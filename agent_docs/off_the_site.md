# What is kept off the website, and where it is

Rob, 2026-12-24 (#112): the site shows the model against the paper, figures first. Material that is
for agents, or that was tried and is not the final answer, is not on the site. It is all still in
the repository.

## Reproduction runs that are not the final answer

Every table is in `reproduction/README.md` (written by `reproduce_zinter_levene.py`,
`sensitivity_fig6c.py` and `findings.py`); the numbers are in `reproduction/results/`.

| Tried | Where | Issue |
|---|---|---|
| Patent working distance behind the coverslip, instead of in focus at every depth | README "Full run: variant patent WD"; `results/zinter_levene_full_patent_wd.json`; plots `full_patent_wd_*` | #45, #29 |
| No refocusing with depth (quick run only) | README "Sensitivity: no refocusing"; `results/zinter_levene_quick_fixed_focus.json` | #45 |
| Ø5 disc photocathode against the primary 5 × 5 mm square (designs 13-16, 19, 29-34, #110) | README "Every check by cause"; `results/findings.json`; plot `sensitivity_fig6c_h1_cathode.png` | #98 |
| Lens 2 turned round, "f1" read as 80 mm, HC125 apertures, focus scans, footprints | `sensitivity_fig6c.py`, `results/sensitivity_fig6c*.json`, plots `sensitivity_fig6c_*` | #98 |
| Dichroic 2 at three assumed places | `results/findings.json`, plot `sensitivity_fig6c_h6_dichroic_2.png` | #98, #101 |
| No surface losses: the verdict run until #110 | README "Sensitivity: no surface losses"; `acceptance.no_loss_rows`; the dashed lines of the `*_fig_*` plots | #99, #110 |
| A bare fused-silica window on the detector (assumed, not stated by the paper) | `coating_effects.py`, README coatings tables | #99 |
| Objective coated on its outer faces only | `coatings_stated.json`, `coating_effects.py` | #99 |
| Objective transmission from Evident's published curve | `objective_transmission_independent.json`, `acceptance.independent_rows` | #73 |
| Every design against its Fig. 6c curve | `acceptance.sensitivity_rows`, plots `*_fig_6c_sensitivity.png` | #29 |
| Fig. 5b tail from clear lens rims (Zemax Z3 rays) | `zemax_runs/z3_end_to_end/comparison/fig5b/` | #100 |

The fuller figures (residual strips, tolerances, extra curves, the overview of every check) are
still drawn by `reproduction/plots.py` into `reproduction/plots/`; the site uses
`reproduction/site_figures.py`.

## Assumptions and the decision log

`log.md` is the decision log; pages name its entries and link to the file. The key assumptions that
were listed on the old "Assumptions and log" page:

- In focus on the emitter by default; the patent working distance is a variant (log: "WP5
  reproduction: focus on the emitter").
- WP5 tolerances: ±3 points (Figs 5a, 5b, 6b), ±6 (Fig. 6c), trends as logged; accepted by Rob.
- Z1 tolerances: max(4 × combined SE, 0.5 points); KS D ≤ max(D at 4σ, 0.02).
- The objective front aperture (OFA) is a Ø4.4 mm disc at the front vertex, a stand-in for the
  front surface's clear diameter.
- The H7422's 22° is a half-angle, modelled as the bore geometry (#30).
- The H7422's photocathode is the paper's 5 × 5 mm square (Rob); the datasheet's Ø5 mm disc is a
  sensitivity run (log: "The 5 x 5 mm square photocathode is the primary one").
- The paper's coatings are in the verdict, at normal incidence. That every air-glass face of the
  objective is coated is this reproduction's reading (log: "The stated coatings go into the
  primary model").
- The H7422 window is assumed 1 mm fused silica; the paper does not say.
- N-BK7 coverslip absorption (about 2e-4 per mm) is in Zemax, not in RayCrafter's Stage A.
- OpticStudio caps a ray at 4000 intersections; no ray reached it in Z0's deepest test.
- Tissue properties are the paper's 520 nm values (#37).

## User designs (WP7)

`user_designs/` scores Rob's own collection paths under scattering (#35, #36). Its "fails" only flag
a design that loses more than 10 % of its delivered light between the shallowest and deepest depth:
a trigger for follow-ups, not a validation. The page builder
(`phantom_tools/site/pages_user_designs.py`) is kept but no longer built into the site.

The landing page's card with the ratio between the best and worst user collection paths behind the
same objective and detector (2.4× at 1000 µm, Ø4 mm emitter, radius 2 mm) was removed on 2026-12-25
(#112). It was worked out from `user_designs/results.json`, whose tables are in `user_designs/report/`.

## The landing page's "Where we are, in plain terms"

Removed on 2026-12-25 (#112): it repeated "How far to trust it". What it said, and where that is now:

| It said | Where it is |
|---|---|
| What the model can be used for, and its limits | Landing page, "How far to trust it" and the Limits box |
| What matches the paper, what matches only with every glass surface coated, what does not | `reproduction.html`, "The findings in brief" (`reproduction_headlines.py`) |
| The objective, coated as read here, passes only about 79 % of the light | `reproduction.html`, same section |
| The ranking of the paper's layouts differs near the surface | Landing page again, "How far to trust it", fourth point (put back after the review of PR #122); `reproduction.html`, "Does not match" |
| The simple model's verdict in one sentence | `simple_model.html`; `simple_model/results/comparison.json` |

## The Zemax checks Z0 to Z3

Rob, 2026-12-24: of historical interest only, so their pages are off the site. The landing page
keeps one paragraph and the headline numbers, which link to the comparison folders. The square
photocathode in Zemax (#111) is in `comparison/square_on_disc_rays/` and `comparison/full_square/`.

| Check | Question | Comparison output | Page builder (kept, not built) |
|---|---|---|---|
| Z0 (#31) | Can Zemax model a scattering phantom at all? | `zemax_runs/z0_capability_check/` | `pages_sample.z0_page` |
| Z1 (#32) | Does the light leaving the tissue alone agree? | `zemax_runs/z1_sample_only/comparison/` | `pages_sample.z1_page` |
| Z2 (#33) | Do the same scattered rays end at the same aperture? | `zemax_runs/z2_sequential/comparison/` | `pages_paths.z2_page` |
| Z3 (#34) | Does the whole system, tissue to detector, agree? | `zemax_runs/z3_end_to_end/comparison/` | `pages_paths.z3_page` |

How to run them is in `RUN_ZEMAX_SCATTERING.md`. To see a page again, add its builder back to
`PAGE_BUILDERS` in `phantom_tools/site/build_site.py` and build into a scratch folder.
