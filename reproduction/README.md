# reproduction/

Zinter & Levene (2011) Figs 5a, 5b, 6b, 6c and 7b (simulated) reproduced in RayCrafter
(issues #28, #29). Paper values are **digitised** by eye (±1-2 points). Disagreements are
reported, not tuned away. Every table below is written by the script from the results JSON.

```
uv run python -m reproduction.zinter_levene_design                  # rebuild the .raycrafter
uv run python -m reproduction.reproduce_zinter_levene --quick       # 100 µm steps, ~1 min
uv run python -m reproduction.reproduce_zinter_levene               # 25 µm steps, 5e5 photons, ~11 min
uv run python -m reproduction.reproduce_zinter_levene --focus patent_wd --no-build   # variant
uv run python -m reproduction.reproduce_zinter_levene --quick --focus fixed --no-build
uv run python -m reproduction.sensitivity_fig6c                     # Fig. 6c sensitivity runs (#98)
uv run python -m reproduction.sensitivity_fig6c --steps             # its tables only, no runs
uv run python -m reproduction.findings                              # every check by cause, no runs (#101)
uv run python -m reproduction.reproduce_zinter_levene --transmission-only reproduction/results/zinter_levene_full.json
```

**Set-up (assumptions in bold).** Source plane = tissue top (n 1.335 model glass); 0.1 mm N-BK7
coverslip 0.005 mm behind it; water to the Olympus part (`objectives/.../user_part`, from PR #44;
Ø17.1 back aperture = stop = OBA). Behind the OBA, from `paper/zinter_levene_2011_setup.json`:
Ø38 aperture at 58.45 mm (dichroic), Lens 1 (derived, plano first) at 79.96, LA1805 convex at
175.28, photocathode at 207.54. H7422 recess from #30: front face at 191.24 (7.32 mm behind Lens 2),
**1.0 mm fused-silica window** (glass not stated) Ø10.2 at 197.64, Ø7.2 bore stops at 198.64 and
206.04. The photocathode is the paper's 5 × 5 mm square (Rob, 2026-12-24, #110), centred; the
datasheet's is a Ø5 disc, now a sensitivity run. The coatings the paper states are in: each place's
share is multiplied by the transmission up to it, at normal incidence (#99, #110). **HC125: no recess geometry is known**, bare Ø21
cathode.

**Focus (assumed; Rob's decision, 2026-12-07).** **The objective is in focus on the
emitter at every depth.** At depth 0 the water gap (1.969 mm) is the one at which the direct light
from the tissue top leaves the OBA collimated (real rays, least-squares slope against height). At
depth z the objective moves z × n_water / n_tissue towards the sample. The paper does not say how
its model was focused. The variant **"patent WD behind coverslip"** keeps the patent's 2.05 mm of
water behind the coverslip, so the focus sits about 80 µm above the emitter. The paper's model may
have had this. Its tables come second. With no refocusing at all (sensitivity, last) everything
fails.

Fig. 5b uses RayCrafter's `scattered_rays_at` at the dichroic's plane. The detector angle test
(#27) is not in the pinned RayCrafter.

<details><summary>More detail</summary>

- Designs 5–7 repeat 1, 3 and 4 with a Ø23 aperture. 8–11 repeat 0, 1, 3 and 4 with a bare
  cathode (no recess). 12 is Lens 2 only, turned plano first (its rear principal plane at
  f = 30 mm before the cathode). The paper does not say which way round its Lens 2 only was.
- Designs 13–36 are the sensitivity runs of #98 (`sensitivity_fig6c.py`; results and plots
  `sensitivity_fig6c_*`): the datasheet's Ø5 disc cathode (13–16, 19), "f1" read as 80 mm (17, 18),
  more Ø23 apertures for HC125 (20–22), Dichroic 2 between the lenses (23–28; 29–34 with the disc),
  and HC125 and Lens 2 only moved close to the OBA (35, 36). None is primary, so
  the tables of the runs below leave them out. Their summary (`sensitivity_fig6c_summary.json`,
  `with_losses`) also has every replacement with the stated coatings, and with the assumed window
  (#99), worked out from the committed runs. Every design has a quick and a full run at RayCrafter
  85336285 (#110).
- **The design numbers kept their places, but the cathodes were exchanged on 2026-12-24 (#110).**
  Before that, designs 0–12, 17, 18, 23–28 and 36 had the Ø5 disc, and 13–16, 19 and 29–34 the
  square. So 0 and 13, 1 and 14, 3 and 15, 4 and 16, 12 and 19, and 23–28 and 29–34 have changed
  places in anything older: issues, `log.md`, and the inputs and output of the Zemax comparisons
  Z2 and Z3, whose "0 Optimised (paper)" is now design 13. 5–11, 17, 18 and 36 are newly square.
- **The coatings in the primary model (#99, #110):** each place times the transmission up to it, with
  the coatings the paper states and nothing else: MgF₂ on the objective, the vendors' limits for
  Lens 1 (OptoSigma A55, 0.6 % a face) and Lens 2 (Thorlabs -A, 0.5 %). `coatings_stated.json` holds
  each source. That every air–glass face of the objective is coated is this reproduction's reading of
  "all lenses". Fig. 6c, a share of the OBA's light, takes only the losses behind the OBA. The results
  files hold the traced (geometric) shares and the transmissions; `acceptance.primary_results`
  multiplies them.
- **Sensitivities** (`coating_effects.py`): no surface losses (rows "(no surface losses)"), a bare
  window at every PMT (**assumed here**; the paper does not mention one), Lens 1 at its vendor's
  curve, MgF₂ at 550 nm, and MgF₂ on the objective's outer faces only. Each run's section lists every
  check that changes.
- RayCrafter works the transmission out (`objective_transmission.py`), for the central ray at normal
  incidence. Loss per ray at its real angle is raycrafter#540 (open); `coating_angle_error.py` says
  how much it matters (1–3 % of the light collected).
- `acceptance.COATED_IS_PRIMARY` (on since 2026-12-24, #110) puts the stated coatings in the verdict.
  Off, the verdict is the geometric shares, as it was before; the labels would then be wrong.
- `--transmission-only <results JSON>` works the transmission out again without a new run.
- "× T (Evident)" (#73) multiplies the same places by Evident's published transmission of the
  XLUMPLFLN20XW at 520 nm (78.9 ± 1.0 %, digitised from their graph;
  `objective_transmission_independent.json` holds the source and how it was read).
  `acceptance.independent_rows` re-runs the eight OBA-offset checks at T and at its ends; a row
  passes only if it passes at all three. Extra rows with their own PASS/FAIL, not the verdict.
- Tolerances are the plan's §WP5; the trend tolerances are in `acceptance.py` and `log.md`
  (the agents' choice). Fig. 6c ordering ignores pairs the paper puts within 4 points of each
  other. The Optimised fall over 0–1000 µm must be within 5 points of the digitised fall (13.4 %),
  not "< 10 %" as the plan says: the paper's own curve fails that (Rob, 2026-12-07). A digitised
  range is met if every model value over it is within tolerance of the y range.
- Plots (#70): `plots/<mode>_overview.png` (every check as worst Δ / tolerance) and
  `plots/<mode>_fig_*.png`, one panel per curve with its tolerance, residuals and verdict.
  Results: `results/zinter_levene_<mode>.json`.

</details>

## Findings

Failures grouped by cause (full run, in focus; all are kept as fails). The numbers are read from
the tables below.

- **The light leaving the objective passes, on one reading of the paper (#45, #99).** With no surface
  losses the Figs 5a and 6b OBA, Dichroic, Lens 1, Lens 2 and Detector (8 checks) are 5–7 points high.
  With the paper's coatings in they all pass, if every air–glass face of the objective is coated,
  which is how the paper is read here; with only its outer faces coated they all fail. The losses are
  at normal incidence (78.8 % for the objective; 76.6–77.8 % at the real angles, raycrafter#540).
  Times Evident's transmission instead they also pass. The coatings fix no Fig. 6c check: Optimised
  goes from +10.1 to +8.4 and Lens 1 only from +6.9 to +6.5.
- **A window at the PMTs would matter more, but it is an assumption**, so it is not in the primary
  model. Bare, it takes 7 % from every detector: Optimised (+3.8) and Lens 1 only (+4.5) then pass,
  and Lens 2 only improves (to +14.7) but still fails.
- **Fig. 5b shape: 3 fails** (Ø38 at 1000 µm is 99 % against 87–92 %). The model is *wider* over 0–3°
  (θ_f = 0 is about 10 points lower), agrees at 2.9°, and has no tail: about 100 % is inside 10°,
  where the paper still has 7–11 % beyond 18°. Clear lens-rim annuli
  and edges inside the objective can make such a tail: with them clear, a Zemax model puts 92 %
  inside Ø38, as the paper does, and with them black 99 % (Z3's saved rays at l_s 100; #100).
  But clear rims then miss at Ø23: 72.5 %, where the paper has 82 % and black rims give 81.1 %. The
  other two scattering lengths and the surface were traced on 2026-12-24 (#111) and show the same: no
  treatment of the rims matches the paper at every circle, depth and scattering length
  (`zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md`). So the rims do not count as a cause, and all three
  checks are **unexplained** (Rob, 2026-12-25). The paper does not say how its rims were treated.
- **Paths behind the dichroic: Lens 2 only +20.4, HC125 +27.5, Optimised +8.4 and Lens 1 only
  +6.5, plus the ordering.** All are too high.
  The model's direct light reaches the Lens 2 only and HC125 detectors completely; the paper's does not. It
  is not the tracing: Z3 (this geometry in Zemax, with the Ø5 disc) passed. #98 ruled out more Ø23 stops for HC125,
  "f1" as 80 mm, a 22° angle cut at the photocathode and a defocus (the model's light matches Fig. 5b at the
  dichroic's plane at 0 µm). So the loss arises behind that plane or in the normalisation.
  Lens 2 only turned plano first (design 12) is −6.4 in focus, and −6.02 ± 0.19 with no surface
  losses, 0.02 outside; its orientation is not stated.
- **The square cathode against the disc.** With the disc Optimised is −9.9 instead of +8.4 and Lens 1
  only −8.3 instead of +6.5. Failing of 30 (full), disc / square:
  no losses 17 / 17 in focus and 15 / 16 with the patent WD; stated coatings 9 / 9 and 7 / 8;
  coatings and the assumed window 10 / 7 and 8 / 7. **The square beats the disc only with
  something that is assumed here:** the window, or Dichroic 2 at 99.8 mm (6 fail in focus with the
  stated coatings and no window). It is primary because the paper states it, not because it fits
  better. At the other two places tried for Dichroic 2, 9 still fail. Its place is assumed, and its
  Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm).
- **The focus.** In focus on the emitter, Optimised falls by 6.7 % (71.2 → 66.4 %) where the paper
  falls 13.4 % (67 → 58). With the variant "patent WD behind coverslip" (focus about 80 µm above the
  emitter) it falls 13.5 % and passes, and Lens 1 only passes (+5.1); but Optimised itself gets worse
  (+10.8) and No lenses fails (+6.6): 8 of 30 fail, against 9 in focus. The paper's model may have
  had this offset. With no refocusing at all, 17 of 30 fail (quick).

What passes: all of Figs 5a and 6b (the OBA and behind it on the reading above), No lenses, the detector running parallel to the OBA
(Fig. 6b), and the plan's trends (OFA rise and plateau, OBA peak at about 2 l_s, Lens 2 only halving:
0.50 against 0.42).

## Every check by cause

The rule is the agents' (Rob had no opinion on it, 2026-12-24), but that the three Fig. 5b checks are
unexplained is Rob's decision (2026-12-25). A failing check counts as explained
only if it passes with Dichroic 2 in, wherever that is put: the paper states Dichroic 2, but not its
place, so the verdict run leaves it out.

<!-- findings:start -->
Generated by `findings.py` from the committed full runs (524288 photons a depth, 4 replicates; RayCrafter 85336285). Verdict run: 5 x 5 mm square photocathode, the paper's stated coatings, in focus on the emitter, full run. Paper values are **digitised**.

| Category | Checks |
|---|---|
| Passes | 21 |
| Fails; explained by what the paper states | 0 |
| Fails; a possible cause was tested, but it is not demonstrated | 3 |
| Fails; unexplained | 6 |

8 of the 21 passing checks rest on this reproduction's reading of the paper, that every air–glass face of the objective is coated. With only its outer faces coated they fail, and 17 of 30 fail (17 with the disc).

| Check | Worst difference | Category | Evidence | Issues |
|---|---|---|---|---|
| Fig. 6c Optimised | +8.4 | fails: a cause tested, not demonstrated | The paper has Dichroic 2 too, but does not state its place, so the verdict run leaves it out. With it in, at 99.8 mm from the OBA it passes (+4.9 points); at 131.2 mm from the OBA it fails (+8.0 points); at 162.6 mm from the OBA it fails (+8.4 points). The places are assumed here, and Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). | #98 |
| Fig. 6c Lens 1 only | +6.5 | fails: a cause tested, not demonstrated | The paper has Dichroic 2 too, but does not state its place, so the verdict run leaves it out. With it in, at 99.8 mm from the OBA it passes (-2.8 points); at 131.2 mm from the OBA it fails (+6.1 points); at 162.6 mm from the OBA it fails (+6.5 points). The places are assumed here, and Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). | #98 |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -6.7 | fails: a cause tested, not demonstrated | The paper has Dichroic 2 too, but does not state its place, so the verdict run leaves it out. With it in, at 99.8 mm from the OBA it passes (-2.4 points); at 131.2 mm from the OBA it fails (-6.4 points); at 162.6 mm from the OBA it fails (-6.7 points). The places are assumed here, and Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). | #98 |
| Fig. 5b Ø38 at 1000 µm, l_s 50 µm | +12.2 | fails: unexplained | Ø38 holds 99.2 % in the model and 87 % in the paper. In Zemax, clear rims on the objective's lenses match that circle (88.9 %) but not the narrower ones: Ø23 holds 62.9 % (paper 73 %) and Ø17.1 40.0 % (56 %). So the rims do not count as a cause: tested at all three scattering lengths, no treatment of them matches the paper at every circle and depth (zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md). Not stated in the paper: whether the rims and edges of the objective's lenses are clear or black. | #100, #111 |
| Fig. 5b Ø38 at 1000 µm, l_s 75 µm | +9.3 | fails: unexplained | Ø38 holds 99.3 % in the model and 90 % in the paper. In Zemax, clear rims on the objective's lenses match that circle (90.4 %) but not the narrower ones: Ø23 holds 67.5 % (paper 78 %) and Ø17.1 45.6 % (62 %). So the rims do not count as a cause: tested at all three scattering lengths, no treatment of them matches the paper at every circle and depth (zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md). Not stated in the paper: whether the rims and edges of the objective's lenses are clear or black. | #100, #111 |
| Fig. 5b Ø38 at 1000 µm, l_s 100 µm | +7.4 | fails: unexplained | Ø38 holds 99.4 % in the model and 92 % in the paper. In Zemax, clear rims on the objective's lenses match that circle (91.9 %) but not the narrower ones: Ø23 holds 72.5 % (paper 82 %) and Ø17.1 51.3 % (68 %). So the rims do not count as a cause: tested at all three scattering lengths, no treatment of them matches the paper at every circle and depth (zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md). Not stated in the paper: whether the rims and edges of the objective's lenses are clear or black. | #100, #111 |
| Fig. 6c Lens 2 only | +20.4 | fails: unexplained | No committed full run passes it. The closest is -6.02 ± 0.19 points (limit ±6 points, so it misses by 0.02): 12 Lens 2 only, plano first (sensitivity), no surface losses, in focus on the emitter. The same run at quick settings passes (-5.2 points), so this fail is a close call. Not stated in the paper: which way round Lens 2 is in Lens 2 only. | #98 |
| Fig. 6c HC125 | +27.5 | fails: unexplained | No committed full run passes it. The closest is +21.62 ± 0.04 points (limit ±6 points, so it misses by 15.62): Square, stated coatings + window (assumed here), in focus on the emitter. Not stated in the paper: the HC125's window or housing. | #98 |
| Fig. 6c ordering of the five configurations |  | fails: unexplained | In the wrong order: 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only. No committed full run passes it. Not stated in the paper: which way round Lens 2 is in Lens 2 only; the HC125's window or housing. | #98 |

**Failing checks in the verdict run and beside it.** The table lists 9 variants, not every committed run. These, left out, do worse than the verdict run (in focus, stated coatings): design 17 Lens 2 only, 80 mm before the cathode (10 fail); design 18 Lens 2 only, 80 mm, plano first (10 fail); design 36 Lens 2 only, as close to the OBA as fits (10 fail); design 35 HC125, as close to the OBA as fits with design 36 Lens 2 only, as close to the OBA as fits (10 fail). Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm), and its place is assumed here.

| Failing of 30, full runs | In focus on the emitter | Patent working distance |
|---|---|---|
| Square, stated coatings | 9 (the verdict) | 8 |
| Square, no surface losses | 17 | 16 |
| Disc, stated coatings | 9 | 7 |
| Disc, no surface losses | 17 | 15 |
| Square, stated coatings + window (assumed here) | 7 | 7 |
| Disc, stated coatings + window (assumed here) | 10 | 8 |
| Square, stated coatings, Dichroic 2 at 99.8 mm (place assumed) | 6 | 8 |
| Square, stated coatings, Dichroic 2 at 131.2 mm (place assumed) | 9 | 8 |
| Square, stated coatings, Dichroic 2 at 162.6 mm (place assumed) | 9 | 8 |

**The photocathode's shape and the surface losses.** Worst difference in points and verdict, for the checks on the photocathode's light. Only the first column in focus is the verdict. The window is **assumed here**: the paper mentions none.

In focus on the emitter:

| Check | Square, stated coatings (the verdict) | Square, no surface losses | Disc, stated coatings | Disc, no surface losses | Square, stated coatings + window (assumed here) | Disc, stated coatings + window (assumed here) |
|---|---|---|---|---|---|---|
| Fig. 6b Detector | +1.3 PASS | +4.8 FAIL | -1.0 PASS | +2.1 PASS | +0.4 PASS | -1.6 PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | FAIL | PASS | FAIL |
| Fig. 6c HC125 | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +21.6 FAIL | +21.6 FAIL |
| Fig. 6c Lens 1 only | +6.5 FAIL | +6.9 FAIL | -8.3 FAIL | -7.9 FAIL | +4.5 PASS | -9.9 FAIL |
| Fig. 6c Lens 2 only | +20.4 FAIL | +21.3 FAIL | +20.1 FAIL | +21.0 FAIL | +14.7 FAIL | +14.4 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | +3.4 PASS | +3.4 PASS | -5.2 PASS | -5.2 PASS | -3.9 PASS | -5.6 PASS |
| Fig. 6c Optimised | +8.4 FAIL | +10.1 FAIL | -9.9 FAIL | -8.4 FAIL | +3.8 PASS | -13.8 FAIL |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -6.7 FAIL | -6.7 FAIL | -12.4 FAIL | -12.4 FAIL | -6.7 FAIL | -12.4 FAIL |
| Failing of all 30 | 9 | 17 | 9 | 17 | 7 | 10 |

Patent working distance:

| Check | Square, stated coatings | Square, no surface losses | Disc, stated coatings | Disc, no surface losses | Square, stated coatings + window (assumed here) | Disc, stated coatings + window (assumed here) |
|---|---|---|---|---|---|---|
| Fig. 6b Detector | +2.1 PASS | +5.9 FAIL | -0.5 PASS | +3.3 FAIL | +1.2 PASS | -1.0 PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c HC125 | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +21.7 FAIL | +21.7 FAIL |
| Fig. 6c Lens 1 only | +5.1 PASS | +5.5 PASS | -10.6 FAIL | -10.3 FAIL | -6.9 FAIL | -12.1 FAIL |
| Fig. 6c Lens 2 only | +20.6 FAIL | +21.6 FAIL | +20.4 FAIL | +21.3 FAIL | +15.4 FAIL | +14.8 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | +6.6 FAIL | +6.6 FAIL | +4.2 PASS | +4.2 PASS | +5.8 PASS | +3.6 PASS |
| Fig. 6c Optimised | +10.8 FAIL | +12.8 FAIL | -3.1 PASS | -1.5 PASS | +5.5 PASS | -7.5 FAIL |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | +0.1 PASS | +0.1 PASS | -3.6 PASS | -3.6 PASS | +0.1 PASS | -3.6 PASS |
| Failing of all 30 | 8 | 16 | 7 | 15 | 7 | 8 |

**Dichroic 2.** The paper states that it is in the model, not where. Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm), and the three places are **assumed here**.

In focus on the emitter:

| Check | Square, stated coatings (the verdict) | Square, stated coatings, Dichroic 2 at 99.8 mm (place assumed) | Square, stated coatings, Dichroic 2 at 131.2 mm (place assumed) | Square, stated coatings, Dichroic 2 at 162.6 mm (place assumed) |
|---|---|---|---|---|
| Fig. 6b Detector | +1.3 PASS | +1.0 PASS | +1.2 PASS | +1.3 PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | PASS |
| Fig. 6c HC125 | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL |
| Fig. 6c Lens 1 only | +6.5 FAIL | -2.8 PASS | +6.1 FAIL | +6.5 FAIL |
| Fig. 6c Lens 2 only | +20.4 FAIL | +20.4 FAIL | +20.4 FAIL | +20.4 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | +3.4 PASS | +3.4 PASS | +3.4 PASS | +3.4 PASS |
| Fig. 6c Optimised | +8.4 FAIL | +4.9 PASS | +8.0 FAIL | +8.4 FAIL |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -6.7 FAIL | -2.4 PASS | -6.4 FAIL | -6.7 FAIL |
| Failing of all 30 | 9 | 6 | 9 | 9 |

Patent working distance:

| Check | Square, stated coatings | Square, stated coatings, Dichroic 2 at 99.8 mm (place assumed) | Square, stated coatings, Dichroic 2 at 131.2 mm (place assumed) | Square, stated coatings, Dichroic 2 at 162.6 mm (place assumed) |
|---|---|---|---|---|
| Fig. 6b Detector | +2.1 PASS | +1.8 PASS | +2.1 PASS | +2.1 PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | PASS |
| Fig. 6c HC125 | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL |
| Fig. 6c Lens 1 only | +5.1 PASS | -5.7 PASS | -5.1 PASS | +5.1 PASS |
| Fig. 6c Lens 2 only | +20.6 FAIL | +20.6 FAIL | +20.6 FAIL | +20.6 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | +6.6 FAIL | +6.6 FAIL | +6.6 FAIL | +6.6 FAIL |
| Fig. 6c Optimised | +10.8 FAIL | +9.6 FAIL | +10.7 FAIL | +10.8 FAIL |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | +0.1 PASS | +4.3 PASS | +0.4 PASS | +0.1 PASS |
| Failing of all 30 | 8 | 8 | 8 | 8 |
<!-- findings:end -->

## Full run (in focus on the emitter)

<!-- acceptance-full:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_full.json` (full run: 524288 photons a depth in 4 replicates, depths every 25 µm; RayCrafter 8533628). Paper values are **digitised** (±1-2 points). In focus on the emitter at every depth: in focus on the tissue top (the direct light leaves the OBA collimated), then moved towards the sample by depth x n_water / n_tissue (assumed: the paper does not say; a microscope images the plane it excites). In focus on the tissue top, the water gap is 1.969 mm. **9 of 30 checks fail (coated as the paper states).**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.2 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.4 | 1000 | 0.03 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +8.4 | 1000 | 0.29 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +20.4 | 200 | 0.20 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.5 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | +6.5 | 1000 | 0.25 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -6.7 | 0-1000 | 0.41 | model 71.2 -> 66.4 %, fall 6.7 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +2.3 | 0 | 0.13 |  |
| PASS | Fig. 5a OBA, l_s 50 µm | ±3 points | +1.5 | 97.9-146.85 | 0.07 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +2.0 | 293.72-734.3 | 0.08 |  |
| PASS | Fig. 5a OBA, l_s 75 µm | ±3 points | +1.3 | 146.86-220.29 | 0.07 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +2.5 | 195.8 | 0.09 |  |
| PASS | Fig. 5a OBA, l_s 100 µm | ±3 points | +1.1 | 195.8-293.7 | 0.05 |  |
| PASS | Fig. 6b OFA | ±3 points | +1.5 | 200 | 0.08 |  |
| PASS | Fig. 6b OBA | ±3 points | +1.1 | 200 | 0.06 |  |
| PASS | Fig. 6b Dichroic | ±3 points | +1.1 | 0 | 0.02 |  |
| PASS | Fig. 6b Lens 1 | ±3 points | +1.0 | 0 | 0.02 |  |
| PASS | Fig. 6b Lens 2 | ±3 points | +1.8 | 0 | 0.02 |  |
| PASS | Fig. 6b Detector | ±3 points | +1.3 | 200 | 0.05 |  |
| PASS | Fig. 6c No lenses | ±6 points | +3.4 | 400 | 0.08 | 4 No lenses |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.7, range 2.6; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 5.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.6, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.6; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.0, range 1.7; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 7.5; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.9 to 4.4; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**The coatings, part of the primary model (#99, #110).** Each place's share is multiplied by the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.6–77.1 % at 0 µm, 77.2–77.5 % at 400 µm, 77.6–77.8 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is this reproduction's reading of the paper.

**Sensitivity: the surface losses.** Every check that changes against no surface losses, with the stated coatings and with one thing changed at a time. The window is **assumed here**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS, against none | PASS → FAIL, against none |
|---|---|---|---|
| No surface losses | 17 |  |  |
| Stated coatings only (the verdict's) | 9 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.3); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+1.3) | none |
| + a bare window at every PMT (assumed here, not stated) | 7 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.3); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+0.4); Fig. 6c Optimised (+3.8); Fig. 6c Lens 1 only (+4.5) | none |
| Lens 1 at its vendor's theoretical curve, not the limit | 9 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.3); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.2); Fig. 6b Lens 2 (+2.0); Fig. 6b Detector (+1.4) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 9 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+1.2) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 17 | none | none |

| Fig. 6c, worst difference (points, ±6) | No surface losses | Stated coatings only (primary) | + bare window (assumed here) |
|---|---|---|---|
| Optimised | +10.1 FAIL | +8.4 FAIL | +3.8 PASS |
| Lens 2 only | +21.3 FAIL | +20.4 FAIL | +14.7 FAIL |
| HC125 | +27.5 FAIL | +27.5 FAIL | +21.6 FAIL |
| Lens 1 only | +6.9 FAIL | +6.5 FAIL | +4.5 PASS |
| No lenses | +3.4 PASS | +3.4 PASS | -3.9 PASS |

Pairs in the wrong order only with the losses in. Stated coatings only: Optimised / Lens 2 only at 400 µm. + a bare window at every PMT (assumed here, not stated): Optimised / Lens 2 only at 400 µm.

**Sensitivity: no surface losses.** The checks on the geometric shares (those the losses do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm (no surface losses) | ±3 points | +7.1 | 97.9-146.85 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm (no surface losses) | ±3 points | +6.0 | 146.86-220.29 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm (no surface losses) | ±3 points | +5.5 | 195.8-293.7 | 0.06 |  |
| **FAIL** | Fig. 6b OBA (no surface losses) | ±3 points | +5.5 | 200 | 0.07 |  |
| **FAIL** | Fig. 6b Dichroic (no surface losses) | ±3 points | +5.1 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 1 (no surface losses) | ±3 points | +5.2 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 2 (no surface losses) | ±3 points | +6.2 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Detector (no surface losses) | ±3 points | +4.8 | 200 | 0.07 |  |
| **FAIL** | Fig. 6c Optimised (no surface losses) | ±6 points | +10.1 | 1000 | 0.30 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (no surface losses) | ±6 points | +21.3 | 200 | 0.20 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (no surface losses) | ±6 points | +27.5 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (no surface losses) | ±6 points | +6.9 | 1000 | 0.25 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations (no surface losses) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125 |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall (no surface losses) | ±5 points of the digitised fall | -6.7 | 0-1000 | 0.41 | model 73.0 -> 68.1 %, fall 6.7 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 6c No lenses (no surface losses) | ±6 points | +3.4 | 400 | 0.08 | 4 No lenses |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 6.9; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 8.4; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 9.6; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (no surface losses) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.5 to 5.2; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (no surface losses) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -4.0 | 0 | 0.08 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | -2.3 | 0 | 0.10 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.03 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.1 | 10 | 0.19 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -10.2 | 0 | 0.31 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -10.4 | 0 | 0.22 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA), with the primary model's losses in.

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +8.4 | 6.6 | **no** |
| 1 Lens 2 only | Lens 2 only | +20.4 | 18.3 | **no** |
| 2 HC125 | HC125 | +27.5 | 17.9 | **no** |
| 3 Lens 1 only | Lens 1 only | +6.5 | 3.5 | **no** |
| 4 No lenses | No lenses | +3.4 | 2.6 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +20.4 | 18.3 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -2.7 | 1.9 | yes |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +3.4 | 2.6 | yes |
| 8 Optimised, bare cathode (sensitivity) | Optimised | +6.7 | 5.3 | **no** |
| 9 Lens 2 only, bare cathode (sensitivity) | Lens 2 only | +20.2 | 17.9 | **no** |
| 10 Lens 1 only, bare cathode (sensitivity) | Lens 1 only | +6.6 | 3.6 | **no** |
| 11 No lenses, bare cathode (sensitivity) | No lenses | +3.4 | 2.6 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | -6.4 | 4.9 | **no** |
<!-- acceptance-full:end -->

## Full run: variant "patent WD behind coverslip"

<!-- acceptance-full_patent_wd:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_full_patent_wd.json` (full_patent_wd run: 524288 photons a depth in 4 replicates, depths every 25 µm; RayCrafter 8533628). Paper values are **digitised** (±1-2 points). Variant 'patent WD behind coverslip': the patent's 2.05 mm of water behind the coverslip at depth 0 (focus about 80 µm above the tissue top, which the paper's model may have had), then moved by depth x n_water / n_tissue. In focus on the tissue top, the water gap is 1.969 mm. **8 of 30 checks fail (coated as the paper states).**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.2 | 1000 | 0.05 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.03 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.4 | 1000 | 0.03 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +10.8 | 0 | 0.32 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +20.6 | 200 | 0.29 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.6 | 0 | 0.39 | 2 HC125 |
| **FAIL** | Fig. 6c No lenses | ±6 points | +6.6 | 400 | 0.11 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125 |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +1.0 | 0 | 0.12 |  |
| PASS | Fig. 5a OBA, l_s 50 µm | ±3 points | +1.6 | 97.9-146.85 | 0.08 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +0.9 | 293.72-734.3 | 0.08 |  |
| PASS | Fig. 5a OBA, l_s 75 µm | ±3 points | +1.2 | 146.86-220.29 | 0.07 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +1.3 | 195.8 | 0.11 |  |
| PASS | Fig. 5a OBA, l_s 100 µm | ±3 points | +1.1 | 195.8-293.7 | 0.04 |  |
| PASS | Fig. 6b OFA | ±3 points | +0.7 | 1000 | 0.09 |  |
| PASS | Fig. 6b OBA | ±3 points | +1.1 | 200 | 0.06 |  |
| PASS | Fig. 6b Dichroic | ±3 points | +1.0 | 0 | 0.01 |  |
| PASS | Fig. 6b Lens 1 | ±3 points | +0.9 | 0 | 0.01 |  |
| PASS | Fig. 6b Lens 2 | ±3 points | +1.8 | 0 | 0.01 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.1 | 200 | 0.05 |  |
| PASS | Fig. 6c Lens 1 only | ±6 points | +5.1 | 1000 | 0.27 | 3 Lens 1 only |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | +0.1 | 0-1000 | 0.42 | model 77.8 -> 67.3 %, fall 13.5 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.5, range 2.7; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 5.2; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.4, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.4 l_s, falls 6.4; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.9, range 1.5; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 7.4; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.9 to 3.5; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.52; digitised 0.42 |

**The coatings, part of the primary model (#99, #110).** Each place's share is multiplied by the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.9–77.3 % at 0 µm, 77.2–77.6 % at 400 µm, 77.6–77.9 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is this reproduction's reading of the paper.

**Sensitivity: the surface losses.** Every check that changes against no surface losses, with the stated coatings and with one thing changed at a time. The window is **assumed here**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS, against none | PASS → FAIL, against none |
|---|---|---|---|
| No surface losses | 16 |  |  |
| Stated coatings only (the verdict's) | 8 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+2.1) | none |
| + a bare window at every PMT (assumed here, not stated) | 7 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+1.2); Fig. 6c Optimised (+5.5); Fig. 6c No lenses (+5.8) | Fig. 6c Lens 1 only (-6.9) |
| Lens 1 at its vendor's theoretical curve, not the limit | 8 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+1.1); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+2.2) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 8 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.7); Fig. 6b Detector (+2.0) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 16 | none | none |

| Fig. 6c, worst difference (points, ±6) | No surface losses | Stated coatings only (primary) | + bare window (assumed here) |
|---|---|---|---|
| Optimised | +12.8 FAIL | +10.8 FAIL | +5.5 PASS |
| Lens 2 only | +21.6 FAIL | +20.6 FAIL | +15.4 FAIL |
| HC125 | +27.6 FAIL | +27.6 FAIL | +21.7 FAIL |
| Lens 1 only | +5.5 PASS | +5.1 PASS | -6.9 FAIL |
| No lenses | +6.6 FAIL | +6.6 FAIL | +5.8 PASS |

Pairs in the wrong order only with the losses in. Stated coatings only: Optimised / HC125 at 200 µm. + a bare window at every PMT (assumed here, not stated): Optimised / HC125 at 200 µm.

**Sensitivity: no surface losses.** The checks on the geometric shares (those the losses do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm (no surface losses) | ±3 points | +7.1 | 97.9-146.85 | 0.10 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm (no surface losses) | ±3 points | +6.0 | 146.86-220.29 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm (no surface losses) | ±3 points | +5.5 | 195.8-293.7 | 0.05 |  |
| **FAIL** | Fig. 6b OBA (no surface losses) | ±3 points | +5.5 | 200 | 0.08 |  |
| **FAIL** | Fig. 6b Dichroic (no surface losses) | ±3 points | +5.0 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 1 (no surface losses) | ±3 points | +5.0 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 2 (no surface losses) | ±3 points | +6.0 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Detector (no surface losses) | ±3 points | +5.9 | 200 | 0.06 |  |
| **FAIL** | Fig. 6c Optimised (no surface losses) | ±6 points | +12.8 | 0 | 0.33 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (no surface losses) | ±6 points | +21.6 | 200 | 0.29 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (no surface losses) | ±6 points | +27.6 | 0 | 0.39 | 2 HC125 |
| **FAIL** | Fig. 6c No lenses (no surface losses) | ±6 points | +6.6 | 400 | 0.11 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations (no surface losses) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only |
| PASS | Fig. 6c Lens 1 only (no surface losses) | ±6 points | +5.5 | 1000 | 0.28 | 3 Lens 1 only |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall (no surface losses) | ±5 points of the digitised fall | +0.1 | 0-1000 | 0.42 | model 79.8 -> 69.0 %, fall 13.5 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 6.6; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.4 l_s, falls 8.1; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 9.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (no surface losses) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.4 to 4.1; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (no surface losses) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.52; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -2.3 | 0 | 0.09 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | +1.8 | 10 | 0.06 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.05 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.1 | 10 | 0.20 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -9.3 | 0 | 0.32 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -9.2 | 0 | 0.19 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA), with the primary model's losses in.

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +10.8 | 9.6 | **no** |
| 1 Lens 2 only | Lens 2 only | +20.6 | 19.1 | **no** |
| 2 HC125 | HC125 | +27.6 | 18.9 | **no** |
| 3 Lens 1 only | Lens 1 only | +5.1 | 3.5 | yes |
| 4 No lenses | No lenses | +6.6 | 4.5 | **no** |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +20.6 | 19.1 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -5.6 | 3.4 | yes |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +6.6 | 4.5 | **no** |
| 8 Optimised, bare cathode (sensitivity) | Optimised | +10.0 | 8.4 | **no** |
| 9 Lens 2 only, bare cathode (sensitivity) | Lens 2 only | +20.5 | 18.7 | **no** |
| 10 Lens 1 only, bare cathode (sensitivity) | Lens 1 only | -5.2 | 3.7 | yes |
| 11 No lenses, bare cathode (sensitivity) | No lenses | +6.6 | 4.5 | **no** |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +13.7 | 7.2 | **no** |
<!-- acceptance-full_patent_wd:end -->

## Quick run (in focus on the emitter)

<!-- acceptance-quick:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick.json` (quick run: 131072 photons a depth in 4 replicates, depths every 100 µm; RayCrafter 8533628). Paper values are **digitised** (±1-2 points). In focus on the emitter at every depth: in focus on the tissue top (the direct light leaves the OBA collimated), then moved towards the sample by depth x n_water / n_tissue (assumed: the paper does not say; a microscope images the plane it excites). In focus on the tissue top, the water gap is 1.969 mm. **9 of 30 checks fail (coated as the paper states).**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.1 | 1000 | 0.07 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.03 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.3 | 1000 | 0.08 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +8.5 | 1000 | 0.41 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +20.4 | 200 | 0.51 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.4 | 0 | 0.47 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | +6.1 | 1000 | 0.45 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -6.7 | 0-1000 | 0.51 | model 71.3 -> 66.5 %, fall 6.7 ± 0.5 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +2.5 | 0 | 0.16 |  |
| PASS | Fig. 5a OBA, l_s 50 µm | ±3 points | +1.6 | 97.9-146.85 | 0.13 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +1.9 | 293.72-734.3 | 0.20 |  |
| PASS | Fig. 5a OBA, l_s 75 µm | ±3 points | +1.1 | 146.86-220.29 | 0.08 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +2.5 | 195.8 | 0.24 |  |
| PASS | Fig. 5a OBA, l_s 100 µm | ±3 points | +1.1 | 195.8-293.7 | 0.11 |  |
| PASS | Fig. 6b OFA | ±3 points | +1.5 | 200 | 0.24 |  |
| PASS | Fig. 6b OBA | ±3 points | +1.1 | 200 | 0.11 |  |
| PASS | Fig. 6b Dichroic | ±3 points | +1.2 | 0 | 0.03 |  |
| PASS | Fig. 6b Lens 1 | ±3 points | +1.0 | 0 | 0.04 |  |
| PASS | Fig. 6b Lens 2 | ±3 points | +1.9 | 0 | 0.04 |  |
| PASS | Fig. 6b Detector | ±3 points | +1.3 | 200 | 0.09 |  |
| PASS | Fig. 6c No lenses | ±6 points | +3.4 | 400 | 0.23 | 4 No lenses |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.6, range 2.6; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 5.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.6, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 6.5; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.9, range 1.7; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 7.4; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.8 to 4.3; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**The coatings, part of the primary model (#99, #110).** Each place's share is multiplied by the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.6–77.1 % at 0 µm, 77.2–77.5 % at 400 µm, 77.6–77.8 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is this reproduction's reading of the paper.

**Sensitivity: the surface losses.** Every check that changes against no surface losses, with the stated coatings and with one thing changed at a time. The window is **assumed here**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS, against none | PASS → FAIL, against none |
|---|---|---|---|
| No surface losses | 17 |  |  |
| Stated coatings only (the verdict's) | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+1.3) | none |
| + a bare window at every PMT (assumed here, not stated) | 7 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+0.5); Fig. 6c Optimised (+3.9); Fig. 6c Lens 1 only (-4.1) | none |
| Lens 1 at its vendor's theoretical curve, not the limit | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.2); Fig. 6b Lens 2 (+2.0); Fig. 6b Detector (+1.5) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.0); Fig. 5a OBA, l_s 100 µm (+1.0); Fig. 6b OBA (+1.0); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+1.3) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 17 | none | none |

| Fig. 6c, worst difference (points, ±6) | No surface losses | Stated coatings only (primary) | + bare window (assumed here) |
|---|---|---|---|
| Optimised | +10.2 FAIL | +8.5 FAIL | +3.9 PASS |
| Lens 2 only | +21.4 FAIL | +20.4 FAIL | +14.7 FAIL |
| HC125 | +27.4 FAIL | +27.4 FAIL | +21.5 FAIL |
| Lens 1 only | +6.5 FAIL | +6.1 FAIL | -4.1 PASS |
| No lenses | +3.4 PASS | +3.4 PASS | -3.9 PASS |

Pairs in the wrong order only with the losses in. Stated coatings only: Optimised / Lens 2 only at 400 µm. + a bare window at every PMT (assumed here, not stated): Optimised / Lens 2 only at 400 µm.

**Sensitivity: no surface losses.** The checks on the geometric shares (those the losses do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm (no surface losses) | ±3 points | +7.2 | 97.9-146.85 | 0.16 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm (no surface losses) | ±3 points | +5.9 | 146.86-220.29 | 0.10 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm (no surface losses) | ±3 points | +5.4 | 195.8-293.7 | 0.14 |  |
| **FAIL** | Fig. 6b OBA (no surface losses) | ±3 points | +5.4 | 200 | 0.13 |  |
| **FAIL** | Fig. 6b Dichroic (no surface losses) | ±3 points | +5.2 | 0 | 0.04 |  |
| **FAIL** | Fig. 6b Lens 1 (no surface losses) | ±3 points | +5.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Lens 2 (no surface losses) | ±3 points | +6.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Detector (no surface losses) | ±3 points | +4.9 | 200 | 0.12 |  |
| **FAIL** | Fig. 6c Optimised (no surface losses) | ±6 points | +10.2 | 1000 | 0.42 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (no surface losses) | ±6 points | +21.4 | 200 | 0.52 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (no surface losses) | ±6 points | +27.4 | 0 | 0.47 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (no surface losses) | ±6 points | +6.5 | 1000 | 0.45 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations (no surface losses) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125 |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall (no surface losses) | ±5 points of the digitised fall | -6.7 | 0-1000 | 0.51 | model 73.1 -> 68.2 %, fall 6.7 ± 0.5 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 6c No lenses (no surface losses) | ±6 points | +3.4 | 400 | 0.23 | 4 No lenses |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.9; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 8.3; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 9.4; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (no surface losses) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.4 to 5.1; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (no surface losses) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -4.2 | 0 | 0.29 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | -2.3 | 0 | 0.24 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.16 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.0 | 10 | 0.31 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -10.4 | 0 | 0.28 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -10.8 | 0 | 0.44 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA), with the primary model's losses in.

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +8.5 | 6.7 | **no** |
| 1 Lens 2 only | Lens 2 only | +20.4 | 18.2 | **no** |
| 2 HC125 | HC125 | +27.4 | 17.8 | **no** |
| 3 Lens 1 only | Lens 1 only | +6.1 | 3.3 | **no** |
| 4 No lenses | No lenses | +3.4 | 2.7 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +20.4 | 18.2 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -2.7 | 1.8 | yes |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +3.4 | 2.7 | yes |
| 8 Optimised, bare cathode (sensitivity) | Optimised | +6.7 | 5.3 | **no** |
| 9 Lens 2 only, bare cathode (sensitivity) | Lens 2 only | +20.2 | 17.8 | **no** |
| 10 Lens 1 only, bare cathode (sensitivity) | Lens 1 only | +6.2 | 3.4 | **no** |
| 11 No lenses, bare cathode (sensitivity) | No lenses | +3.5 | 2.7 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | -5.9 | 4.9 | yes |
<!-- acceptance-quick:end -->

## Quick run: variant "patent WD behind coverslip"

<!-- acceptance-quick_patent_wd:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick_patent_wd.json` (quick_patent_wd run: 131072 photons a depth in 4 replicates, depths every 100 µm; RayCrafter 8533628). Paper values are **digitised** (±1-2 points). Variant 'patent WD behind coverslip': the patent's 2.05 mm of water behind the coverslip at depth 0 (focus about 80 µm above the tissue top, which the paper's model may have had), then moved by depth x n_water / n_tissue. In focus on the tissue top, the water gap is 1.969 mm. **8 of 30 checks fail (coated as the paper states).**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.1 | 1000 | 0.06 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.4 | 1000 | 0.08 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +11.1 | 0 | 0.52 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +20.6 | 200 | 0.33 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.4 | 0 | 0.40 | 2 HC125 |
| **FAIL** | Fig. 6c No lenses | ±6 points | +6.6 | 400 | 0.23 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125 |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +1.2 | 0 | 0.15 |  |
| PASS | Fig. 5a OBA, l_s 50 µm | ±3 points | +1.5 | 97.9-146.85 | 0.14 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +0.8 | 734.3 | 0.21 |  |
| PASS | Fig. 5a OBA, l_s 75 µm | ±3 points | +1.1 | 146.86-220.29 | 0.08 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +1.3 | 195.8 | 0.23 |  |
| PASS | Fig. 5a OBA, l_s 100 µm | ±3 points | +1.1 | 195.8-293.7 | 0.08 |  |
| PASS | Fig. 6b OFA | ±3 points | +0.5 | 1000 | 0.23 |  |
| PASS | Fig. 6b OBA | ±3 points | +1.1 | 200 | 0.09 |  |
| PASS | Fig. 6b Dichroic | ±3 points | +1.1 | 0 | 0.05 |  |
| PASS | Fig. 6b Lens 1 | ±3 points | +1.0 | 0 | 0.05 |  |
| PASS | Fig. 6b Lens 2 | ±3 points | +1.8 | 0 | 0.05 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.2 | 200 | 0.07 |  |
| PASS | Fig. 6c Lens 1 only | ±6 points | -4.9 | 0 | 0.47 | 3 Lens 1 only |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | +0.3 | 0-1000 | 0.63 | model 78.1 -> 67.4 %, fall 13.7 ± 0.6 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.4, range 2.7; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 5.1; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.4, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.7 l_s, falls 6.2; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.8, range 1.6; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 7.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.8 to 3.4; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.51; digitised 0.42 |

**The coatings, part of the primary model (#99, #110).** Each place's share is multiplied by the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.9–77.3 % at 0 µm, 77.2–77.6 % at 400 µm, 77.6–77.9 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is this reproduction's reading of the paper.

**Sensitivity: the surface losses.** Every check that changes against no surface losses, with the stated coatings and with one thing changed at a time. The window is **assumed here**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS, against none | PASS → FAIL, against none |
|---|---|---|---|
| No surface losses | 16 |  |  |
| Stated coatings only (the verdict's) | 8 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+2.2) | none |
| + a bare window at every PMT (assumed here, not stated) | 7 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+1.3); Fig. 6c Optimised (+5.7); Fig. 6c No lenses (+5.8) | Fig. 6c Lens 1 only (-6.8) |
| Lens 1 at its vendor's theoretical curve, not the limit | 8 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.1); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+2.3) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 8 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+1.0); Fig. 5a OBA, l_s 100 µm (+1.0); Fig. 6b OBA (+1.0); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.7); Fig. 6b Detector (+2.1) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 16 | none | none |

| Fig. 6c, worst difference (points, ±6) | No surface losses | Stated coatings only (primary) | + bare window (assumed here) |
|---|---|---|---|
| Optimised | +13.1 FAIL | +11.1 FAIL | +5.7 PASS |
| Lens 2 only | +21.6 FAIL | +20.6 FAIL | +15.4 FAIL |
| HC125 | +27.4 FAIL | +27.4 FAIL | +21.5 FAIL |
| Lens 1 only | +4.9 PASS | -4.9 PASS | -6.8 FAIL |
| No lenses | +6.6 FAIL | +6.6 FAIL | +5.8 PASS |

Pairs in the wrong order only with the losses in. Stated coatings only: Optimised / HC125 at 200 µm. + a bare window at every PMT (assumed here, not stated): Optimised / HC125 at 200 µm.

**Sensitivity: no surface losses.** The checks on the geometric shares (those the losses do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm (no surface losses) | ±3 points | +7.1 | 97.9-146.85 | 0.17 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm (no surface losses) | ±3 points | +5.9 | 146.86-220.29 | 0.11 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm (no surface losses) | ±3 points | +5.5 | 195.8-293.7 | 0.10 |  |
| **FAIL** | Fig. 6b OBA (no surface losses) | ±3 points | +5.5 | 200 | 0.11 |  |
| **FAIL** | Fig. 6b Dichroic (no surface losses) | ±3 points | +5.0 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b Lens 1 (no surface losses) | ±3 points | +5.1 | 0 | 0.06 |  |
| **FAIL** | Fig. 6b Lens 2 (no surface losses) | ±3 points | +6.1 | 0 | 0.06 |  |
| **FAIL** | Fig. 6b Detector (no surface losses) | ±3 points | +6.0 | 200 | 0.10 |  |
| **FAIL** | Fig. 6c Optimised (no surface losses) | ±6 points | +13.1 | 0 | 0.53 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (no surface losses) | ±6 points | +21.6 | 200 | 0.34 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (no surface losses) | ±6 points | +27.4 | 0 | 0.40 | 2 HC125 |
| **FAIL** | Fig. 6c No lenses (no surface losses) | ±6 points | +6.6 | 400 | 0.23 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations (no surface losses) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only |
| PASS | Fig. 6c Lens 1 only (no surface losses) | ±6 points | +4.9 | 1000 | 0.48 | 3 Lens 1 only |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall (no surface losses) | ±5 points of the digitised fall | +0.3 | 0-1000 | 0.63 | model 80.1 -> 69.1 %, fall 13.7 ± 0.6 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.7 l_s, falls 7.9; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 9.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (no surface losses) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.4 to 4.0; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (no surface losses) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.51; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -2.6 | 0 | 0.23 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | +1.8 | 10 | 0.26 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.14 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.0 | 10 | 0.31 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -9.4 | 0 | 0.51 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -9.7 | 0 | 0.40 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA), with the primary model's losses in.

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +11.1 | 9.7 | **no** |
| 1 Lens 2 only | Lens 2 only | +20.6 | 19.1 | **no** |
| 2 HC125 | HC125 | +27.4 | 18.9 | **no** |
| 3 Lens 1 only | Lens 1 only | -4.9 | 3.3 | yes |
| 4 No lenses | No lenses | +6.6 | 4.6 | **no** |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +20.6 | 19.1 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -5.6 | 3.3 | yes |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +6.6 | 4.6 | **no** |
| 8 Optimised, bare cathode (sensitivity) | Optimised | +10.3 | 8.5 | **no** |
| 9 Lens 2 only, bare cathode (sensitivity) | Lens 2 only | +20.4 | 18.7 | **no** |
| 10 Lens 1 only, bare cathode (sensitivity) | Lens 1 only | -5.1 | 3.5 | yes |
| 11 No lenses, bare cathode (sensitivity) | No lenses | +6.6 | 4.6 | **no** |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +13.5 | 7.2 | **no** |
<!-- acceptance-quick_patent_wd:end -->

## Sensitivity: no refocusing, in focus on the tissue top (quick)

<!-- acceptance-quick_fixed_focus:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick_fixed_focus.json` (quick_fixed_focus run: 131072 photons a depth in 4 replicates, depths every 100 µm; RayCrafter 8533628). Paper values are **digitised** (±1-2 points). Sensitivity: in focus on the tissue top at every depth (no refocusing). In focus on the tissue top, the water gap is 1.969 mm. **17 of 30 checks fail (coated as the paper states).**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OFA, l_s 50 µm | ±3 points | -4.7 | 195.8-489.5 | 0.20 |  |
| **FAIL** | Fig. 5a OFA, l_s 75 µm | ±3 points | -7.2 | 293.72-734.3 | 0.21 |  |
| **FAIL** | Fig. 5a OFA, l_s 100 µm | ±3 points | -8.1 | 391.6-979 | 0.18 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.2 | 1000 | 0.08 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.3 | 1000 | 0.05 |  |
| **FAIL** | Fig. 6b OFA | ±3 points | -7.3 | 1000 | 0.15 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +18.7 | 200 | 0.49 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +20.2 | 200 | 0.50 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.4 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -8.9 | 400 | 0.43 | 3 Lens 1 only |
| **FAIL** | Fig. 6c No lenses | ±6 points | +28.8 | 200 | 0.36 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Lens 1 only / No lenses; 400 µm: Lens 1 only / No lenses |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -17.5 | 0-1000 | 0.75 | model 71.3 -> 74.2 %, fall -4.0 ± 0.8 %; digitised 67 -> 58 %, fall 13.4 % |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.8, range 3.5; digitised rise +7.0, range 1.5 |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +2.4, range 5.4; digitised rise +4.0, range 1.0 |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +1.3, range 7.0; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA, l_s 50 µm | ±3 points | +1.4 | 97.9-146.85 | 0.12 |  |
| PASS | Fig. 5a OBA, l_s 75 µm | ±3 points | +0.9 | 0 | 0.07 |  |
| PASS | Fig. 5a OBA, l_s 100 µm | ±3 points | +0.9 | 0 | 0.05 |  |
| PASS | Fig. 6b OBA | ±3 points | -1.1 | 600 | 0.06 |  |
| PASS | Fig. 6b Dichroic | ±3 points | +1.2 | 0 | 0.03 |  |
| PASS | Fig. 6b Lens 1 | ±3 points | +1.0 | 0 | 0.04 |  |
| PASS | Fig. 6b Lens 2 | ±3 points | +1.9 | 0 | 0.04 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.9 | 200 | 0.06 |  |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 5.0; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 6.3; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.0 l_s, falls 7.2; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.0 to 4.3; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**The coatings, part of the primary model (#99, #110).** Each place's share is multiplied by the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.6–77.1 % at 0 µm, 77.8–78.0 % at 400 µm, 78.0–78.1 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is this reproduction's reading of the paper.

**Sensitivity: the surface losses.** Every check that changes against no surface losses, with the stated coatings and with one thing changed at a time. The window is **assumed here**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS, against none | PASS → FAIL, against none |
|---|---|---|---|
| No surface losses | 25 |  |  |
| Stated coatings only (the verdict's) | 17 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.9); Fig. 6b OBA (-1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+2.9) | none |
| + a bare window at every PMT (assumed here, not stated) | 17 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.9); Fig. 6b OBA (-1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+2.0) | none |
| Lens 1 at its vendor's theoretical curve, not the limit | 18 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.9); Fig. 6b OBA (-1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.2); Fig. 6b Lens 2 (+2.0) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 17 | Fig. 5a OBA, l_s 50 µm (+1.3); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.8); Fig. 6b OBA (-1.2); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+2.8) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 25 | none | none |

| Fig. 6c, worst difference (points, ±6) | No surface losses | Stated coatings only (primary) | + bare window (assumed here) |
|---|---|---|---|
| Optimised | +21.0 FAIL | +18.7 FAIL | +12.8 FAIL |
| Lens 2 only | +21.2 FAIL | +20.2 FAIL | +14.6 FAIL |
| HC125 | +27.4 FAIL | +27.4 FAIL | +21.5 FAIL |
| Lens 1 only | -8.6 FAIL | -8.9 FAIL | -10.4 FAIL |
| No lenses | +28.8 FAIL | +28.8 FAIL | +26.3 FAIL |

Pairs in the wrong order only with the losses in. Stated coatings only: none. + a bare window at every PMT (assumed here, not stated): none.

**Sensitivity: no surface losses.** The checks on the geometric shares (those the losses do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm (no surface losses) | ±3 points | +6.9 | 97.9-146.85 | 0.16 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm (no surface losses) | ±3 points | +5.3 | 146.86-220.29 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm (no surface losses) | ±3 points | +4.9 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b OBA (no surface losses) | ±3 points | +4.9 | 0 | 0.08 |  |
| **FAIL** | Fig. 6b Dichroic (no surface losses) | ±3 points | +5.2 | 0 | 0.04 |  |
| **FAIL** | Fig. 6b Lens 1 (no surface losses) | ±3 points | +5.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Lens 2 (no surface losses) | ±3 points | +6.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Detector (no surface losses) | ±3 points | +6.9 | 200 | 0.08 |  |
| **FAIL** | Fig. 6c Optimised (no surface losses) | ±6 points | +21.0 | 200 | 0.51 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (no surface losses) | ±6 points | +21.2 | 200 | 0.51 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (no surface losses) | ±6 points | +27.4 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (no surface losses) | ±6 points | -8.6 | 400 | 0.44 | 3 Lens 1 only |
| **FAIL** | Fig. 6c No lenses (no surface losses) | ±6 points | +28.8 | 200 | 0.36 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations (no surface losses) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Lens 1 only / No lenses; 400 µm: Lens 1 only / No lenses |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall (no surface losses) | ±5 points of the digitised fall | -17.5 | 0-1000 | 0.75 | model 73.1 -> 76.1 %, fall -4.0 ± 0.8 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.3; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 8.0; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (no surface losses) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.0 l_s, falls 9.1; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (no surface losses) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.1 to 5.1; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (no surface losses) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -4.2 | 0 | 0.29 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | -2.3 | 0 | 0.24 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.16 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.0 | 10 | 0.47 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | +9.3 | 10 | 0.49 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | +7.2 | 10 | 0.41 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA), with the primary model's losses in.

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +18.7 | 15.8 | **no** |
| 1 Lens 2 only | Lens 2 only | +20.2 | 18.1 | **no** |
| 2 HC125 | HC125 | +27.4 | 18.3 | **no** |
| 3 Lens 1 only | Lens 1 only | -8.9 | 7.0 | **no** |
| 4 No lenses | No lenses | +28.8 | 15.6 | **no** |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +20.2 | 18.1 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -10.2 | 8.4 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +28.8 | 15.6 | **no** |
| 8 Optimised, bare cathode (sensitivity) | Optimised | +18.2 | 14.9 | **no** |
| 9 Lens 2 only, bare cathode (sensitivity) | Lens 2 only | +20.0 | 17.9 | **no** |
| 10 Lens 1 only, bare cathode (sensitivity) | Lens 1 only | -8.9 | 6.9 | **no** |
| 11 No lenses, bare cathode (sensitivity) | No lenses | +28.8 | 15.6 | **no** |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +14.3 | 7.9 | **no** |
<!-- acceptance-quick_fixed_focus:end -->
