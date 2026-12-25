# Figs 6b and 6c with the light through the objective's lens rims (#123)

Rob decided on 2026-12-25 that the site and the cause table stay as they are and that RayCrafter will not model this light.

**With clear glass rims on the objective's lenses, 6 checks that fail on the imaging path pass:** Fig. 5b Ø38 at 1000 µm, l_s 50 µm; Fig. 5b Ø38 at 1000 µm, l_s 75 µm; Fig. 5b Ø38 at 1000 µm, l_s 100 µm; Fig. 6c Optimised; Fig. 6c Lens 1 only; Optimised relative fall over 0-1000 µm matches the digitised fall. **With black rims these pass:** none.

**What it does not show.** The clear rims are this project's choice; the paper does not say how its rims were treated, and a real objective probably does not pass this light. This is not a verdict: `acceptance.py` and `findings.json` are unchanged.

Against it, and weak points:

- **Fig. 6b moves away from the paper.** Mean distance over the six depths: back aperture 0.6 points on the imaging path, 1.7 with clear rims; detector 0.8 points on the imaging path, 1.1 with clear rims.
- **Fig. 5b gets worse in the two narrower circles** (1000 µm, l_s 100): Ø17.1 from -10.4 to -16.7 points, Ø23 from -0.5 to -9.5. Rim variants that meet all of Fig. 5b and all of Fig. 6c: none.
- **Lens 1 only is weak evidence:** on the imaging path it misses its tolerance by only 0.55 points.
- **The worst cases are at different depths.** Optimised: imaging path +8.7 at 1000 µm, mean distance 6.6; clear rims +1.6 at 200 µm, mean distance 1.0. Lens 1 only: imaging path +6.6 at 1000 µm, mean distance 2.6; clear rims -3.1 at 0 µm, mean distance 1.7 (points).
- **It needs the square photocathode.** With the round Ø5 mm one and clear rims, Optimised (-12.3 points) and Lens 1 only (-9.0) fail.
- **The coating factors are an assumption for rim light:** they are the imaging path's, at normal incidence.
- **Still failing with clear rims:** Fig. 6c Lens 2 only; Fig. 6c HC125; Fig. 6c ordering of the five configurations.
- **Passing on the imaging path but failing in any rim variant:** none, of the 22 checks (of 30) that Zemax's rays can evaluate.

**Why Fig. 6c moves.** The fall in detector / back aperture is entirely the larger back-aperture light, partly cancelled by the rim light that does reach the detector. For Optimised at 1000 µm (no coating factors): 68.4 % on the imaging path, 55.2 % if only the back aperture's light grew, 59.0 % with the rim light at the detector too.

Written by `uv run z3-rim-light` from Zemax's saved rays (set `full`, l_s 97.9 µm, one seed, 500 000 rays a run, no Fresnel loss). The checks, tolerances, digitised values and coating factors are `reproduction/acceptance.py`'s. The imaging path gives the committed Z3 ray counts at every place of all 30 runs, or the script stops.

## Every check that can be evaluated

Square photocathode (HC125: its own Ø21), with the coating factors. Worst difference from the digitised paper in points, ± binomial standard error. The rim variants are #100's (`z3_fig5b.RIM_VARIANTS`); a ray must pass every opening behind the back aperture.

| Check | RayCrafter (verdict) | Imaging path | Black rims | No annuli | No L8 rear annulus | Barrel | Clear rims (all) |
|---|---|---|---|---|---|---|---|
| Fig. 5b Ø38 at 1000 µm, l_s 50 µm | **FAIL** +12.2 ± 0.04 | **FAIL** +12.2 ± 0.04 | **FAIL** +11.9 ± 0.05 | **FAIL** +10.4 ± 0.07 | **FAIL** +8.3 ± 0.08 | PASS +2.4 ± 0.12 | PASS +1.9 ± 0.12 |
| Fig. 5b Ø38 at 1000 µm, l_s 75 µm | **FAIL** +9.3 ± 0.04 | **FAIL** +9.3 ± 0.04 | **FAIL** +9.0 ± 0.04 | **FAIL** +7.9 ± 0.06 | **FAIL** +6.1 ± 0.08 | PASS +1.0 ± 0.11 | PASS +0.4 ± 0.11 |
| Fig. 5b Ø38 at 1000 µm, l_s 100 µm | **FAIL** +7.4 ± 0.03 | **FAIL** +7.4 ± 0.03 | **FAIL** +7.1 ± 0.04 | **FAIL** +6.3 ± 0.05 | **FAIL** +4.9 ± 0.07 | PASS +0.4 ± 0.10 | PASS -0.1 ± 0.11 |
| Fig. 6c Optimised | **FAIL** +8.4 ± 0.29 | **FAIL** +8.7 ± 0.19 | **FAIL** +8.4 ± 0.19 | **FAIL** +7.1 ± 0.19 | PASS +3.8 ± 0.19 | PASS +1.9 ± 0.19 | PASS +1.6 ± 0.18 |
| Fig. 6c Lens 2 only | **FAIL** +20.4 ± 0.20 | **FAIL** +21.4 ± 0.21 | **FAIL** +21.4 ± 0.21 | **FAIL** +21.0 ± 0.20 | **FAIL** +19.7 ± 0.19 | **FAIL** +17.7 ± 0.18 | **FAIL** +17.6 ± 0.18 |
| Fig. 6c HC125 | **FAIL** +27.5 ± 0.41 | **FAIL** +29.5 ± 0.20 | **FAIL** +29.5 ± 0.20 | **FAIL** +29.1 ± 0.19 | **FAIL** +27.7 ± 0.18 | **FAIL** +25.8 ± 0.17 | **FAIL** +25.6 ± 0.17 |
| Fig. 6c Lens 1 only | **FAIL** +6.5 ± 0.25 | **FAIL** +6.6 ± 0.19 | **FAIL** +6.4 ± 0.19 | PASS +5.3 ± 0.19 | PASS -2.3 ± 0.17 | PASS -3.0 ± 0.16 | PASS -3.1 ± 0.16 |
| Fig. 6c ordering of the five configurations | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| Optimised relative fall over 0-1000 µm matches the digitised fall | **FAIL** -6.7 ± 0.41 | **FAIL** -7.0 ± 0.33 | **FAIL** -6.7 ± 0.33 | **FAIL** -5.2 ± 0.33 | PASS -0.1 ± 0.32 | PASS +2.0 ± 0.32 | PASS +2.6 ± 0.32 |
| Fig. 5a OFA, l_s 100 µm | PASS +2.5 ± 0.09 | PASS +2.2 ± 0.06 | PASS +2.2 ± 0.06 | PASS +2.2 ± 0.06 | PASS +2.2 ± 0.06 | PASS +2.2 ± 0.06 | PASS +2.2 ± 0.06 |
| Fig. 5a OBA, l_s 100 µm | PASS +1.1 ± 0.05 | PASS +1.2 ± 0.05 | PASS +1.2 ± 0.05 | PASS +1.3 ± 0.05 | PASS +1.8 ± 0.05 | PASS +2.2 ± 0.05 | PASS +2.2 ± 0.05 |
| Fig. 6b OFA | PASS +1.5 ± 0.08 | PASS +1.5 ± 0.06 | PASS +1.5 ± 0.06 | PASS +1.5 ± 0.06 | PASS +1.5 ± 0.06 | PASS +1.5 ± 0.06 | PASS +1.5 ± 0.06 |
| Fig. 6b OBA | PASS +1.1 ± 0.06 | PASS +1.2 ± 0.05 | PASS +1.2 ± 0.05 | PASS +1.3 ± 0.05 | PASS +1.8 ± 0.05 | PASS +2.2 ± 0.05 | PASS +2.2 ± 0.05 |
| Fig. 6b Dichroic | PASS +1.1 ± 0.02 | PASS +0.7 ± 0.04 | PASS +0.7 ± 0.04 | PASS +0.8 ± 0.04 | PASS +1.2 ± 0.04 | PASS +1.2 ± 0.04 | PASS +1.3 ± 0.04 |
| Fig. 6b Lens 1 | PASS +1.0 ± 0.02 | PASS +0.6 ± 0.04 | PASS +0.6 ± 0.04 | PASS +0.7 ± 0.04 | PASS +1.1 ± 0.04 | PASS +1.2 ± 0.04 | PASS +1.2 ± 0.04 |
| Fig. 6b Lens 2 | PASS +1.8 ± 0.02 | PASS +1.5 ± 0.04 | PASS +1.5 ± 0.04 | PASS +1.5 ± 0.04 | PASS +1.8 ± 0.04 | PASS +1.7 ± 0.04 | PASS +1.8 ± 0.04 |
| Fig. 6b Detector | PASS +1.3 ± 0.05 | PASS +1.4 ± 0.04 | PASS +1.4 ± 0.04 | PASS +1.4 ± 0.04 | PASS +1.5 ± 0.04 | PASS +1.5 ± 0.04 | PASS +1.5 ± 0.04 |
| Fig. 6c No lenses | PASS +3.4 ± 0.08 | PASS +3.4 ± 0.09 | PASS +3.4 ± 0.09 | PASS +3.3 ± 0.09 | PASS -3.3 ± 0.09 | PASS -3.5 ± 0.09 | PASS -3.6 ± 0.09 |
| Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 µm | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6b detector parallel to the OBA | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| Fig. 6c Lens 2 only roughly halves over 0-1000 µm | PASS | PASS | PASS | PASS | PASS | PASS | PASS |

Not evaluable (8), as Zemax has l_s 50 and 75 µm at 0 and 1000 µm only: Fig. 5a OFA, l_s 50 µm; Fig. 5a OBA, l_s 50 µm; Fig. 5a OFA, l_s 75 µm; Fig. 5a OBA, l_s 75 µm; Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 µm; Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 µm; Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 µm; Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 µm.

At the surface alone, Fig. 5a's OBA with clear rims differs from the paper by +1.1 at l_s 50 and +1.2 at l_s 75 points; at its other depths it is not known.

Zemax's six depths are coarser than the verdict's 25 µm. Checks whose outcome that alone changes in RayCrafter's own results: none.

## Where the change comes from

Percent of the emitted light, and detector / back aperture (OBA) in percent, no coating factors. In "if only the OBA grew" no rim light reaches the detector. "Any route" also counts light that misses an opening behind the OBA (the scene has no mounts there).

| Layout | Depth (µm) | OBA, imaging | OBA, clear rims | Detector, imaging | Detector, clear rims | Detector / OBA, imaging | Detector / OBA, clear rims | Ratio if only the OBA grew | Ratio, any route behind the OBA |
|---|---|---|---|---|---|---|---|---|---|
| optimised | 0 | 18.32 ± 0.05 | 19.18 ± 0.06 | 13.39 ± 0.05 | 13.47 ± 0.05 | 73.07 ± 0.15 | 70.22 ± 0.15 | 69.80 | 70.23 |
| optimised | 1000 | 10.90 ± 0.04 | 13.50 ± 0.05 | 7.46 ± 0.04 | 7.96 ± 0.04 | 68.40 ± 0.20 | 58.98 ± 0.19 | 55.22 | 59.09 |
| lens_2_only | 0 | 18.32 ± 0.05 | 19.18 ± 0.06 | 16.39 ± 0.05 | 16.42 ± 0.05 | 89.47 ± 0.10 | 85.57 ± 0.11 | 85.46 | 85.58 |
| lens_2_only | 1000 | 10.90 ± 0.04 | 13.50 ± 0.05 | 4.81 ± 0.03 | 4.95 ± 0.03 | 44.17 ± 0.21 | 36.68 ± 0.19 | 35.66 | 36.75 |
| hc125 | 0 | 18.32 ± 0.05 | 19.18 ± 0.06 | 16.03 ± 0.05 | 16.05 ± 0.05 | 87.49 ± 0.11 | 83.64 ± 0.12 | 83.57 | 83.64 |
| hc125 | 1000 | 10.90 ± 0.04 | 13.50 ± 0.05 | 3.49 ± 0.03 | 3.56 ± 0.03 | 31.98 ± 0.20 | 26.40 ± 0.17 | 25.82 | 26.40 |
| lens_1_only | 0 | 18.32 ± 0.05 | 19.18 ± 0.06 | 5.63 ± 0.03 | 5.63 ± 0.03 | 30.71 ± 0.15 | 29.34 ± 0.15 | 29.33 | 29.38 |
| lens_1_only | 1000 | 10.92 ± 0.04 | 13.52 ± 0.05 | 3.27 ± 0.03 | 3.27 ± 0.03 | 29.96 ± 0.20 | 24.21 ± 0.16 | 24.20 | 24.46 |
| no_lenses | 0 | 18.33 ± 0.05 | 19.19 ± 0.06 | 1.62 ± 0.02 | 1.62 ± 0.02 | 8.83 ± 0.09 | 8.44 ± 0.09 | 8.44 | 8.44 |
| no_lenses | 1000 | 10.90 ± 0.04 | 13.50 ± 0.05 | 0.32 ± 0.01 | 0.32 ± 0.01 | 2.89 ± 0.07 | 2.38 ± 0.06 | 2.34 | 2.38 |

Against the paper's **digitised** Fig. 6b (±1-2 points), with the coating factors (Optimised, percent of the emitted light):

| Depth (µm) | OBA, paper | OBA, imaging | OBA, clear rims | Detector, paper | Detector, imaging | Detector, clear rims |
|---|---|---|---|---|---|---|
| 0 | 14 | 14.44 | 15.12 | 9.5 | 10.29 | 10.35 |
| 200 | 15 | 16.18 | 17.25 | 10.5 | 11.85 | 12.01 |
| 400 | 14 | 14.79 | 16.21 | 10 | 10.96 | 11.22 |
| 600 | 13 | 12.65 | 14.36 | 8.5 | 9.15 | 9.49 |
| 800 | 11 | 10.54 | 12.46 | 7 | 7.37 | 7.74 |
| 1000 | 9 | 8.59 | 10.64 | 5 | 5.73 | 6.12 |

Fig. 6c minus the paper, in points, with the coating factors:

| Layout | Rims | 0 µm | 200 µm | 400 µm | 600 µm | 800 µm | 1000 µm | Mean distance |
|---|---|---|---|---|---|---|---|---|
| Optimised | Imaging path | +4.3 | +5.3 | +6.1 | +7.3 | +8.0 | +8.7 | 6.6 |
| Optimised | Clear rims (all) | +1.5 | +1.6 | +1.2 | +1.1 | +0.1 | -0.5 | 1.0 |
| Lens 2 only | Imaging path | +21.4 | +21.0 | +19.4 | +18.5 | +15.8 | +15.6 | 18.6 |
| Lens 2 only | Clear rims (all) | +17.6 | +16.2 | +13.5 | +11.7 | +8.6 | +8.3 | 12.6 |
| HC125 | Imaging path | +29.5 | +22.6 | +18.8 | +15.0 | +8.1 | +7.0 | 16.8 |
| HC125 | Clear rims (all) | +25.6 | +17.8 | +13.2 | +9.1 | +2.2 | +1.4 | 11.6 |
| Lens 1 only | Imaging path | -1.7 | -0.4 | +0.1 | +2.4 | +4.3 | +6.6 | 2.6 |
| Lens 1 only | Clear rims (all) | -3.1 | -2.2 | -2.5 | -1.2 | -0.4 | +0.9 | 1.7 |
| No lenses | Imaging path | -3.2 | +1.5 | +3.4 | +3.1 | +2.2 | +1.9 | 2.5 |
| No lenses | Clear rims (all) | -3.6 | +0.9 | +2.7 | +2.4 | +1.6 | +1.4 | 2.1 |

How much of the clear rims' light is needed, scaled together at every place, depth and layout (steps of 1 %):

| Check | Smallest share that passes | Passes at every larger share |
|---|---|---|
| Fig. 6c Optimised | 26 % | yes |
| Fig. 6c Lens 1 only | 9 % | yes |
| Optimised relative fall over 0-1000 µm matches the digitised fall | 18 % | yes |

## Can one treatment of the rims fit both figures?

Fig. 5b columns: Zemax minus the paper at 1000 µm, l_s 100, in points of the back aperture's light. The count is over three apertures, two depths and three l_s.

| Rims | Fig. 5b Ø17.1 | Fig. 5b Ø23 | Fig. 5b Ø38 | Fig. 5b points within ±3 | Fig. 6c checks passed |
|---|---|---|---|---|---|
| Clear rims (all) | -16.7 | -9.5 | -0.1 | 8 of 18 | 4 of 7 |
| Barrel | -16.3 | -8.9 | +0.4 | 8 of 18 | 4 of 7 |
| No L8 rear annulus | -14.0 | -5.6 | +4.9 | 7 of 18 | 4 of 7 |
| No annuli | -11.6 | -2.3 | +6.3 | 11 of 18 | 2 of 7 |
| Black rims | -10.6 | -0.9 | +7.1 | 11 of 18 | 1 of 7 |
| Imaging path | -10.4 | -0.5 | +7.4 | 11 of 18 | 1 of 7 |

The count here has three circles; `../fig5b/lengths.md`'s main table has a fourth, at 18°: clear rims 8 of 18 here, 13 of 24 there; imaging path 11 of 18 here, 14 of 24 there.

## Which light it is

Share (percent) of the off-path light inside the back aperture by the element where the ray first leaves the imaging path. The objective is the same in every layout.

| Layout | Depth (µm) | L1 | L2 | L3 | L4 | L5 | L6 | L7 | L8 | L9 | Rays reaching the detector | Others stop mostly at (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| optimised | 0 | 2 | 1 | 0 | 13 | 11 | 12 | 4 | 55 | 2 | 404 of 4300 | Dichroic 1 clear aperture 63, Lens 2 21, Lens 1 9 |
| optimised | 1000 | 2 | 2 | 0 | 29 | 15 | 19 | 6 | 26 | 1 | 2535 of 13006 | Dichroic 1 clear aperture 49, Lens 2 20, Lens 1 17 |
| lens_2_only | 0 | 2 | 1 | 0 | 13 | 11 | 12 | 4 | 55 | 2 | 109 of 4300 | Dichroic 1 clear aperture 58, Lens 2 41, H7422 bore stop 0 |
| lens_2_only | 1000 | 2 | 2 | 0 | 29 | 15 | 19 | 6 | 26 | 1 | 693 of 13006 | Lens 2 58, Dichroic 1 clear aperture 42, H7422 bore stop 0 |
| hc125 | 0 | 2 | 1 | 0 | 13 | 11 | 12 | 4 | 55 | 2 | 66 of 4300 | Dichroic 1 clear aperture 74, detector 26 |
| hc125 | 1000 | 2 | 2 | 0 | 29 | 15 | 19 | 6 | 26 | 1 | 393 of 13006 | Dichroic 1 clear aperture 67, detector 33 |
| lens_1_only | 0 | 2 | 1 | 0 | 13 | 11 | 12 | 4 | 55 | 2 | 4 of 4310 | Dichroic 1 clear aperture 57, H7422 window 35, Lens 1 8 |
| lens_1_only | 1000 | 2 | 2 | 0 | 28 | 16 | 19 | 6 | 26 | 1 | 13 of 13001 | H7422 window 46, Dichroic 1 clear aperture 40, Lens 1 13 |
| no_lenses | 0 | 2 | 1 | 0 | 13 | 11 | 12 | 4 | 55 | 2 | 5 of 4293 | Dichroic 1 clear aperture 57, H7422 window 43, detector 0 |
| no_lenses | 1000 | 2 | 2 | 0 | 29 | 15 | 19 | 6 | 26 | 1 | 27 of 13006 | H7422 window 60, Dichroic 1 clear aperture 40, H7422 bore stop 0 |

For Optimised at 1000 µm, 73 % of it first meets a flat annulus, 24 % is first totally reflected at a polished lens cylinder and 3 % first travels beside a lens (at the detector: 58, 42 and 0.2 %). So a barrel removes almost none of it, and black rims nearly all. Its median angle at the back aperture is 14°, against 3° on the imaging path.

Black rims are not quite the imaging path: rays that pass beside an element and touch no rim stay (229 rays there, which raise the back aperture's light from 10.90 to 10.94 % of the emitted light). Black rims and a barrel together leave the imaging path and at most 1 other ray in a run (in 5 of 30 runs).

**Would a real objective pass this light?** Probably not; this is inference, as the patent gives no mounts.

- The rear annulus of L8 faces L9's across 0.05 mm of air in our model (Ø13.0 to Ø16.1), where a mounted pair would need a seat or spacer. That covers only the light that first leaves there: 26 % of the off-path light at 1000 µm, 53 % at 0 µm, and 0.04 % of what reaches the detector from 1000 µm.
- Closing that annulus alone removes these passes: Fig. 5b Ø38 at 1000 µm, l_s 50 µm; Fig. 5b Ø38 at 1000 µm, l_s 75 µm; Fig. 5b Ø38 at 1000 µm, l_s 100 µm. These stay: Fig. 6c Optimised; Fig. 6c Lens 1 only; Optimised relative fall over 0-1000 µm matches the digitised fall.
- For the rest (69 % at 1000 µm first leaves at L4 to L7) there is only the general point that lens edges are normally ground or blackened and seated in mounts.

## Sensitivities

Only the checks whose outcome differs from the main table's.

| Sensitivity | Check | Imaging path | Clear rims (all) |
|---|---|---|---|
| Ø5 mm disc photocathode, coated | Fig. 6c Optimised | **FAIL** -10.1 ± 0.21 | **FAIL** -12.3 ± 0.19 |
| Ø5 mm disc photocathode, coated | Fig. 6c Lens 1 only | **FAIL** -7.9 ± 0.18 | **FAIL** -9.0 ± 0.15 |
| Square, no coating factors | Fig. 5a OBA, l_s 100 µm | **FAIL** +5.5 ± 0.06 | **FAIL** +6.9 ± 0.06 |
| Square, no coating factors | Fig. 6b OBA | **FAIL** +5.5 ± 0.06 | **FAIL** +6.9 ± 0.06 |
| Square, no coating factors | Fig. 6b Dichroic | **FAIL** +4.6 ± 0.05 | **FAIL** +5.0 ± 0.06 |
| Square, no coating factors | Fig. 6b Lens 1 | **FAIL** +4.7 ± 0.05 | **FAIL** +5.0 ± 0.05 |
| Square, no coating factors | Fig. 6b Lens 2 | **FAIL** +5.7 ± 0.05 | **FAIL** +5.8 ± 0.05 |
| Square, no coating factors | Fig. 6b Detector | **FAIL** +4.9 ± 0.05 | **FAIL** +5.1 ± 0.05 |
| Ø5 mm disc, no coating factors | Fig. 6c Optimised | **FAIL** -8.7 ± 0.21 | **FAIL** -10.9 ± 0.19 |
| Ø5 mm disc, no coating factors | Fig. 6c Lens 1 only | **FAIL** -7.6 ± 0.18 | **FAIL** -8.7 ± 0.15 |
| Ø5 mm disc, no coating factors | Fig. 5a OBA, l_s 100 µm | **FAIL** +5.5 ± 0.06 | **FAIL** +6.9 ± 0.06 |
| Ø5 mm disc, no coating factors | Fig. 6b OBA | **FAIL** +5.5 ± 0.06 | **FAIL** +6.9 ± 0.06 |
| Ø5 mm disc, no coating factors | Fig. 6b Dichroic | **FAIL** +4.6 ± 0.05 | **FAIL** +5.0 ± 0.06 |
| Ø5 mm disc, no coating factors | Fig. 6b Lens 1 | **FAIL** +4.7 ± 0.05 | **FAIL** +5.0 ± 0.05 |
| Ø5 mm disc, no coating factors | Fig. 6b Lens 2 | **FAIL** +5.7 ± 0.05 | **FAIL** +5.8 ± 0.05 |
| Ø5 mm disc, no coating factors | Fig. 6b detector parallel to the OBA | **FAIL** | PASS |

<details><summary>Detector / OBA for every layout, depth and rim variant (percent, no coating factors)</summary>

| Layout | Depth (µm) | Imaging path | Black rims | No annuli | No L8 rear annulus | Barrel | Clear rims (all) |
|---|---|---|---|---|---|---|---|
| optimised | 0 | 73.07 ± 0.15 | 73.05 ± 0.15 | 72.80 ± 0.15 | 71.96 ± 0.15 | 70.34 ± 0.15 | 70.22 ± 0.15 |
| optimised | 200 | 75.13 ± 0.13 | 75.07 ± 0.13 | 74.73 ± 0.14 | 73.32 ± 0.14 | 71.65 ± 0.14 | 71.43 ± 0.14 |
| optimised | 400 | 76.00 ± 0.14 | 75.89 ± 0.14 | 75.40 ± 0.14 | 73.31 ± 0.14 | 71.35 ± 0.14 | 70.99 ± 0.14 |
| optimised | 600 | 74.18 ± 0.15 | 74.00 ± 0.15 | 73.36 ± 0.15 | 70.56 ± 0.15 | 68.23 ± 0.15 | 67.79 ± 0.15 |
| optimised | 800 | 71.75 ± 0.17 | 71.50 ± 0.17 | 70.64 ± 0.17 | 66.87 ± 0.17 | 64.23 ± 0.17 | 63.73 ± 0.17 |
| optimised | 1000 | 68.40 ± 0.20 | 68.12 ± 0.20 | 66.77 ± 0.20 | 62.38 ± 0.19 | 59.48 ± 0.19 | 58.98 ± 0.19 |
| lens_2_only | 0 | 89.47 ± 0.10 | 89.44 ± 0.10 | 89.03 ± 0.10 | 87.69 ± 0.11 | 85.72 ± 0.11 | 85.57 ± 0.11 |
| lens_2_only | 200 | 83.98 ± 0.11 | 83.93 ± 0.11 | 83.33 ± 0.12 | 81.21 ± 0.12 | 79.38 ± 0.12 | 79.12 ± 0.12 |
| lens_2_only | 400 | 75.26 ± 0.14 | 75.15 ± 0.14 | 74.28 ± 0.14 | 71.56 ± 0.14 | 69.66 ± 0.14 | 69.30 ± 0.14 |
| lens_2_only | 600 | 64.25 ± 0.17 | 64.09 ± 0.17 | 63.02 ± 0.17 | 59.77 ± 0.17 | 57.81 ± 0.16 | 57.42 ± 0.16 |
| lens_2_only | 800 | 53.42 ± 0.19 | 53.23 ± 0.19 | 51.92 ± 0.19 | 48.37 ± 0.18 | 46.47 ± 0.18 | 46.10 ± 0.18 |
| lens_2_only | 1000 | 44.17 ± 0.21 | 43.98 ± 0.21 | 42.34 ± 0.21 | 38.80 ± 0.19 | 37.00 ± 0.19 | 36.68 ± 0.19 |
| hc125 | 0 | 87.49 ± 0.11 | 87.46 ± 0.11 | 87.06 ± 0.11 | 85.71 ± 0.11 | 83.78 ± 0.12 | 83.64 ± 0.12 |
| hc125 | 200 | 79.56 ± 0.13 | 79.51 ± 0.13 | 78.91 ± 0.13 | 76.76 ± 0.13 | 75.03 ± 0.13 | 74.78 ± 0.13 |
| hc125 | 400 | 66.83 ± 0.15 | 66.73 ± 0.15 | 65.86 ± 0.15 | 63.23 ± 0.15 | 61.56 ± 0.15 | 61.24 ± 0.15 |
| hc125 | 600 | 53.00 ± 0.18 | 52.87 ± 0.18 | 51.87 ± 0.17 | 49.06 ± 0.17 | 47.45 ± 0.17 | 47.13 ± 0.17 |
| hc125 | 800 | 41.08 ± 0.19 | 40.93 ± 0.19 | 39.81 ± 0.19 | 36.98 ± 0.18 | 35.53 ± 0.17 | 35.25 ± 0.17 |
| hc125 | 1000 | 31.98 ± 0.20 | 31.85 ± 0.20 | 30.60 ± 0.19 | 27.93 ± 0.18 | 26.63 ± 0.17 | 26.40 ± 0.17 |
| lens_1_only | 0 | 30.71 ± 0.15 | 30.70 ± 0.15 | 30.56 ± 0.15 | 30.06 ± 0.15 | 29.39 ± 0.15 | 29.34 ± 0.15 |
| lens_1_only | 200 | 30.02 ± 0.14 | 30.00 ± 0.14 | 29.77 ± 0.14 | 28.93 ± 0.14 | 28.27 ± 0.14 | 28.18 ± 0.14 |
| lens_1_only | 400 | 30.49 ± 0.15 | 30.44 ± 0.15 | 30.03 ± 0.15 | 28.73 ± 0.14 | 27.96 ± 0.14 | 27.82 ± 0.14 |
| lens_1_only | 600 | 30.78 ± 0.16 | 30.71 ± 0.16 | 30.10 ± 0.16 | 28.25 ± 0.15 | 27.31 ± 0.15 | 27.13 ± 0.15 |
| lens_1_only | 800 | 30.69 ± 0.18 | 30.58 ± 0.18 | 29.73 ± 0.17 | 27.23 ± 0.16 | 26.17 ± 0.16 | 25.96 ± 0.16 |
| lens_1_only | 1000 | 29.96 ± 0.20 | 29.83 ± 0.20 | 28.66 ± 0.19 | 25.61 ± 0.17 | 24.43 ± 0.17 | 24.21 ± 0.16 |
| no_lenses | 0 | 8.83 ± 0.09 | 8.83 ± 0.09 | 8.79 ± 0.09 | 8.65 ± 0.09 | 8.46 ± 0.09 | 8.44 ± 0.09 |
| no_lenses | 200 | 9.46 ± 0.09 | 9.45 ± 0.09 | 9.38 ± 0.09 | 9.12 ± 0.09 | 8.91 ± 0.09 | 8.88 ± 0.09 |
| no_lenses | 400 | 8.40 ± 0.09 | 8.39 ± 0.09 | 8.27 ± 0.09 | 7.93 ± 0.09 | 7.72 ± 0.08 | 7.68 ± 0.08 |
| no_lenses | 600 | 6.14 ± 0.08 | 6.12 ± 0.08 | 6.00 ± 0.08 | 5.65 ± 0.08 | 5.47 ± 0.08 | 5.43 ± 0.08 |
| no_lenses | 800 | 4.18 ± 0.08 | 4.17 ± 0.08 | 4.05 ± 0.08 | 3.75 ± 0.07 | 3.60 ± 0.07 | 3.57 ± 0.07 |
| no_lenses | 1000 | 2.89 ± 0.07 | 2.88 ± 0.07 | 2.77 ± 0.07 | 2.51 ± 0.06 | 2.40 ± 0.06 | 2.38 ± 0.06 |

</details>

## Limits

- One seed and one scattering length for Fig. 6. All variants share the same rays.
- Rim light's Fresnel losses at steep faces are not in the trace.
- Light through the collecting lenses' rims is not in the variants ("any route" has it).
- Paper values are **digitised** (±1-2 points).
