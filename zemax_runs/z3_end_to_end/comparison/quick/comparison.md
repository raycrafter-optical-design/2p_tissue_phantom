# Z3 comparison: set `quick`: **PASS**

Shares of all the emitted light (percent) at each place. Zemax NSC (no_fresnel) against RayCrafter's WP5 set-up with fresnel=False. Test: |RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points of the emitted light), per place (log.md, Z1 tolerances). WP5 (fresnel=True) and the paper's values (**digitised**, ±1-2 points) are shown, not tested.

## optimised

| Depth (um) | Place | Zemax | ± SE | RayCrafter | Difference | Tolerance | Verdict | WP5 fresnel | Paper (digitised) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | OFA | 23.33 | 0.19 | 23.26 | -0.07 | 0.79 | PASS | 24.50 | 24.00 |
| 0 | OBA | 18.37 | 0.17 | 18.33 | -0.04 | 0.72 | PASS | 18.83 | 14.00 |
| 0 | Dichroic | 18.35 | 0.17 | 18.31 | -0.04 | 0.72 | PASS | 18.79 | 13.70 |
| 0 | Lens 1 | 18.19 | 0.17 | 18.18 | -0.01 | 0.72 | PASS | 18.65 | 13.50 |
| 0 | Lens 2 | 18.19 | 0.17 | 18.18 | -0.01 | 0.72 | PASS | 18.65 | 12.50 |
| 0 | H7422 window | 18.19 | 0.17 | 18.18 | -0.01 | 0.72 | PASS | 18.65 | — |
| 0 | Bore stop (window end) | 18.19 | 0.17 | 18.18 | -0.01 | 0.72 | PASS | 18.65 | — |
| 0 | Bore stop (PMT end) | 18.13 | 0.17 | 18.12 | -0.01 | 0.72 | PASS | 18.58 | — |
| 0 | Image plane | 18.13 | 0.17 | 18.12 | -0.01 | 0.72 | PASS | 18.58 | — |
| 0 | Detector | 10.66 | 0.14 | 10.69 | +0.03 | 0.58 | PASS | 11.03 | 9.50 |
| 0 | Detector / OBA (Fig. 6c, not tested) | 58.03 | | 58.32 | | | | | 67.00 |
| 1000 | OFA | 27.51 | 0.20 | 27.45 | -0.06 | 0.89 | PASS | 27.48 | 26.00 |
| 1000 | OBA | 10.75 | 0.14 | 10.90 | +0.15 | 0.59 | PASS | 10.92 | 9.00 |
| 1000 | Dichroic | 10.70 | 0.14 | 10.84 | +0.14 | 0.59 | PASS | 10.86 | 8.50 |
| 1000 | Lens 1 | 10.46 | 0.14 | 10.57 | +0.11 | 0.58 | PASS | 10.59 | 8.00 |
| 1000 | Lens 2 | 10.46 | 0.14 | 10.57 | +0.11 | 0.58 | PASS | 10.59 | 7.00 |
| 1000 | H7422 window | 10.46 | 0.14 | 10.57 | +0.11 | 0.58 | PASS | 10.59 | — |
| 1000 | Bore stop (window end) | 10.46 | 0.14 | 10.57 | +0.11 | 0.58 | PASS | 10.59 | — |
| 1000 | Bore stop (PMT end) | 10.31 | 0.14 | 10.40 | +0.10 | 0.57 | PASS | 10.42 | — |
| 1000 | Image plane | 10.31 | 0.14 | 10.40 | +0.10 | 0.57 | PASS | 10.42 | — |
| 1000 | Detector | 6.43 | 0.11 | 6.33 | -0.10 | 0.50 | PASS | 6.33 | 5.00 |
| 1000 | Detector / OBA (Fig. 6c, not tested) | 59.79 | | 58.10 | | | | | 58.00 |

## lens_2_only

| Depth (um) | Place | Zemax | ± SE | RayCrafter | Difference | Tolerance | Verdict | WP5 fresnel | Paper (digitised) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | OFA | 23.33 | 0.19 | 23.26 | -0.07 | 0.79 | PASS | 24.50 | — |
| 0 | OBA | 18.37 | 0.17 | 18.33 | -0.04 | 0.72 | PASS | 18.83 | — |
| 0 | Dichroic | 18.35 | 0.17 | 18.31 | -0.04 | 0.72 | PASS | 18.79 | — |
| 0 | Lens 2 | 16.46 | 0.17 | 16.46 | -0.00 | 0.69 | PASS | 16.62 | — |
| 0 | H7422 window | 16.46 | 0.17 | 16.46 | -0.00 | 0.69 | PASS | 16.62 | — |
| 0 | Bore stop (window end) | 16.46 | 0.17 | 16.46 | -0.00 | 0.69 | PASS | 16.62 | — |
| 0 | Bore stop (PMT end) | 16.46 | 0.17 | 16.46 | -0.00 | 0.69 | PASS | 16.62 | — |
| 0 | Image plane | 16.46 | 0.17 | 16.46 | -0.00 | 0.69 | PASS | 16.62 | — |
| 0 | Detector | 16.36 | 0.17 | 16.36 | -0.00 | 0.69 | PASS | 16.51 | — |
| 0 | Detector / OBA (Fig. 6c, not tested) | 89.05 | | 89.24 | | | | | 67.00 |
| 1000 | OFA | 27.51 | 0.20 | 27.45 | -0.06 | 0.89 | PASS | 27.48 | — |
| 1000 | OBA | 10.75 | 0.14 | 10.90 | +0.15 | 0.59 | PASS | 10.92 | — |
| 1000 | Dichroic | 10.70 | 0.14 | 10.84 | +0.14 | 0.59 | PASS | 10.86 | — |
| 1000 | Lens 2 | 5.18 | 0.10 | 5.15 | -0.03 | 0.50 | PASS | 5.17 | — |
| 1000 | H7422 window | 5.18 | 0.10 | 5.15 | -0.03 | 0.50 | PASS | 5.17 | — |
| 1000 | Bore stop (window end) | 5.18 | 0.10 | 5.15 | -0.03 | 0.50 | PASS | 5.17 | — |
| 1000 | Bore stop (PMT end) | 5.18 | 0.10 | 5.15 | -0.03 | 0.50 | PASS | 5.17 | — |
| 1000 | Image plane | 5.18 | 0.10 | 5.15 | -0.03 | 0.50 | PASS | 5.17 | — |
| 1000 | Detector | 4.73 | 0.09 | 4.72 | -0.01 | 0.50 | PASS | 4.74 | — |
| 1000 | Detector / OBA (Fig. 6c, not tested) | 43.98 | | 43.25 | | | | | 28.00 |

