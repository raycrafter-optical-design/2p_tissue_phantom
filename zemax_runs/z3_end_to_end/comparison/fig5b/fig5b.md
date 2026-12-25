# Fig. 5b's wide-angle tail (#100)

Written by `python -m phantom_tools.zemax.z3_fig5b` from `fig5b.json` (RayCrafter 8533628). Paper values are **digitised** (±1-2 points). Not a verdict on any WP5 check.

**Result (l_s 97.9 µm, 1000 µm).** Clear, unblackened lens rims in our model of the objective can make a tail of the paper's size: 91.9 % of all the light through the OBA is inside Ø38 (paper 92 %). With the rims blocked it is 99.1 %, and 99.4 % on the imaging path alone. A real objective's rims are blackened or mounted, and whether the paper's model had clear rims is unknown, so the cause of the three failing checks is **not demonstrated**.

**Limits.**

- **The lens rims decide T1.** The scene's rims (flat annuli and cylinders outside the clear radii) are clear glass, with each edge at the larger clear radius of the lens's two faces. Both are our choices, not the patent's or the paper's. The errors in the tables are statistical only; the treatment of the rims moves Ø38 from 92 to 99 %.
- A barrel would change little (without light beside a lens: 92.4 %), and so would another cut at the OBA's plane (Ø13 to Ø21: 90.3 to 91.9 %).
- The scene has total reflection but no partial reflections (ghosts).
- Its water is absorbing outside the front lens, so the flat annulus around that lens (#34) is not tested.
- T1 covers l_s 97.9 µm only, from one seed; l_s 50 and 75 are in `lengths.md` (#111).

## T1: light that does not follow the imaging path (l_s 97.9 µm only)

Percent of the light crossing the OBA's plane that is inside each circle at the dichroic's plane, ± 1 SE.

### z 0 µm

| Rays | OBA, % of emitted | θ_f 0° (Ø17.1) | 2.9° (Ø23) | 10° (Ø38) | 18° | Ø23 to Ø38: points (relative) |
|---|---|---|---|---|---|---|
| Paper (**digitised**) |  | 91 | 95 | 98 | 98.5 |  |
| RayCrafter (no Fresnel) | 18.33 | 90.34 ± 0.11 | 95.93 ± 0.07 | 99.85 ± 0.02 | 100.00 ± 0.00 | 3.9 (4 %) |
| Zemax: rays that follow the imaging path (RayCrafter's sequential rule) | 18.32 ± 0.05 | 90.36 ± 0.10 | 95.98 ± 0.06 | 99.83 ± 0.01 | 100.00 ± 0.00 | 3.8 (4 %) |
| Zemax: every ray crossing the OBA's plane inside Ø17.1 (a rear aperture) | 19.18 ± 0.06 | 87.27 ± 0.11 | 92.92 ± 0.08 | 97.29 ± 0.05 | 97.82 ± 0.05 | 4.4 (5 %) |
| Zemax: every ray crossing it inside the largest lens (Ø19.8) | 19.72 ± 0.06 | 84.94 ± 0.11 | 91.66 ± 0.09 | 96.90 ± 0.06 | 97.85 ± 0.05 | 5.2 (6 %) |
| Zemax: every ray crossing it, at any radius | 22.14 ± 0.06 | 75.66 ± 0.13 | 81.67 ± 0.12 | 87.30 ± 0.10 | 89.73 ± 0.09 | 5.6 (7 %) |

- **Zemax's sequential rays against RayCrafter: PASS** (tolerance max(4 SE, 0.5 points) at each of 79 circles of one cumulative curve from one Zemax seed, so not independent tests); worst difference -0.15 points (combined SE 0.12) at Ø20.1; at most 1.4 SE.
- Light through the Ø17.1 that is off the imaging path: 0.86 % of the emitted light (4300 rays). By the first thing they did that an imaged ray does not: through (or off) the flat glass annulus of a lens face 83.2 %, totally reflected at a lens's polished cylinder 14.0 %, travelled beside a lens 2.8 %, other 0.0 %. Largest annuli: Olympus L8 face 3 of 3 52.9 %, Olympus L6 face 1 of 3 10.4 %, Olympus L5 face 3 of 3 10.2 %.
- The part of it outside Ø38: 0.49 % of the emitted light (2441 rays). By the first thing they did that an imaged ray does not: through (or off) the flat glass annulus of a lens face 89.1 %, totally reflected at a lens's polished cylinder 6.5 %, travelled beside a lens 4.3 %, other 0.0 %. Largest annuli: Olympus L8 face 3 of 3 79.9 %, Olympus L5 face 3 of 3 5.9 %, Olympus L6 face 1 of 3 1.3 %.
- Files: 116265 of 500000 rays saved (filter `H5|H6`), 116243 of them through the front lens; 110685 cross the OBA's plane going up (1295 of these then leave the scene). On the whole image plane Zemax's own detector, which no filter touches, has 21.883 % of the emitted light and the saved rays 21.878 %. The water's top was absorbing outside the front lens.

Every ray through the Ø17.1 OBA, less the rays that ever did what is blocked:

| Kept | OBA, % of emitted | in Ø17.1 | in Ø23 | in Ø38 |
|---|---|---|---|---|
| everything (clear glass rims) | 19.18 ± 0.06 | 87.27 ± 0.11 | 92.92 ± 0.08 | 97.29 ± 0.05 |
| without light beside a lens (a barrel at the rims) | 19.15 ± 0.06 | 87.41 ± 0.11 | 93.06 ± 0.08 | 97.42 ± 0.05 |
| without the flat annulus on the back of L8 | 18.72 ± 0.06 | 89.09 ± 0.10 | 94.87 ± 0.07 | 99.36 ± 0.03 |
| without any flat annulus | 18.42 ± 0.05 | 89.98 ± 0.10 | 95.64 ± 0.07 | 99.64 ± 0.02 |
| without any flat annulus or lens cylinder (black rims) | 18.33 ± 0.05 | 90.33 ± 0.10 | 95.95 ± 0.07 | 99.81 ± 0.01 |
| imaging path only | 18.32 ± 0.05 | 90.36 ± 0.10 | 95.98 ± 0.06 | 99.83 ± 0.01 |

Every ray inside another circle at the OBA's plane (rims clear):

| Cut (mm) | OBA, % of emitted | in Ø17.1 | in Ø23 | in Ø38 |
|---|---|---|---|---|
| Ø13 | 11.22 ± 0.04 | 88.99 ± 0.13 | 92.74 ± 0.11 | 95.91 ± 0.08 |
| Ø15 | 14.92 ± 0.05 | 89.25 ± 0.11 | 93.03 ± 0.09 | 96.81 ± 0.06 |
| Ø17.1 | 19.18 ± 0.06 | 87.27 ± 0.11 | 92.92 ± 0.08 | 97.29 ± 0.05 |
| Ø19 | 19.67 ± 0.06 | 85.14 ± 0.11 | 91.84 ± 0.09 | 96.93 ± 0.06 |
| Ø21 | 19.79 ± 0.06 | 84.64 ± 0.11 | 91.36 ± 0.09 | 96.90 ± 0.06 |
| Ø25 | 20.07 ± 0.06 | 83.45 ± 0.12 | 90.08 ± 0.09 | 96.15 ± 0.06 |
| Ø30 | 20.29 ± 0.06 | 82.55 ± 0.12 | 89.11 ± 0.10 | 95.25 ± 0.07 |
| Ø40 | 21.23 ± 0.06 | 78.89 ± 0.13 | 85.16 ± 0.11 | 91.03 ± 0.09 |

### z 1000 µm

| Rays | OBA, % of emitted | θ_f 0° (Ø17.1) | 2.9° (Ø23) | 10° (Ø38) | 18° | Ø23 to Ø38: points (relative) |
|---|---|---|---|---|---|---|
| Paper (**digitised**) |  | 68 | 82 | 92 | 93 |  |
| RayCrafter (no Fresnel) | 10.90 | 57.47 ± 0.15 | 81.29 ± 0.14 | 99.39 ± 0.02 | 100.00 ± 0.00 | 18.1 (22 %) |
| Zemax: rays that follow the imaging path (RayCrafter's sequential rule) | 10.90 ± 0.04 | 57.65 ± 0.21 | 81.45 ± 0.17 | 99.37 ± 0.03 | 100.00 ± 0.00 | 17.9 (22 %) |
| Zemax: every ray crossing the OBA's plane inside Ø17.1 (a rear aperture) | 13.50 ± 0.05 | 51.34 ± 0.19 | 72.53 ± 0.17 | 91.86 ± 0.11 | 94.71 ± 0.09 | 19.3 (27 %) |
| Zemax: every ray crossing it inside the largest lens (Ø19.8) | 15.04 ± 0.05 | 46.21 ± 0.18 | 68.26 ± 0.17 | 91.07 ± 0.10 | 95.05 ± 0.08 | 22.8 (33 %) |
| Zemax: every ray crossing it, at any radius | 22.88 ± 0.06 | 30.38 ± 0.14 | 45.09 ± 0.15 | 65.00 ± 0.14 | 73.15 ± 0.13 | 19.9 (44 %) |

- **Zemax's sequential rays against RayCrafter: PASS** (tolerance max(4 SE, 0.5 points) at each of 79 circles of one cumulative curve from one Zemax seed, so not independent tests); worst difference -0.41 points (combined SE 0.29) at Ø18.1; at most 1.7 SE.
- Light through the Ø17.1 that is off the imaging path: 2.60 % of the emitted light (13006 rays). By the first thing they did that an imaged ray does not: through (or off) the flat glass annulus of a lens face 72.8 %, totally reflected at a lens's polished cylinder 24.2 %, travelled beside a lens 3.0 %, other 0.0 %. Largest annuli: Olympus L8 face 3 of 3 26.0 %, Olympus L6 face 1 of 3 17.3 %, Olympus L5 face 3 of 3 12.9 %.
- The part of it outside Ø38: 1.03 % of the emitted light (5149 rays). By the first thing they did that an imaged ray does not: through (or off) the flat glass annulus of a lens face 80.0 %, totally reflected at a lens's polished cylinder 15.1 %, travelled beside a lens 4.9 %, other 0.0 %. Largest annuli: Olympus L8 face 3 of 3 62.3 %, Olympus L5 face 3 of 3 11.2 %, Olympus L6 face 1 of 3 3.7 %.
- Files: 137451 of 500000 rays saved (filter `H5|H6`), 137362 of them through the front lens; 114393 cross the OBA's plane going up (4792 of these then leave the scene). On the whole image plane Zemax's own detector, which no filter touches, has 21.923 % of the emitted light and the saved rays 21.920 %. The water's top was absorbing outside the front lens.

Every ray through the Ø17.1 OBA, less the rays that ever did what is blocked:

| Kept | OBA, % of emitted | in Ø17.1 | in Ø23 | in Ø38 |
|---|---|---|---|---|
| everything (clear glass rims) | 13.50 ± 0.05 | 51.34 ± 0.19 | 72.53 ± 0.17 | 91.86 ± 0.11 |
| without light beside a lens (a barrel at the rims) | 13.38 ± 0.05 | 51.74 ± 0.19 | 73.09 ± 0.17 | 92.35 ± 0.10 |
| without the flat annulus on the back of L8 | 12.76 ± 0.05 | 54.04 ± 0.20 | 76.42 ± 0.17 | 96.87 ± 0.07 |
| without any flat annulus | 11.41 ± 0.04 | 56.37 ± 0.21 | 79.70 ± 0.17 | 98.30 ± 0.05 |
| without any flat annulus or lens cylinder (black rims) | 10.94 ± 0.04 | 57.41 ± 0.21 | 81.11 ± 0.17 | 99.11 ± 0.04 |
| imaging path only | 10.90 ± 0.04 | 57.65 ± 0.21 | 81.45 ± 0.17 | 99.37 ± 0.03 |

Every ray inside another circle at the OBA's plane (rims clear):

| Cut (mm) | OBA, % of emitted | in Ø17.1 | in Ø23 | in Ø38 |
|---|---|---|---|---|
| Ø13 | 9.32 ± 0.04 | 64.25 ± 0.22 | 78.45 ± 0.19 | 90.33 ± 0.14 |
| Ø15 | 11.38 ± 0.04 | 59.00 ± 0.21 | 76.51 ± 0.18 | 91.47 ± 0.12 |
| Ø17.1 | 13.50 ± 0.05 | 51.34 ± 0.19 | 72.53 ± 0.17 | 91.86 ± 0.11 |
| Ø19 | 14.78 ± 0.05 | 47.02 ± 0.18 | 69.09 ± 0.17 | 91.08 ± 0.10 |
| Ø21 | 15.40 ± 0.05 | 45.13 ± 0.18 | 66.95 ± 0.17 | 91.24 ± 0.10 |
| Ø25 | 16.50 ± 0.05 | 42.11 ± 0.17 | 62.50 ± 0.17 | 89.06 ± 0.11 |
| Ø30 | 17.36 ± 0.05 | 40.04 ± 0.17 | 59.43 ± 0.17 | 85.68 ± 0.12 |
| Ø40 | 18.55 ± 0.05 | 37.46 ± 0.16 | 55.60 ± 0.16 | 80.15 ± 0.13 |

## T2: a larger back aperture (RayCrafter, sensitivity only)

The last lens is Ø17.5, but its rim is in front of the aperture's plane, so spreading light gains until about Ø20, where the lens itself is the limit. Percent of the OBA's light.

| l_s (µm) | z (µm) | Back aperture (mm) | OBA, % of emitted | in Ø17.1 | in Ø23 | in Ø38 |
|---|---|---|---|---|---|---|
| 50 | 0 | 17.1 | 22.81 | 85.97 ± 0.08 | 93.97 ± 0.06 | 99.80 ± 0.01 |
| 50 | 0 | 17.3 | 23.06 | 85.02 ± 0.08 | 93.77 ± 0.06 | 99.76 ± 0.02 |
| 50 | 0 | 17.5 | 23.15 | 84.71 ± 0.08 | 93.52 ± 0.05 | 99.72 ± 0.01 |
| 50 | 0 | 19 | 23.44 | 83.65 ± 0.08 | 92.39 ± 0.06 | 99.31 ± 0.03 |
| 50 | 0 | 20 | 23.45 | 83.63 ± 0.08 | 92.37 ± 0.06 | 99.29 ± 0.03 |
| 50 | 0 | 22 | 23.45 | 83.63 ± 0.08 | 92.37 ± 0.06 | 99.29 ± 0.03 |
| 50 | 1000 | 17.1 | 10.11 | 46.53 ± 0.13 | 73.15 ± 0.19 | 99.22 ± 0.04 |
| 50 | 1000 | 17.3 | 10.32 | 45.59 ± 0.12 | 72.18 ± 0.16 | 99.08 ± 0.03 |
| 50 | 1000 | 17.5 | 10.50 | 44.79 ± 0.10 | 71.30 ± 0.14 | 98.94 ± 0.04 |
| 50 | 1000 | 19 | 11.22 | 41.93 ± 0.12 | 66.98 ± 0.15 | 97.15 ± 0.01 |
| 50 | 1000 | 20 | 11.23 | 41.89 ± 0.12 | 66.92 ± 0.15 | 97.06 ± 0.02 |
| 50 | 1000 | 22 | 11.23 | 41.89 ± 0.12 | 66.92 ± 0.15 | 97.06 ± 0.02 |
| 75 | 0 | 17.1 | 20.32 | 87.73 ± 0.10 | 94.72 ± 0.04 | 99.79 ± 0.01 |
| 75 | 0 | 17.3 | 20.56 | 86.74 ± 0.10 | 94.54 ± 0.04 | 99.75 ± 0.00 |
| 75 | 0 | 17.5 | 20.62 | 86.48 ± 0.11 | 94.33 ± 0.03 | 99.71 ± 0.01 |
| 75 | 0 | 19 | 20.86 | 85.47 ± 0.11 | 93.25 ± 0.06 | 99.28 ± 0.02 |
| 75 | 0 | 20 | 20.87 | 85.45 ± 0.11 | 93.23 ± 0.06 | 99.26 ± 0.02 |
| 75 | 0 | 22 | 20.87 | 85.45 ± 0.11 | 93.23 ± 0.06 | 99.26 ± 0.02 |
| 75 | 1000 | 17.1 | 10.46 | 51.77 ± 0.31 | 77.52 ± 0.24 | 99.34 ± 0.04 |
| 75 | 1000 | 17.3 | 10.66 | 50.79 ± 0.32 | 76.66 ± 0.22 | 99.23 ± 0.05 |
| 75 | 1000 | 17.5 | 10.85 | 49.92 ± 0.34 | 75.81 ± 0.25 | 99.10 ± 0.03 |
| 75 | 1000 | 19 | 11.44 | 47.34 ± 0.32 | 72.13 ± 0.24 | 97.63 ± 0.07 |
| 75 | 1000 | 20 | 11.45 | 47.30 ± 0.33 | 72.07 ± 0.25 | 97.55 ± 0.08 |
| 75 | 1000 | 22 | 11.45 | 47.30 ± 0.33 | 72.07 ± 0.25 | 97.55 ± 0.08 |
| 100 | 0 | 17.1 | 18.83 | 89.32 ± 0.03 | 95.35 ± 0.03 | 99.81 ± 0.02 |
| 100 | 0 | 17.3 | 19.05 | 88.29 ± 0.04 | 95.20 ± 0.03 | 99.77 ± 0.02 |
| 100 | 0 | 17.5 | 19.11 | 88.06 ± 0.03 | 95.00 ± 0.02 | 99.73 ± 0.03 |
| 100 | 0 | 19 | 19.31 | 87.14 ± 0.03 | 94.04 ± 0.03 | 99.34 ± 0.02 |
| 100 | 0 | 20 | 19.31 | 87.12 ± 0.02 | 94.02 ± 0.02 | 99.32 ± 0.02 |
| 100 | 0 | 22 | 19.31 | 87.12 ± 0.02 | 94.02 ± 0.02 | 99.32 ± 0.02 |
| 100 | 1000 | 17.1 | 10.92 | 57.56 ± 0.22 | 81.37 ± 0.15 | 99.40 ± 0.03 |
| 100 | 1000 | 17.3 | 11.10 | 56.65 ± 0.25 | 80.72 ± 0.15 | 99.29 ± 0.04 |
| 100 | 1000 | 17.5 | 11.27 | 55.78 ± 0.25 | 79.98 ± 0.17 | 99.18 ± 0.04 |
| 100 | 1000 | 19 | 11.78 | 53.37 ± 0.20 | 76.78 ± 0.11 | 98.01 ± 0.02 |
| 100 | 1000 | 20 | 11.79 | 53.33 ± 0.20 | 76.72 ± 0.11 | 97.94 ± 0.03 |
| 100 | 1000 | 22 | 11.79 | 53.33 ± 0.20 | 76.72 ± 0.11 | 97.94 ± 0.03 |

## T3: another reading of the axis or of the normalisation

Percent at the digitised angles (0 / 2.9 / 10 / 18°). θ_f from the axis, or as the ray's own angle, must give 0 at 0°, where the paper has 56-92 %: neither is the paper's axis.

| l_s (µm) | z (µm) | Paper (**digitised**) | RayCrafter, θ_f from the OBA's edge | θ_f from the axis | θ_f as the ray's angle | Paper / its 18° value | RayCrafter / its 18° value |
|---|---|---|---|---|---|---|---|
| 50 | 0 | 91.0 / 95.0 / 98.0 / 98.5 | 86.0 / 94.0 / 99.8 / 100.0 | 0.0 / 10.7 / 91.8 / 99.8 | 0.0 / 81.2 / 99.5 / 100.0 | 92.4 / 96.4 / 99.5 / 100.0 | 86.0 / 94.0 / 99.8 / 100.0 |
| 50 | 1000 | 56.0 / 73.0 / 87.0 / 89.0 | 46.5 / 73.2 / 99.1 / 100.0 | 0.0 / 6.2 / 63.3 / 99.2 | 0.0 / 33.7 / 97.9 / 100.0 | 62.9 / 82.0 / 97.8 / 100.0 | 46.5 / 73.2 / 99.1 / 100.0 |
| 75 | 0 | 91.0 / 95.0 / 98.0 / 98.5 | 87.7 / 94.7 / 99.8 / 100.0 | 0.0 / 10.6 / 92.9 / 99.8 | 0.0 / 84.3 / 99.5 / 100.0 | 92.4 / 96.4 / 99.5 / 100.0 | 87.7 / 94.7 / 99.8 / 100.0 |
| 75 | 1000 | 62.0 / 78.0 / 90.0 / 91.0 | 51.8 / 77.6 / 99.2 / 100.0 | 0.0 / 7.4 / 68.5 / 99.3 | 0.0 / 40.5 / 98.2 / 100.0 | 68.1 / 85.7 / 98.9 / 100.0 | 51.8 / 77.6 / 99.2 / 100.0 |
| 100 | 0 | 91.0 / 95.0 / 98.0 / 98.5 | 89.3 / 95.4 / 99.8 / 100.0 | 0.0 / 10.7 / 93.9 / 99.8 | 0.0 / 87.0 / 99.5 / 100.0 | 92.4 / 96.4 / 99.5 / 100.0 | 89.3 / 95.4 / 99.8 / 100.0 |
| 100 | 1000 | 68.0 / 82.0 / 92.0 / 93.0 | 57.6 / 81.4 / 99.3 / 100.0 | 0.0 / 8.9 / 73.5 / 99.4 | 0.0 / 47.2 / 98.5 / 100.0 | 73.1 / 88.2 / 98.9 / 100.0 | 57.6 / 81.4 / 99.3 / 100.0 |

The gain of Ø38 over Ø23 in the paper's **text**, which does not depend on our digitising: points (relative).

| l_s (µm) | z (µm) | Text | RayCrafter Ø23 to Ø38 | Digitised 2.9° to 10° | Digitised 0° to 10° |
|---|---|---|---|---|---|
| 50 | 0 | about 5 % | 5.8 (6 %) | 3.0 (3 %) | 7.0 (8 %) |
| 50 | 1000 | 20-32 %, depending on l_s | 26.1 (36 %) | 14.0 (19 %) | 31.0 (55 %) |
| 75 | 0 | about 5 % | 5.1 (5 %) | 3.0 (3 %) | 7.0 (8 %) |
| 75 | 1000 | 20-32 %, depending on l_s | 21.8 (28 %) | 12.0 (15 %) | 28.0 (45 %) |
| 100 | 0 | about 5 % | 4.5 (5 %) | 3.0 (3 %) | 7.0 (8 %) |
| 100 | 1000 | 20-32 %, depending on l_s | 18.0 (22 %) | 10.0 (12 %) | 24.0 (35 %) |

Against the text, with its gain taken as relative and as points. At depth the text gives only a range; its 32 % is put at l_s 50 and its 20 % at l_s 100 (inferred). The last three columns say where the digitised curve would have to be read for Ø23 to agree with the text (straight lines between the digitised points), and the OBA that would put Ø23 there. The figure prints the Ø23 line at about 2.9°, so none of these readings is shown to be right.

| l_s (µm) | z (µm) | Text | RayCrafter − text, relative | Digitised − text, relative | RayCrafter − text, points | Digitised − text, points | Ø23 read at, relative | Ø23 read at, points | OBA for that angle, relative |
|---|---|---|---|---|---|---|---|---|---|
| 50 | 0 | 5 | +1.2 | -1.8 | +0.8 | -2.0 | 1.7° | 1.4° | Ø19.5 |
| 50 | 1000 | 32 | +3.6 | -12.8 | -5.9 | -18.0 | 1.7° | none | Ø19.6 |
| 75 | 0 | 5 | +0.4 | -1.8 | +0.1 | -2.0 | 1.7° | 1.4° | Ø19.5 |
| 100 | 0 | 5 | -0.3 | -1.8 | -0.5 | -2.0 | 1.7° | 1.4° | Ø19.5 |
| 100 | 1000 | 20 | +2.2 | -7.8 | -2.0 | -10.0 | 1.8° | 0.8° | Ø19.3 |

## T4: the focus (RayCrafter, committed WP5 results)

| Focus | l_s (µm) | z (µm) | in Ø17.1 | in Ø23 | in Ø38 |
|---|---|---|---|---|---|
| in_focus (`zinter_levene_full.json`) | 50 | 0 | 85.97 ± 0.08 | 93.97 ± 0.06 | 99.80 ± 0.01 |
| in_focus (`zinter_levene_full.json`) | 50 | 1000 | 46.53 ± 0.13 | 73.15 ± 0.19 | 99.22 ± 0.04 |
| in_focus (`zinter_levene_full.json`) | 75 | 0 | 87.73 ± 0.10 | 94.72 ± 0.04 | 99.79 ± 0.01 |
| in_focus (`zinter_levene_full.json`) | 75 | 1000 | 51.77 ± 0.31 | 77.52 ± 0.24 | 99.34 ± 0.04 |
| in_focus (`zinter_levene_full.json`) | 100 | 0 | 89.32 ± 0.03 | 95.35 ± 0.03 | 99.81 ± 0.02 |
| in_focus (`zinter_levene_full.json`) | 100 | 1000 | 57.56 ± 0.22 | 81.37 ± 0.15 | 99.40 ± 0.03 |
| patent_wd (`zinter_levene_full_patent_wd.json`) | 50 | 0 | 87.70 ± 0.09 | 93.93 ± 0.05 | 99.79 ± 0.01 |
| patent_wd (`zinter_levene_full_patent_wd.json`) | 50 | 1000 | 47.32 ± 0.09 | 73.61 ± 0.20 | 99.21 ± 0.05 |
| patent_wd (`zinter_levene_full_patent_wd.json`) | 75 | 0 | 89.56 ± 0.06 | 94.66 ± 0.01 | 99.78 ± 0.01 |
| patent_wd (`zinter_levene_full_patent_wd.json`) | 75 | 1000 | 52.68 ± 0.32 | 77.96 ± 0.25 | 99.33 ± 0.03 |
| patent_wd (`zinter_levene_full_patent_wd.json`) | 100 | 0 | 91.28 ± 0.05 | 95.37 ± 0.04 | 99.81 ± 0.01 |
| patent_wd (`zinter_levene_full_patent_wd.json`) | 100 | 1000 | 58.78 ± 0.19 | 81.88 ± 0.15 | 99.39 ± 0.03 |
| fixed (`zinter_levene_quick_fixed_focus.json`) | 50 | 0 | 85.80 ± 0.29 | 93.93 ± 0.14 | 99.81 ± 0.03 |
| fixed (`zinter_levene_quick_fixed_focus.json`) | 50 | 1000 | 52.54 ± 0.47 | 74.87 ± 0.23 | 99.19 ± 0.08 |
| fixed (`zinter_levene_quick_fixed_focus.json`) | 75 | 0 | 87.67 ± 0.24 | 94.63 ± 0.07 | 99.78 ± 0.03 |
| fixed (`zinter_levene_quick_fixed_focus.json`) | 75 | 1000 | 59.06 ± 0.40 | 79.09 ± 0.49 | 99.34 ± 0.04 |
| fixed (`zinter_levene_quick_fixed_focus.json`) | 100 | 0 | 89.39 ± 0.16 | 95.40 ± 0.15 | 99.85 ± 0.01 |
| fixed (`zinter_levene_quick_fixed_focus.json`) | 100 | 1000 | 63.34 ± 0.41 | 80.93 ± 0.31 | 99.32 ± 0.05 |
