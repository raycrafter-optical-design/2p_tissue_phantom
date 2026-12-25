# Z3: the square photocathode on the disc's saved rays

**The square applied to rays Zemax traced with the disc scene. Zemax's own square detector object is compared in ../full_square.**

PASS: 24 of 24 points agree at the detector; largest difference -0.092 points (optimised/600 µm, tolerance 0.50).

Shares of all the emitted light (percent). Zemax: the set `full`. RayCrafter: `raycrafter_no_fresnel_square.json` (difference: RayCrafter - Zemax). Test: |RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points of the emitted light), at the detector. No coatings and no Fresnel losses.

At 12 of the points the square's share is above the disc's by more than the tolerance. At the others the test cannot tell the two apart.

It relies on the plane Zemax traced, which reaches 500 mm from the axis at the image plane (so the rays in the square's corners were saved), and on `progress` in `rays.npz` for every surface up to the image plane.

"Every ray landing" adds the rays that did not pass every surface in order. Zemax's own square detector would count about that much; it is not compared.

| Layout | Depth (µm) | Zemax rays, square | ± SE | RayCrafter, square | Difference | Tolerance | Verdict | Zemax, disc | Every ray landing |
|---|---|---|---|---|---|---|---|---|---|
| optimised | 0 | 13.39 | 0.05 | 13.37 | -0.016 | 0.50 | PASS | 10.69 | 13.50 |
| optimised | 200 | 15.42 | 0.05 | 15.45 | +0.030 | 0.50 | PASS | 12.70 | 15.65 |
| optimised | 400 | 14.26 | 0.05 | 14.23 | -0.030 | 0.50 | PASS | 12.03 | 14.63 |
| optimised | 600 | 11.90 | 0.05 | 11.81 | -0.092 | 0.50 | PASS | 10.18 | 12.38 |
| optimised | 800 | 9.59 | 0.04 | 9.50 | -0.090 | 0.50 | PASS | 8.19 | 10.10 |
| optimised | 1000 | 7.46 | 0.04 | 7.46 | +0.009 | 0.50 | PASS | 6.34 | 7.99 |
| lens_2_only | 0 | 16.39 | 0.05 | 16.38 | -0.015 | 0.50 | PASS | 16.37 | 16.61 |
| lens_2_only | 200 | 17.24 | 0.05 | 17.25 | +0.011 | 0.50 | PASS | 17.18 | 17.52 |
| lens_2_only | 400 | 14.12 | 0.05 | 14.10 | -0.013 | 0.50 | PASS | 14.01 | 14.47 |
| lens_2_only | 600 | 10.31 | 0.04 | 10.24 | -0.066 | 0.50 | PASS | 10.17 | 10.66 |
| lens_2_only | 800 | 7.14 | 0.04 | 7.17 | +0.027 | 0.50 | PASS | 7.02 | 7.46 |
| lens_2_only | 1000 | 4.81 | 0.03 | 4.82 | +0.005 | 0.50 | PASS | 4.72 | 5.09 |
| lens_1_only | 0 | 5.63 | 0.03 | 5.64 | +0.012 | 0.50 | PASS | 4.47 | 5.68 |
| lens_1_only | 200 | 6.17 | 0.03 | 6.15 | -0.013 | 0.50 | PASS | 4.91 | 6.27 |
| lens_1_only | 400 | 5.72 | 0.03 | 5.75 | +0.030 | 0.50 | PASS | 4.56 | 5.88 |
| lens_1_only | 600 | 4.95 | 0.03 | 4.92 | -0.030 | 0.50 | PASS | 4.00 | 5.17 |
| lens_1_only | 800 | 4.10 | 0.03 | 4.07 | -0.033 | 0.50 | PASS | 3.36 | 4.36 |
| lens_1_only | 1000 | 3.27 | 0.03 | 3.29 | +0.021 | 0.50 | PASS | 2.68 | 3.55 |
| no_lenses | 0 | 1.62 | 0.02 | 1.62 | -0.002 | 0.50 | PASS | 1.27 | 1.62 |
| no_lenses | 200 | 1.94 | 0.02 | 1.95 | +0.003 | 0.50 | PASS | 1.52 | 1.94 |
| no_lenses | 400 | 1.58 | 0.02 | 1.58 | +0.004 | 0.50 | PASS | 1.24 | 1.58 |
| no_lenses | 600 | 0.99 | 0.01 | 1.00 | +0.012 | 0.50 | PASS | 0.79 | 0.99 |
| no_lenses | 800 | 0.56 | 0.01 | 0.57 | +0.009 | 0.50 | PASS | 0.43 | 0.56 |
| no_lenses | 1000 | 0.32 | 0.01 | 0.32 | +0.006 | 0.50 | PASS | 0.25 | 0.32 |
