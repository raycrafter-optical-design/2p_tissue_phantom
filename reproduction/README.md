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
206.04, Ø5 cathode. **HC125: no recess geometry is known**, bare Ø21 cathode.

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

- Designs 5–7 repeat 1, 3 and 4 with a Ø23 aperture. 8–11 repeat 0, 1, 3 and 4 with a bare Ø5
  cathode (no recess). 12 is Lens 2 only, turned plano first (its rear principal plane at
  f = 30 mm before the cathode). The paper does not say which way round its Lens 2 only was.
- Designs 13–36 are the sensitivity runs of #98 (`sensitivity_fig6c.py`; results and plots
  `sensitivity_fig6c_*`): the paper's 5 × 5 mm cathode (13–16, 19), "f1" read as 80 mm (17, 18),
  more Ø23 apertures for HC125 (20–22), Dichroic 2 between the lenses (23–34), and HC125 and
  Lens 2 only moved close to the OBA (35, 36). None is primary, so
  the tables of the runs below leave them out. Their summary (`sensitivity_fig6c_summary.json`,
  `with_losses`) also has every replacement with the stated coatings, and with the assumed window
  (#99), worked out from the committed runs. Every design has a quick and a full run at RayCrafter
  597dc855 (#101).
- **"(coated)" rows (#99):** each place times the transmission up to it, with the coatings the paper
  states and nothing else: MgF₂ on the objective, the vendors' limits for Lens 1 (OptoSigma A55,
  0.6 % a face) and Lens 2 (Thorlabs -A, 0.5 %). `coatings_stated.json` holds each source. That
  every air–glass face of the objective is coated is our reading of "all lenses". Fig. 6c, a share
  of the OBA's light, takes only the losses behind the OBA.
- **Sensitivities** (`coating_effects.py`): a bare window at every PMT (**our assumption**; the paper
  does not mention one), Lens 1 at its vendor's curve, MgF₂ at 550 nm, and MgF₂ on the objective's
  outer faces only. Each run's section lists every check that changes.
- RayCrafter works the transmission out (`objective_transmission.py`), for the central ray at normal
  incidence. Loss per ray at its real angle is raycrafter#540 (open); `coating_angle_error.py` says
  how much it matters (1–3 % of the light collected).
- The coated rows are extras. `acceptance.COATED_IS_PRIMARY` (off) would make the stated coatings
  the verdict: Rob's decision. The counts here and on the page would then say "(coated as the paper
  states)", but these would still need changing: the "Extra, not a verdict" section would repeat the
  verdict and the geometric rows would be gone; the "No coatings (the verdict)" label; the page's
  "Our shares are geometric" and "in no verdict" text; the plots' "extra" legend and badges; and the
  page's Fig. 7b caption, which reads the geometric results.
- `--transmission-only <results JSON>` works the transmission out again without a new run.
- "× T (Evident)" (#73) multiplies the same places by Evident's published transmission of the
  XLUMPLFLN20XW at 520 nm (78.9 ± 1.0 %, digitised from their graph;
  `objective_transmission_independent.json` holds the source and how it was read).
  `acceptance.independent_rows` re-runs the eight OBA-offset checks at T and at its ends; a row
  passes only if it passes at all three. Extra rows with their own PASS/FAIL, not the verdict.
- Tolerances are the plan's §WP5; the trend tolerances are in `acceptance.py` and `log.md`
  (proposed, awaiting Rob). Fig. 6c ordering ignores pairs the paper puts within 4 points of each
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

- **The objective's surface loss (#45): 7 fails.** These are the Figs 5a and 6b OBA, Dichroic,
  Lens 1 and Lens 2, which are 5–7 points high. Our shares are geometric. With the paper's coatings
  in, all of them pass (coated table), if every air–glass face of the objective is coated, which is
  our reading; with only its outer faces coated they all fail. Times Evident's transmission they pass. **No Fig. 6c
  check of the primary designs is fixed in any run, and Optimised (−8.4 → −9.9) and Lens 1 only (−7.9 → −8.3) get worse.**
  Whether the coated rows become the verdict is Rob's decision.
- **A window at the PMTs would matter more, but it is our assumption.** Bare, it takes 7 % from every
  detector: Optimised goes to −13.8, and Lens 2 only improves (+21.0 → +14.4) but still fails.
- **Fig. 5b shape: 3 fails** (Ø38 at 1000 µm is 99 % against 87–92 %). Ours is *wider* over 0–3°
  (θ_f = 0 is about 10 points lower), agrees at 2.9°, and has no tail: about 100 % is inside 10°,
  where the paper still has 7–11 % beyond 18°. Clear lens-rim annuli
  and edges inside the objective can make such a tail: with them clear, our Zemax model puts 92 %
  inside Ø38, as the paper does, and with them black 99 % (Z3's saved rays at l_s 100; #100).
  But clear rims then miss at Ø23: 72.5 %, where the paper has 82 % and black rims give 81.1 %. The
  cause is **not demonstrated**: the paper does not say how its rims were treated. The other two
  scattering lengths and the surface were traced on 2026-12-24 (#111) and show the same: no
  treatment of the rims matches the paper at every circle, depth and scattering length
  (`zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md`).
- **Paths behind the dichroic: Lens 2 only +21, HC125 +27.5 and Lens 1 only −8, plus the ordering.**
  Our direct light reaches the Lens 2 only and HC125 detectors completely; the paper's does not. It
  is not the tracing: Z3 (this geometry in Zemax) passed. #98 ruled out more Ø23 stops for HC125,
  "f1" as 80 mm, a 22° angle cut at the photocathode and a defocus (our light matches Fig. 5b at the
  dichroic's plane at 0 µm). So the loss arises behind that plane or in the normalisation.
- **The paper's 5 × 5 mm cathode (#98): not decided.** With no surface loss behind the OBA it
  overshoots (Optimised +10.1 instead of −8.4; still 17 fails). The paper states only the coatings
  as surface losses; the H7422's window is our assumption (#99). Failing of 30 (full), disc / square:
  no losses 17 / 17 in focus and 15 / 16 with the patent WD; stated coatings 9 / 9 and 7 / 8;
  coatings and the assumed window 10 / 7 and 8 / 7. **The square beats the disc only with
  something we assume:** the window, or Dichroic 2 at 99.8 mm (6 fail in focus with the stated
  coatings and no window). At the other two places tried 9 still fail. Dichroic 2's place is our
  assumption, and its Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). With the stated coatings its Optimised still fails (+8.4 in focus, +10.8 patent
  WD). With the window and the patent WD, the square turns Lens 1 only from PASS (+5.5 with no
  losses) to FAIL (−6.9). The table is under "Every check by cause". Lens 2 only turned plano
  first is −8.3 (design 12) in focus and +13.0 with the patent WD; its orientation is not stated.
- **The focus (depth 0): 3 fails.** These are Optimised −8.4 at 0 µm, its fall, and the detector
  not parallel to the OBA. In focus on the emitter, Optimised is flat with depth (58.6 → 58.0 %, a
  1.0 % fall), where the paper falls 67 → 58 (13.4 %). With the variant "patent WD behind
  coverslip" (focus about 80 µm above the emitter), Optimised passes (−1.5; −3.1
  with the stated coatings, but −7.5, a fail, with the assumed window), falls 9.8 % (passes)
  and the detector runs parallel. But Lens 1 only gets worse (−10.3) and the Fig. 6b detector fails
  (+3.3): 15 of 30 fail, against 17 in focus. The paper's model may have had this offset. With no
  refocusing at all, 26 of 30 fail (quick).

What passes: the OFA (all of Figs 5a and 6b), the Fig. 6b detector, No lenses, and the plan's
trends (OFA rise and plateau, OBA peak at about 2 l_s, Lens 2 only halving: 0.49 against 0.42).

## Every check by cause

The rule is **proposed, awaiting Rob**. A check counts as explained only if a committed run passes it
with the coatings and the photocathode as the paper states, wherever Dichroic 2 is put. The paper
states Dichroic 2 too, but not its place.

<!-- findings:start -->
Generated by `findings.py` from the committed full runs (524288 photons a depth, 4 replicates; RayCrafter 597dc855). Verdict run: Ø5 disc, no surface losses, in focus on the emitter, full run. Paper values are **digitised**.

| Category | Checks |
|---|---|
| Passes | 13 |
| Fails; explained by what the paper states, with our reading of its coatings | 8 |
| Fails; a possible cause was tested, but it is not demonstrated | 4 |
| Fails; unexplained | 5 |

7 of the 8 explained checks rest on our reading that every air–glass face of the objective is coated. With only its outer faces coated they fail again, and 17 of 30 fail with the disc (17 with the square).

| Check | Worst difference | Category | Evidence | Issues |
|---|---|---|---|---|
| Fig. 5a OBA, l_s 50 µm | +7.1 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.5 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-6.6 points). | #99 |
| Fig. 5a OBA, l_s 75 µm | +6.0 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.3 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-6.0 points). | #99 |
| Fig. 5a OBA, l_s 100 µm | +5.5 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.1 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-5.6 points). | #99 |
| Fig. 6b OBA | +5.5 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.1 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-5.4 points). | #99 |
| Fig. 6b Dichroic | +5.1 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.1 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-4.7 points). | #99 |
| Fig. 6b Lens 1 | +5.2 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.0 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-4.7 points). | #99 |
| Fig. 6b Lens 2 | +6.2 | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: +1.8 points. It passes with the stated coatings alone. This rests on our reading that every air–glass face of the objective is coated: with only the outer faces coated it fails (-3.8 points). | #99 |
| Fig. 6b detector parallel to the OBA |  | fails: explained, with our reading of the coatings | With the stated coatings and the 5 x 5 mm photocathode in: model OBA - detector 2.9 to 4.4; digitised 4.0 to 4.5. It passes with the stated coatings or the 5 x 5 mm photocathode alone. It passes on the other reading too (only the objective's outer faces coated). | #99, #98 |
| Fig. 5b Ø38 at 1000 µm, l_s 100 µm | +7.4 | fails: a cause tested, not demonstrated | Clear lens-rim annuli and edges inside the objective can make such a tail: in our Zemax model Ø38 holds 91.9 % with clear rims and 99.1 % with black ones (paper 92 %). But clear rims then miss at Ø23: 72.5 %, where the paper has 82 % and black rims give 81.1 %. Not stated in the paper: whether the rims and edges of the objective's lenses are clear or black. | #100 |
| Fig. 6c Optimised | -8.4 | fails: a cause tested, not demonstrated | With the stated coatings and the 5 x 5 mm photocathode in it still fails: +8.4 points. Dichroic 2 is stated too, but not its place. With it in as well, at 99.8 mm from the OBA it passes (+4.9 points); at 131.2 mm from the OBA it fails (+8.0 points); at 162.6 mm from the OBA it fails (+8.4 points). The places are our assumption, and Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). | #98 |
| Fig. 6c Lens 1 only | -7.9 | fails: a cause tested, not demonstrated | With the stated coatings and the 5 x 5 mm photocathode in it still fails: +6.5 points. Dichroic 2 is stated too, but not its place. With it in as well, at 99.8 mm from the OBA it passes (-2.8 points); at 131.2 mm from the OBA it fails (+6.1 points); at 162.6 mm from the OBA it fails (+6.5 points). The places are our assumption, and Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). | #98 |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -12.4 | fails: a cause tested, not demonstrated | With the stated coatings and the 5 x 5 mm photocathode in it still fails: -6.7 points. Dichroic 2 is stated too, but not its place. With it in as well, at 99.8 mm from the OBA it passes (-2.4 points); at 131.2 mm from the OBA it fails (-6.4 points); at 162.6 mm from the OBA it fails (-6.7 points). The places are our assumption, and Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm). | #98 |
| Fig. 5b Ø38 at 1000 µm, l_s 50 µm | +12.2 | fails: unexplained | Ø38 holds 99.2 % in ours and 87 % in the paper. Zemax rays at this l_s (#111) match the paper at Ø38 with clear lens rims, but not at the narrower circles, nor at 18° for l_s 50: not demonstrated (zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md). Not stated in the paper: whether the rims and edges of the objective's lenses are clear or black. | #100 |
| Fig. 5b Ø38 at 1000 µm, l_s 75 µm | +9.3 | fails: unexplained | Ø38 holds 99.3 % in ours and 90 % in the paper. Zemax rays at this l_s (#111) match the paper at Ø38 with clear lens rims, but not at the narrower circles, nor at 18° for l_s 50: not demonstrated (zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md). Not stated in the paper: whether the rims and edges of the objective's lenses are clear or black. | #100 |
| Fig. 6c Lens 2 only | +21.0 | fails: unexplained | With the stated coatings and the 5 x 5 mm photocathode in: +20.4 points. No committed full run passes it. The closest is -6.02 ± 0.19 points (limit ±6 points, so it misses by 0.02): Square photocathode + Lens 2 only plano first, no losses, in focus on the emitter. The same run at quick settings passes (-5.2 points), so this fail is a close call. Not stated in the paper: which way round Lens 2 is in Lens 2 only. | #98 |
| Fig. 6c HC125 | +27.5 | fails: unexplained | With the stated coatings and the 5 x 5 mm photocathode in: +27.5 points. No committed full run passes it. The closest is +21.62 ± 0.04 points (limit ±6 points, so it misses by 15.62): Disc, stated coatings + window (our assumption), in focus on the emitter. Not stated in the paper: the HC125's window or housing. | #98 |
| Fig. 6c ordering of the five configurations |  | fails: unexplained | With the stated coatings and the 5 x 5 mm photocathode in: 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only. No committed full run passes it. Not stated in the paper: which way round Lens 2 is in Lens 2 only; the HC125's window or housing. | #98 |

**Failing checks in the verdict run and beside it.** The table lists 9 variants, not every committed run. These, left out, do worse than the verdict run (in focus, no losses): design 17 Lens 2 only, 80 mm before the cathode (18 fail); design 18 Lens 2 only, 80 mm, plano first (18 fail); design 36 Lens 2 only, as close to the OBA as fits (18 fail); design 35 HC125, as close to the OBA as fits with design 36 Lens 2 only, as close to the OBA as fits (18 fail). Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm), and its place is our assumption.

| Failing of 30, full runs | In focus on the emitter | Patent working distance |
|---|---|---|
| Disc, no losses | 17 (the verdict) | 15 |
| Disc, stated coatings | 9 | 7 |
| Square, no losses | 17 | 16 |
| Square, stated coatings | 9 | 8 |
| Disc, stated coatings + window (our assumption) | 10 | 8 |
| Square, stated coatings + window (our assumption) | 7 | 7 |
| Square, stated coatings, Dichroic 2 at 99.8 mm (place assumed) | 6 | 8 |
| Square, stated coatings, Dichroic 2 at 131.2 mm (place assumed) | 9 | 8 |
| Square, stated coatings, Dichroic 2 at 162.6 mm (place assumed) | 9 | 8 |

**The photocathode's shape and the surface losses.** Worst difference in points and verdict, for the checks on the photocathode's light. Only the first column in focus is the verdict. The window is **our assumption**: the paper mentions none.

In focus on the emitter:

| Check | Disc, no losses (the verdict) | Disc, stated coatings | Square, no losses | Square, stated coatings | Disc, stated coatings + window (our assumption) | Square, stated coatings + window (our assumption) |
|---|---|---|---|---|---|---|
| Fig. 6b Detector | +2.1 PASS | -1.0 PASS | +4.8 FAIL | +1.3 PASS | -1.6 PASS | +0.4 PASS |
| Fig. 6b detector parallel to the OBA | FAIL | PASS | PASS | PASS | FAIL | PASS |
| Fig. 6c HC125 | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +21.6 FAIL | +21.6 FAIL |
| Fig. 6c Lens 1 only | -7.9 FAIL | -8.3 FAIL | +6.9 FAIL | +6.5 FAIL | -9.9 FAIL | +4.5 PASS |
| Fig. 6c Lens 2 only | +21.0 FAIL | +20.1 FAIL | +21.3 FAIL | +20.4 FAIL | +14.4 FAIL | +14.7 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | -5.2 PASS | -5.2 PASS | +3.4 PASS | +3.4 PASS | -5.6 PASS | -3.9 PASS |
| Fig. 6c Optimised | -8.4 FAIL | -9.9 FAIL | +10.1 FAIL | +8.4 FAIL | -13.8 FAIL | +3.8 PASS |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -12.4 FAIL | -12.4 FAIL | -6.7 FAIL | -6.7 FAIL | -12.4 FAIL | -6.7 FAIL |
| Failing of all 30 | 17 | 9 | 17 | 9 | 10 | 7 |

Patent working distance:

| Check | Disc, no losses | Disc, stated coatings | Square, no losses | Square, stated coatings | Disc, stated coatings + window (our assumption) | Square, stated coatings + window (our assumption) |
|---|---|---|---|---|---|---|
| Fig. 6b Detector | +3.3 FAIL | -0.5 PASS | +5.9 FAIL | +2.1 PASS | -1.0 PASS | +1.2 PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c HC125 | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +21.7 FAIL | +21.7 FAIL |
| Fig. 6c Lens 1 only | -10.3 FAIL | -10.6 FAIL | +5.5 PASS | +5.1 PASS | -12.1 FAIL | -6.9 FAIL |
| Fig. 6c Lens 2 only | +21.3 FAIL | +20.4 FAIL | +21.6 FAIL | +20.6 FAIL | +14.8 FAIL | +15.4 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | +4.2 PASS | +4.2 PASS | +6.6 FAIL | +6.6 FAIL | +3.6 PASS | +5.8 PASS |
| Fig. 6c Optimised | -1.5 PASS | -3.1 PASS | +12.8 FAIL | +10.8 FAIL | -7.5 FAIL | +5.5 PASS |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -3.6 PASS | -3.6 PASS | +0.1 PASS | +0.1 PASS | -3.6 PASS | +0.1 PASS |
| Failing of all 30 | 15 | 7 | 16 | 8 | 8 | 7 |

**Dichroic 2.** The paper states that it is in the model, not where. Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm), and the three places are **our assumption**.

In focus on the emitter:

| Check | Disc, no losses (the verdict) | Square, stated coatings | Square, stated coatings, Dichroic 2 at 99.8 mm (place assumed) | Square, stated coatings, Dichroic 2 at 131.2 mm (place assumed) | Square, stated coatings, Dichroic 2 at 162.6 mm (place assumed) |
|---|---|---|---|---|---|
| Fig. 6b Detector | +2.1 PASS | +1.3 PASS | +1.0 PASS | +1.2 PASS | +1.3 PASS |
| Fig. 6b detector parallel to the OBA | FAIL | PASS | PASS | PASS | PASS |
| Fig. 6c HC125 | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL | +27.5 FAIL |
| Fig. 6c Lens 1 only | -7.9 FAIL | +6.5 FAIL | -2.8 PASS | +6.1 FAIL | +6.5 FAIL |
| Fig. 6c Lens 2 only | +21.0 FAIL | +20.4 FAIL | +20.4 FAIL | +20.4 FAIL | +20.4 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | -5.2 PASS | +3.4 PASS | +3.4 PASS | +3.4 PASS | +3.4 PASS |
| Fig. 6c Optimised | -8.4 FAIL | +8.4 FAIL | +4.9 PASS | +8.0 FAIL | +8.4 FAIL |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -12.4 FAIL | -6.7 FAIL | -2.4 PASS | -6.4 FAIL | -6.7 FAIL |
| Failing of all 30 | 17 | 9 | 6 | 9 | 9 |

Patent working distance:

| Check | Disc, no losses | Square, stated coatings | Square, stated coatings, Dichroic 2 at 99.8 mm (place assumed) | Square, stated coatings, Dichroic 2 at 131.2 mm (place assumed) | Square, stated coatings, Dichroic 2 at 162.6 mm (place assumed) |
|---|---|---|---|---|---|
| Fig. 6b Detector | +3.3 FAIL | +2.1 PASS | +1.8 PASS | +2.1 PASS | +2.1 PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c HC125 | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL | +27.6 FAIL |
| Fig. 6c Lens 1 only | -10.3 FAIL | +5.1 PASS | -5.7 PASS | -5.1 PASS | +5.1 PASS |
| Fig. 6c Lens 2 only | +21.3 FAIL | +20.6 FAIL | +20.6 FAIL | +20.6 FAIL | +20.6 FAIL |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c No lenses | +4.2 PASS | +6.6 FAIL | +6.6 FAIL | +6.6 FAIL | +6.6 FAIL |
| Fig. 6c Optimised | -1.5 PASS | +10.8 FAIL | +9.6 FAIL | +10.7 FAIL | +10.8 FAIL |
| Fig. 6c ordering of the five configurations | FAIL | FAIL | FAIL | FAIL | FAIL |
| Optimised relative fall over 0-1000 µm matches the digitised fall | -3.6 PASS | +0.1 PASS | +4.3 PASS | +0.4 PASS | +0.1 PASS |
| Failing of all 30 | 15 | 8 | 8 | 8 | 8 |
<!-- findings:end -->

## Full run (in focus on the emitter)

<!-- acceptance-full:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_full.json` (full run: 524288 photons a depth in 4 replicates, depths every 25 µm; RayCrafter 597dc85). Paper values are **digitised** (±1-2 points). In focus on the emitter at every depth: in focus on the tissue top (the direct light leaves the OBA collimated), then moved towards the sample by depth x n_water / n_tissue (assumed: the paper does not say; a microscope images the plane it excites). In focus on the tissue top, the water gap is 1.969 mm. **17 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm | ±3 points | +7.1 | 97.9-146.85 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm | ±3 points | +6.0 | 146.86-220.29 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm | ±3 points | +5.5 | 195.8-293.7 | 0.06 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.2 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.4 | 1000 | 0.03 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.5 | 200 | 0.07 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.1 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.2 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.2 | 0 | 0.02 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | -8.4 | 0 | 0.21 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.0 | 200 | 0.22 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.5 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -7.9 | 0 | 0.19 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125 |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -12.4 | 0-1000 | 0.38 | model 58.6 -> 58.0 %, fall 1.0 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| **FAIL** | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.6 to 7.9; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +2.3 | 0 | 0.13 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +2.0 | 293.72-734.3 | 0.08 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +2.5 | 195.8 | 0.09 |  |
| PASS | Fig. 6b OFA | ±3 points | +1.5 | 200 | 0.08 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.1 | 200 | 0.06 |  |
| PASS | Fig. 6c No lenses | ±6 points | -5.2 | 0 | 0.08 | 4 No lenses |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.7, range 2.6; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 6.9; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.6, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 8.4; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.0, range 1.7; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 9.6; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra, not a verdict: with the coatings the paper states (coated) (#99).** Each place times the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.6–77.1 % at 0 µm, 77.2–77.5 % at 400 µm, 77.6–77.8 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is our reading.

Every check that changes, with the stated coatings and with one thing changed at a time. The window is **our assumption**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS | PASS → FAIL |
|---|---|---|---|
| No coatings (the verdict) | 17 |  |  |
| Stated coatings only | 9 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.3); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b detector parallel to the OBA | none |
| + a bare window at every PMT (our assumption, not stated) | 10 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.3); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8) | none |
| Lens 1 at its vendor's theoretical curve, not the limit | 9 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.3); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.2); Fig. 6b Lens 2 (+2.0); Fig. 6b detector parallel to the OBA | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 9 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.8); Fig. 6b detector parallel to the OBA | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 17 | Fig. 6b detector parallel to the OBA | Fig. 6b Detector (-4.6) |

| Fig. 6c, worst difference (points, ±6) | No coatings | Stated coatings only | + bare window (our assumption) |
|---|---|---|---|
| Optimised | -8.4 FAIL | -9.9 FAIL | -13.8 FAIL |
| Lens 2 only | +21.0 FAIL | +20.1 FAIL | +14.4 FAIL |
| HC125 | +27.5 FAIL | +27.5 FAIL | +21.6 FAIL |
| Lens 1 only | -7.9 FAIL | -8.3 FAIL | -9.9 FAIL |
| No lenses | -5.2 PASS | -5.2 PASS | -5.6 PASS |

New wrong pairs in the ordering check. Stated coatings only: Optimised / Lens 2 only at 600 µm. + a bare window at every PMT (our assumption, not stated): Optimised / Lens 2 only at 600 µm.

The checks with the stated coatings (those the coatings do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 6c Optimised (coated) | ±6 points | -9.9 | 0 | 0.20 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (coated) | ±6 points | +20.1 | 200 | 0.22 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (coated) | ±6 points | +27.5 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (coated) | ±6 points | -8.3 | 0 | 0.19 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations (coated) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125; 600 µm: Optimised / Lens 2 only |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall (coated) | ±5 points of the digitised fall | -12.4 | 0-1000 | 0.38 | model 57.1 -> 56.5 %, fall 1.0 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA, l_s 50 µm (coated) | ±3 points | +1.5 | 97.9-146.85 | 0.07 |  |
| PASS | Fig. 5a OBA, l_s 75 µm (coated) | ±3 points | +1.3 | 146.86-220.29 | 0.07 |  |
| PASS | Fig. 5a OBA, l_s 100 µm (coated) | ±3 points | +1.1 | 195.8-293.7 | 0.05 |  |
| PASS | Fig. 6b OBA (coated) | ±3 points | +1.1 | 200 | 0.06 |  |
| PASS | Fig. 6b Dichroic (coated) | ±3 points | +1.1 | 0 | 0.02 |  |
| PASS | Fig. 6b Lens 1 (coated) | ±3 points | +1.0 | 0 | 0.02 |  |
| PASS | Fig. 6b Lens 2 (coated) | ±3 points | +1.8 | 0 | 0.02 |  |
| PASS | Fig. 6b Detector (coated) | ±3 points | -1.0 | 0 | 0.05 |  |
| PASS | Fig. 6c No lenses (coated) | ±6 points | -5.2 | 0 | 0.08 | 4 No lenses |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 5.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.6; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 7.5; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (coated) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.7 to 6.4; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (coated) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -4.0 | 0 | 0.08 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | -2.3 | 0 | 0.10 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.03 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.1 | 10 | 0.19 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -10.2 | 0 | 0.31 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -10.4 | 0 | 0.22 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -8.4 | 4.7 | **no** |
| 1 Lens 2 only | Lens 2 only | +21.0 | 18.5 | **no** |
| 2 HC125 | HC125 | +27.5 | 17.9 | **no** |
| 3 Lens 1 only | Lens 1 only | -7.9 | 4.9 | **no** |
| 4 No lenses | No lenses | -5.2 | 2.5 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.0 | 18.5 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -8.5 | 5.8 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | -5.2 | 2.5 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -9.4 | 5.6 | **no** |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +20.8 | 18.1 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -8.3 | 5.1 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | -5.2 | 2.5 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | -8.3 | 6.2 | **no** |
<!-- acceptance-full:end -->

## Full run: variant "patent WD behind coverslip"

<!-- acceptance-full_patent_wd:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_full_patent_wd.json` (full_patent_wd run: 524288 photons a depth in 4 replicates, depths every 25 µm; RayCrafter 597dc85). Paper values are **digitised** (±1-2 points). Variant 'patent WD behind coverslip': the patent's 2.05 mm of water behind the coverslip at depth 0 (focus about 80 µm above the tissue top, which the paper's model may have had), then moved by depth x n_water / n_tissue. In focus on the tissue top, the water gap is 1.969 mm. **15 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm | ±3 points | +7.1 | 97.9-146.85 | 0.10 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm | ±3 points | +6.0 | 146.86-220.29 | 0.09 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm | ±3 points | +5.5 | 195.8-293.7 | 0.05 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.2 | 1000 | 0.05 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.03 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.4 | 1000 | 0.03 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.5 | 200 | 0.08 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.0 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.0 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.0 | 0 | 0.02 |  |
| **FAIL** | Fig. 6b Detector | ±3 points | +3.3 | 200 | 0.08 |  |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.3 | 200 | 0.32 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.6 | 0 | 0.39 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -10.3 | 0 | 0.21 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125 |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +1.0 | 0 | 0.12 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +0.9 | 293.72-734.3 | 0.08 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +1.3 | 195.8 | 0.11 |  |
| PASS | Fig. 6b OFA | ±3 points | +0.7 | 1000 | 0.09 |  |
| PASS | Fig. 6c Optimised | ±6 points | -1.5 | 0 | 0.24 | 0 Optimised (paper) |
| PASS | Fig. 6c No lenses | ±6 points | +4.2 | 400 | 0.10 | 4 No lenses |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -3.6 | 0-1000 | 0.35 | model 65.5 -> 59.1 %, fall 9.8 ± 0.3 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.5, range 2.7; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 6.6; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.4, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.4 l_s, falls 8.1; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.9, range 1.5; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 9.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.5 to 6.6; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.51; digitised 0.42 |

**Extra, not a verdict: with the coatings the paper states (coated) (#99).** Each place times the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.9–77.3 % at 0 µm, 77.2–77.6 % at 400 µm, 77.6–77.9 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is our reading.

Every check that changes, with the stated coatings and with one thing changed at a time. The window is **our assumption**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS | PASS → FAIL |
|---|---|---|---|
| No coatings (the verdict) | 15 |  |  |
| Stated coatings only | 7 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (-0.5) | none |
| + a bare window at every PMT (our assumption, not stated) | 8 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (-1.0) | Fig. 6c Optimised (-7.5) |
| Lens 1 at its vendor's theoretical curve, not the limit | 7 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+1.1); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (-0.5) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 7 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.2); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.7); Fig. 6b Detector (-0.6) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 15 | none | none |

| Fig. 6c, worst difference (points, ±6) | No coatings | Stated coatings only | + bare window (our assumption) |
|---|---|---|---|
| Optimised | -1.5 PASS | -3.1 PASS | -7.5 FAIL |
| Lens 2 only | +21.3 FAIL | +20.4 FAIL | +14.8 FAIL |
| HC125 | +27.6 FAIL | +27.6 FAIL | +21.7 FAIL |
| Lens 1 only | -10.3 FAIL | -10.6 FAIL | -12.1 FAIL |
| No lenses | +4.2 PASS | +4.2 PASS | +3.6 PASS |

New wrong pairs in the ordering check. Stated coatings only: none. + a bare window at every PMT (our assumption, not stated): none.

The checks with the stated coatings (those the coatings do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 6c Lens 2 only (coated) | ±6 points | +20.4 | 200 | 0.31 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (coated) | ±6 points | +27.6 | 0 | 0.39 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (coated) | ±6 points | -10.6 | 0 | 0.21 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations (coated) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125 |
| PASS | Fig. 5a OBA, l_s 50 µm (coated) | ±3 points | +1.6 | 97.9-146.85 | 0.08 |  |
| PASS | Fig. 5a OBA, l_s 75 µm (coated) | ±3 points | +1.2 | 146.86-220.29 | 0.07 |  |
| PASS | Fig. 5a OBA, l_s 100 µm (coated) | ±3 points | +1.1 | 195.8-293.7 | 0.04 |  |
| PASS | Fig. 6b OBA (coated) | ±3 points | +1.1 | 200 | 0.06 |  |
| PASS | Fig. 6b Dichroic (coated) | ±3 points | +1.0 | 0 | 0.01 |  |
| PASS | Fig. 6b Lens 1 (coated) | ±3 points | +0.9 | 0 | 0.01 |  |
| PASS | Fig. 6b Lens 2 (coated) | ±3 points | +1.8 | 0 | 0.01 |  |
| PASS | Fig. 6b Detector (coated) | ±3 points | -0.5 | 800 | 0.06 |  |
| PASS | Fig. 6c Optimised (coated) | ±6 points | -3.1 | 0 | 0.23 | 0 Optimised (paper) |
| PASS | Fig. 6c No lenses (coated) | ±6 points | +4.2 | 400 | 0.10 | 4 No lenses |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall (coated) | ±5 points of the digitised fall | -3.6 | 0-1000 | 0.35 | model 63.9 -> 57.6 %, fall 9.8 ± 0.3 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 5.2; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.4 l_s, falls 6.4; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.5 l_s, falls 7.4; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (coated) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.7 to 5.5; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (coated) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.51; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -2.3 | 0 | 0.09 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | +1.8 | 10 | 0.06 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.05 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.1 | 10 | 0.20 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -9.3 | 0 | 0.32 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -9.2 | 0 | 0.19 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -1.5 | 0.9 | yes |
| 1 Lens 2 only | Lens 2 only | +21.3 | 19.4 | **no** |
| 2 HC125 | HC125 | +27.6 | 18.9 | **no** |
| 3 Lens 1 only | Lens 1 only | -10.3 | 6.8 | **no** |
| 4 No lenses | No lenses | +4.2 | 2.8 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.3 | 19.4 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -10.9 | 7.8 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +4.2 | 2.8 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -2.3 | 1.2 | yes |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.1 | 18.9 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -10.6 | 7.0 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | +4.2 | 2.8 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +13.0 | 6.9 | **no** |
<!-- acceptance-full_patent_wd:end -->

## Quick run (in focus on the emitter)

<!-- acceptance-quick:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick.json` (quick run: 131072 photons a depth in 4 replicates, depths every 100 µm; RayCrafter 597dc85). Paper values are **digitised** (±1-2 points). In focus on the emitter at every depth: in focus on the tissue top (the direct light leaves the OBA collimated), then moved towards the sample by depth x n_water / n_tissue (assumed: the paper does not say; a microscope images the plane it excites). In focus on the tissue top, the water gap is 1.969 mm. **17 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm | ±3 points | +7.2 | 97.9-146.85 | 0.16 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm | ±3 points | +5.9 | 146.86-220.29 | 0.10 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm | ±3 points | +5.4 | 195.8-293.7 | 0.14 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.1 | 1000 | 0.07 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.03 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.3 | 1000 | 0.08 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.4 | 200 | 0.13 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.2 | 0 | 0.04 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | -8.5 | 0 | 0.35 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.1 | 200 | 0.44 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.4 | 0 | 0.47 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -8.0 | 0 | 0.45 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125; 600 µm: Optimised / Lens 2 only |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -12.7 | 0-1000 | 0.54 | model 58.5 -> 58.1 %, fall 0.7 ± 0.5 %; digitised 67 -> 58 %, fall 13.4 % |
| **FAIL** | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.5 to 7.8; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +2.5 | 0 | 0.16 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +1.9 | 293.72-734.3 | 0.20 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +2.5 | 195.8 | 0.24 |  |
| PASS | Fig. 6b OFA | ±3 points | +1.5 | 200 | 0.24 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.2 | 200 | 0.11 |  |
| PASS | Fig. 6c No lenses | ±6 points | -5.2 | 0 | 0.25 | 4 No lenses |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.6, range 2.6; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.9; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.6, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 8.3; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.9, range 1.7; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 9.4; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra, not a verdict: with the coatings the paper states (coated) (#99).** Each place times the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.6–77.1 % at 0 µm, 77.2–77.5 % at 400 µm, 77.6–77.8 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is our reading.

Every check that changes, with the stated coatings and with one thing changed at a time. The window is **our assumption**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS | PASS → FAIL |
|---|---|---|---|
| No coatings (the verdict) | 17 |  |  |
| Stated coatings only | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b detector parallel to the OBA | none |
| + a bare window at every PMT (our assumption, not stated) | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b detector parallel to the OBA | none |
| Lens 1 at its vendor's theoretical curve, not the limit | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.2); Fig. 6b Lens 2 (+2.0); Fig. 6b detector parallel to the OBA | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 9 | Fig. 5a OBA, l_s 50 µm (+1.6); Fig. 5a OBA, l_s 75 µm (+1.0); Fig. 5a OBA, l_s 100 µm (+1.0); Fig. 6b OBA (+1.0); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b detector parallel to the OBA | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 17 | Fig. 6b detector parallel to the OBA | Fig. 6b Detector (-4.6) |

| Fig. 6c, worst difference (points, ±6) | No coatings | Stated coatings only | + bare window (our assumption) |
|---|---|---|---|
| Optimised | -8.5 FAIL | -10.0 FAIL | -13.9 FAIL |
| Lens 2 only | +21.1 FAIL | +20.2 FAIL | +14.5 FAIL |
| HC125 | +27.4 FAIL | +27.4 FAIL | +21.5 FAIL |
| Lens 1 only | -8.0 FAIL | -8.3 FAIL | -10.0 FAIL |
| No lenses | -5.2 PASS | -5.2 PASS | -5.7 PASS |

New wrong pairs in the ordering check. Stated coatings only: none. + a bare window at every PMT (our assumption, not stated): none.

The checks with the stated coatings (those the coatings do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 6c Optimised (coated) | ±6 points | -10.0 | 0 | 0.34 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (coated) | ±6 points | +20.2 | 200 | 0.43 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (coated) | ±6 points | +27.4 | 0 | 0.47 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (coated) | ±6 points | -8.3 | 0 | 0.44 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations (coated) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125; 600 µm: Optimised / Lens 2 only |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall (coated) | ±5 points of the digitised fall | -12.7 | 0-1000 | 0.54 | model 57.0 -> 56.6 %, fall 0.7 ± 0.5 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA, l_s 50 µm (coated) | ±3 points | +1.6 | 97.9-146.85 | 0.13 |  |
| PASS | Fig. 5a OBA, l_s 75 µm (coated) | ±3 points | +1.1 | 146.86-220.29 | 0.08 |  |
| PASS | Fig. 5a OBA, l_s 100 µm (coated) | ±3 points | +1.1 | 195.8-293.7 | 0.11 |  |
| PASS | Fig. 6b OBA (coated) | ±3 points | +1.1 | 200 | 0.11 |  |
| PASS | Fig. 6b Dichroic (coated) | ±3 points | +1.2 | 0 | 0.03 |  |
| PASS | Fig. 6b Lens 1 (coated) | ±3 points | +1.0 | 0 | 0.04 |  |
| PASS | Fig. 6b Lens 2 (coated) | ±3 points | +1.9 | 0 | 0.04 |  |
| PASS | Fig. 6b Detector (coated) | ±3 points | -1.0 | 0 | 0.08 |  |
| PASS | Fig. 6c No lenses (coated) | ±6 points | -5.2 | 0 | 0.25 | 4 No lenses |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 5.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 6.5; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 7.4; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (coated) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.7 to 6.4; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (coated) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -4.2 | 0 | 0.29 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | -2.3 | 0 | 0.24 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.16 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.0 | 10 | 0.31 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -10.4 | 0 | 0.28 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -10.8 | 0 | 0.44 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -8.5 | 4.6 | **no** |
| 1 Lens 2 only | Lens 2 only | +21.1 | 18.4 | **no** |
| 2 HC125 | HC125 | +27.4 | 17.8 | **no** |
| 3 Lens 1 only | Lens 1 only | -8.0 | 4.9 | **no** |
| 4 No lenses | No lenses | -5.2 | 2.5 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.1 | 18.4 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -8.6 | 5.9 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | -5.2 | 2.5 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -9.5 | 5.5 | **no** |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +20.9 | 18.0 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -8.3 | 5.1 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | -5.2 | 2.5 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | -8.4 | 6.2 | **no** |
<!-- acceptance-quick:end -->

## Quick run: variant "patent WD behind coverslip"

<!-- acceptance-quick_patent_wd:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick_patent_wd.json` (quick_patent_wd run: 131072 photons a depth in 4 replicates, depths every 100 µm; RayCrafter 597dc85). Paper values are **digitised** (±1-2 points). Variant 'patent WD behind coverslip': the patent's 2.05 mm of water behind the coverslip at depth 0 (focus about 80 µm above the tissue top, which the paper's model may have had), then moved by depth x n_water / n_tissue. In focus on the tissue top, the water gap is 1.969 mm. **15 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 µm | ±3 points | +7.1 | 97.9-146.85 | 0.17 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm | ±3 points | +5.9 | 146.86-220.29 | 0.11 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm | ±3 points | +5.5 | 195.8-293.7 | 0.10 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.1 | 1000 | 0.06 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.4 | 1000 | 0.08 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.5 | 200 | 0.11 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.0 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.1 | 0 | 0.06 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.1 | 0 | 0.06 |  |
| **FAIL** | Fig. 6b Detector | ±3 points | +3.5 | 200 | 0.09 |  |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.4 | 200 | 0.36 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.4 | 0 | 0.40 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -10.3 | 0 | 0.42 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125 |
| PASS | Fig. 5a OFA, l_s 50 µm | ±3 points | +1.2 | 0 | 0.15 |  |
| PASS | Fig. 5a OFA, l_s 75 µm | ±3 points | +0.8 | 734.3 | 0.21 |  |
| PASS | Fig. 5a OFA, l_s 100 µm | ±3 points | +1.3 | 195.8 | 0.23 |  |
| PASS | Fig. 6b OFA | ±3 points | +0.5 | 1000 | 0.23 |  |
| PASS | Fig. 6c Optimised | ±6 points | -1.4 | 0 | 0.50 | 0 Optimised (paper) |
| PASS | Fig. 6c No lenses | ±6 points | +4.2 | 400 | 0.28 | 4 No lenses |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -3.5 | 0-1000 | 0.45 | model 65.6 -> 59.1 %, fall 10.0 ± 0.5 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.4, range 2.7; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.4, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.7 l_s, falls 7.9; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.8, range 1.6; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 9.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.5 to 6.5; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**Extra, not a verdict: with the coatings the paper states (coated) (#99).** Each place times the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.9–77.3 % at 0 µm, 77.2–77.6 % at 400 µm, 77.6–77.9 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is our reading.

Every check that changes, with the stated coatings and with one thing changed at a time. The window is **our assumption**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS | PASS → FAIL |
|---|---|---|---|
| No coatings (the verdict) | 15 |  |  |
| Stated coatings only | 7 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (-0.5) | none |
| + a bare window at every PMT (our assumption, not stated) | 8 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (-1.0) | Fig. 6c Optimised (-7.4) |
| Lens 1 at its vendor's theoretical curve, not the limit | 7 | Fig. 5a OBA, l_s 50 µm (+1.5); Fig. 5a OBA, l_s 75 µm (+1.1); Fig. 5a OBA, l_s 100 µm (+1.1); Fig. 6b OBA (+1.1); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.1); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (-0.5) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 7 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+1.0); Fig. 5a OBA, l_s 100 µm (+1.0); Fig. 6b OBA (+1.0); Fig. 6b Dichroic (+1.0); Fig. 6b Lens 1 (+0.9); Fig. 6b Lens 2 (+1.7); Fig. 6b Detector (-0.6) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 15 | none | none |

| Fig. 6c, worst difference (points, ±6) | No coatings | Stated coatings only | + bare window (our assumption) |
|---|---|---|---|
| Optimised | -1.4 PASS | -3.0 PASS | -7.4 FAIL |
| Lens 2 only | +21.4 FAIL | +20.4 FAIL | +14.7 FAIL |
| HC125 | +27.4 FAIL | +27.4 FAIL | +21.5 FAIL |
| Lens 1 only | -10.3 FAIL | -10.6 FAIL | -12.1 FAIL |
| No lenses | +4.2 PASS | +4.2 PASS | +3.6 PASS |

New wrong pairs in the ordering check. Stated coatings only: Optimised / Lens 2 only at 600 µm. + a bare window at every PMT (our assumption, not stated): Optimised / Lens 2 only at 600 µm.

The checks with the stated coatings (those the coatings do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 6c Lens 2 only (coated) | ±6 points | +20.4 | 200 | 0.35 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (coated) | ±6 points | +27.4 | 0 | 0.40 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (coated) | ±6 points | -10.6 | 0 | 0.41 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations (coated) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125; 400 µm: Optimised / Lens 2 only, Optimised / HC125; 600 µm: Optimised / Lens 2 only |
| PASS | Fig. 5a OBA, l_s 50 µm (coated) | ±3 points | +1.5 | 97.9-146.85 | 0.14 |  |
| PASS | Fig. 5a OBA, l_s 75 µm (coated) | ±3 points | +1.1 | 146.86-220.29 | 0.08 |  |
| PASS | Fig. 5a OBA, l_s 100 µm (coated) | ±3 points | +1.1 | 195.8-293.7 | 0.08 |  |
| PASS | Fig. 6b OBA (coated) | ±3 points | +1.1 | 200 | 0.09 |  |
| PASS | Fig. 6b Dichroic (coated) | ±3 points | +1.1 | 0 | 0.05 |  |
| PASS | Fig. 6b Lens 1 (coated) | ±3 points | +1.0 | 0 | 0.05 |  |
| PASS | Fig. 6b Lens 2 (coated) | ±3 points | +1.8 | 0 | 0.05 |  |
| PASS | Fig. 6b Detector (coated) | ±3 points | -0.5 | 800 | 0.07 |  |
| PASS | Fig. 6c Optimised (coated) | ±6 points | -3.0 | 0 | 0.49 | 0 Optimised (paper) |
| PASS | Fig. 6c No lenses (coated) | ±6 points | +4.2 | 400 | 0.28 | 4 No lenses |
| PASS | Optimised relative fall over 0-1000 µm matches the digitised fall (coated) | ±5 points of the digitised fall | -3.5 | 0-1000 | 0.45 | model 64.0 -> 57.6 %, fall 10.0 ± 0.5 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 5.1; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.7 l_s, falls 6.2; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 7.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA (coated) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 3.7 to 5.4; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (coated) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -2.6 | 0 | 0.23 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | +1.8 | 10 | 0.26 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.14 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.0 | 10 | 0.31 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | -9.4 | 0 | 0.51 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | -9.7 | 0 | 0.40 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -1.4 | 0.8 | yes |
| 1 Lens 2 only | Lens 2 only | +21.4 | 19.3 | **no** |
| 2 HC125 | HC125 | +27.4 | 18.9 | **no** |
| 3 Lens 1 only | Lens 1 only | -10.3 | 6.8 | **no** |
| 4 No lenses | No lenses | +4.2 | 2.7 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.4 | 19.3 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -10.9 | 7.8 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +4.2 | 2.7 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -2.2 | 1.1 | yes |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.2 | 18.9 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -10.6 | 7.0 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | +4.2 | 2.8 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +12.8 | 6.9 | **no** |
<!-- acceptance-quick_patent_wd:end -->

## Sensitivity: no refocusing, in focus on the tissue top (quick)

<!-- acceptance-quick_fixed_focus:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick_fixed_focus.json` (quick_fixed_focus run: 131072 photons a depth in 4 replicates, depths every 100 µm; RayCrafter 597dc85). Paper values are **digitised** (±1-2 points). Sensitivity: in focus on the tissue top at every depth (no refocusing). In focus on the tissue top, the water gap is 1.969 mm. **26 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OFA, l_s 50 µm | ±3 points | -4.7 | 195.8-489.5 | 0.20 |  |
| **FAIL** | Fig. 5a OBA, l_s 50 µm | ±3 points | +6.9 | 97.9-146.85 | 0.16 |  |
| **FAIL** | Fig. 5a OFA, l_s 75 µm | ±3 points | -7.2 | 293.72-734.3 | 0.21 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 µm | ±3 points | +5.3 | 146.86-220.29 | 0.09 |  |
| **FAIL** | Fig. 5a OFA, l_s 100 µm | ±3 points | -8.1 | 391.6-979 | 0.18 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 µm | ±3 points | +4.9 | 0 | 0.07 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 50 µm | ±3 points | +12.2 | 1000 | 0.08 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 75 µm | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 µm, l_s 100 µm | ±3 points | +7.3 | 1000 | 0.05 |  |
| **FAIL** | Fig. 6b OFA | ±3 points | -7.3 | 1000 | 0.15 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +4.9 | 0 | 0.08 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.2 | 0 | 0.04 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.2 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Detector | ±3 points | +5.6 | 200 | 0.07 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +15.8 | 400 | 0.58 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +20.9 | 200 | 0.48 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +27.4 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -12.9 | 400 | 0.38 | 3 Lens 1 only |
| **FAIL** | Fig. 6c No lenses | ±6 points | +22.7 | 200 | 0.32 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Lens 1 only / No lenses; 400 µm: Lens 1 only / No lenses |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall | ±5 points of the digitised fall | -31.7 | 0-1000 | 0.70 | model 58.5 -> 69.2 %, fall -18.3 ± 0.7 %; digitised 67 -> 58 %, fall 13.4 % |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.8, range 3.5; digitised rise +7.0, range 1.5 |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +2.4, range 5.4; digitised rise +4.0, range 1.0 |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | rise >= 1, plateau range <= 3 points |  |  |  | model rise +1.3, range 7.0; digitised rise +2.0, range 1.5 |
| **FAIL** | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.8 to 7.8; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.3; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 8.0; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.0 l_s, falls 9.1; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.48; digitised 0.42 |

**Extra, not a verdict: with the coatings the paper states (coated) (#99).** Each place times the transmission up to it: MgF₂ on the objective, the vendors' limits for Lens 1 and Lens 2; central ray, normal incidence. Nothing is taken for what the paper does not state: the dichroic, and any window in front of the photocathode. RayCrafter's transmission of the MgF₂-coated objective is **78.8 %** at normal incidence (45.2 % uncoated). At the real angles the collected light passes less: 76.6–77.1 % at 0 µm, 77.8–78.0 % at 400 µm, 78.0–78.1 % at 1000 µm (the range is how s and p mix from face to face); the worst ray 72 % (raycrafter#540 will do this per ray). Evident's curve for the real objective: 78.9 ± 1 %. With MgF₂ on the objective's outer faces only it would pass 47.6 %; that every air–glass face is coated is our reading.

Every check that changes, with the stated coatings and with one thing changed at a time. The window is **our assumption**: bare fused silica, passing 93.1 %, at every PMT. The HC125's is not modelled, so it is given the H7422 window's value.

| Losses in | Failing of 30 | FAIL → PASS | PASS → FAIL |
|---|---|---|---|
| No coatings (the verdict) | 26 |  |  |
| Stated coatings only | 18 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.9); Fig. 6b OBA (-1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (+1.9) | none |
| + a bare window at every PMT (our assumption, not stated) | 18 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.9); Fig. 6b OBA (-1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.9); Fig. 6b Detector (-1.6) | none |
| Lens 1 at its vendor's theoretical curve, not the limit | 18 | Fig. 5a OBA, l_s 50 µm (+1.4); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.9); Fig. 6b OBA (-1.1); Fig. 6b Dichroic (+1.2); Fig. 6b Lens 1 (+1.2); Fig. 6b Lens 2 (+2.0); Fig. 6b Detector (+2.0) | none |
| MgF₂ a quarter wave thick at 550 nm, not 520 nm | 18 | Fig. 5a OBA, l_s 50 µm (+1.3); Fig. 5a OBA, l_s 75 µm (+0.9); Fig. 5a OBA, l_s 100 µm (+0.8); Fig. 6b OBA (-1.2); Fig. 6b Dichroic (+1.1); Fig. 6b Lens 1 (+1.0); Fig. 6b Lens 2 (+1.8); Fig. 6b Detector (+1.8) | none |
| MgF₂ on the objective's outer faces only (the front one is in water, so on one face) | 25 | Fig. 6b detector parallel to the OBA | none |

| Fig. 6c, worst difference (points, ±6) | No coatings | Stated coatings only | + bare window (our assumption) |
|---|---|---|---|
| Optimised | +15.8 FAIL | +13.7 FAIL | -13.9 FAIL |
| Lens 2 only | +20.9 FAIL | +19.9 FAIL | +14.3 FAIL |
| HC125 | +27.4 FAIL | +27.4 FAIL | +21.5 FAIL |
| Lens 1 only | -12.9 FAIL | -13.1 FAIL | -14.3 FAIL |
| No lenses | +22.7 FAIL | +22.7 FAIL | +20.5 FAIL |

New wrong pairs in the ordering check. Stated coatings only: none. + a bare window at every PMT (our assumption, not stated): none.

The checks with the stated coatings (those the coatings do not touch are left out):

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 6c Optimised (coated) | ±6 points | +13.7 | 400 | 0.56 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only (coated) | ±6 points | +19.9 | 200 | 0.48 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 (coated) | ±6 points | +27.4 | 0 | 0.41 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only (coated) | ±6 points | -13.1 | 400 | 0.37 | 3 Lens 1 only |
| **FAIL** | Fig. 6c No lenses (coated) | ±6 points | +22.7 | 200 | 0.32 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations (coated) | same order (paper gaps < 4 points tied) |  |  |  | 0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Lens 1 only / No lenses; 400 µm: Lens 1 only / No lenses |
| **FAIL** | Optimised relative fall over 0-1000 µm matches the digitised fall (coated) | ±5 points of the digitised fall | -31.7 | 0-1000 | 0.70 | model 57.0 -> 67.5 %, fall -18.3 ± 0.7 %; digitised 67 -> 58 %, fall 13.4 % |
| **FAIL** | Fig. 6b detector parallel to the OBA (coated) | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.5 to 6.4; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OBA, l_s 50 µm (coated) | ±3 points | +1.4 | 97.9-146.85 | 0.12 |  |
| PASS | Fig. 5a OBA, l_s 75 µm (coated) | ±3 points | +0.9 | 0 | 0.07 |  |
| PASS | Fig. 5a OBA, l_s 100 µm (coated) | ±3 points | +0.9 | 0 | 0.05 |  |
| PASS | Fig. 6b OBA (coated) | ±3 points | -1.1 | 600 | 0.06 |  |
| PASS | Fig. 6b Dichroic (coated) | ±3 points | +1.2 | 0 | 0.03 |  |
| PASS | Fig. 6b Lens 1 (coated) | ±3 points | +1.0 | 0 | 0.04 |  |
| PASS | Fig. 6b Lens 2 (coated) | ±3 points | +1.9 | 0 | 0.04 |  |
| PASS | Fig. 6b Detector (coated) | ±3 points | +1.9 | 200 | 0.06 |  |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 5.0; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 6.3; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm (coated) | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.0 l_s, falls 7.2; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 µm (coated) | 1000 µm / 0 µm in 0.35-0.65 |  |  |  | model 0.48; digitised 0.42 |

**Extra:** every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5b z 0 µm, l_s 50 µm, every point | ±3 points | -4.2 | 0 | 0.29 |  |
| PASS | Fig. 5b z 0 µm, l_s 75 µm, every point | ±3 points | -2.3 | 0 | 0.24 |  |
| PASS | Fig. 5b z 0 µm, l_s 100 µm, every point | ±3 points | +1.8 | 10 | 0.16 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 50 µm, every point | ±3 points | +12.0 | 10 | 0.47 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 75 µm, every point | ±3 points | +9.3 | 10 | 0.49 |  |
| **FAIL** | Fig. 5b z 1000 µm, l_s 100 µm, every point | ±3 points | +7.2 | 10 | 0.41 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +15.8 | 13.0 | **no** |
| 1 Lens 2 only | Lens 2 only | +20.9 | 18.5 | **no** |
| 2 HC125 | HC125 | +27.4 | 18.3 | **no** |
| 3 Lens 1 only | Lens 1 only | -12.9 | 10.9 | **no** |
| 4 No lenses | No lenses | +22.7 | 12.9 | **no** |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +20.9 | 18.5 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -14.0 | 12.1 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +22.7 | 12.9 | **no** |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | +15.0 | 12.2 | **no** |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +20.7 | 18.2 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -13.0 | 11.0 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | +22.7 | 12.9 | **no** |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +14.8 | 8.4 | **no** |
<!-- acceptance-quick_fixed_focus:end -->
