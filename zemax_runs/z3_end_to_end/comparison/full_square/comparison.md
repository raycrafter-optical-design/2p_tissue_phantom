# Z3 comparison: set `full_square`: **PASS**

Shares of all the emitted light (percent) at each place. Zemax NSC (no_fresnel) against RayCrafter's WP5 set-up with fresnel=False. Test: |RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points of the emitted light), per place (log.md, Z1 tolerances). WP5 (fresnel=True) and the paper's values (**digitised**, ±1-2 points) are shown, not tested.

## optimised

| Depth (µm) | Place | Zemax | ± SE | RayCrafter | Difference | Tolerance | Verdict | WP5 fresnel | Paper (digitised) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | OFA | 23.25 | 0.06 | 23.26 | +0.01 | 0.50 | PASS | 24.50 | 24.00 |
| 0 | OBA | 18.32 | 0.05 | 18.33 | +0.01 | 0.50 | PASS | 18.83 | 14.00 |
| 0 | Dichroic | 18.29 | 0.05 | 18.31 | +0.01 | 0.50 | PASS | 18.79 | 13.70 |
| 0 | Lens 1 | 18.17 | 0.05 | 18.18 | +0.01 | 0.50 | PASS | 18.65 | 13.50 |
| 0 | Lens 2 | 18.17 | 0.05 | 18.18 | +0.01 | 0.50 | PASS | 18.65 | 12.50 |
| 0 | H7422 window | 18.17 | 0.05 | 18.18 | +0.01 | 0.50 | PASS | 18.65 | — |
| 0 | Bore stop (window end) | 18.17 | 0.05 | 18.18 | +0.01 | 0.50 | PASS | 18.65 | — |
| 0 | Bore stop (PMT end) | 18.11 | 0.05 | 18.12 | +0.01 | 0.50 | PASS | 18.58 | — |
| 0 | Image plane | 18.11 | 0.05 | 18.12 | +0.01 | 0.50 | PASS | 18.58 | — |
| 0 | Detector | 13.39 | 0.05 | 13.37 | -0.02 | 0.50 | PASS | 13.75 | 9.50 |
| 0 | Detector / OBA (Fig. 6c, not tested) | 73.07 | | 72.96 | | | | | 67.00 |
| 1000 | OFA | 27.47 | 0.06 | 27.45 | -0.02 | 0.50 | PASS | 27.48 | 26.00 |
| 1000 | OBA | 10.90 | 0.04 | 10.90 | +0.00 | 0.50 | PASS | 10.92 | 9.00 |
| 1000 | Dichroic | 10.83 | 0.04 | 10.84 | +0.01 | 0.50 | PASS | 10.86 | 8.50 |
| 1000 | Lens 1 | 10.58 | 0.04 | 10.57 | -0.01 | 0.50 | PASS | 10.59 | 8.00 |
| 1000 | Lens 2 | 10.58 | 0.04 | 10.57 | -0.01 | 0.50 | PASS | 10.59 | 7.00 |
| 1000 | H7422 window | 10.58 | 0.04 | 10.57 | -0.01 | 0.50 | PASS | 10.59 | — |
| 1000 | Bore stop (window end) | 10.58 | 0.04 | 10.57 | -0.01 | 0.50 | PASS | 10.59 | — |
| 1000 | Bore stop (PMT end) | 10.40 | 0.04 | 10.40 | +0.00 | 0.50 | PASS | 10.42 | — |
| 1000 | Image plane | 10.40 | 0.04 | 10.40 | +0.00 | 0.50 | PASS | 10.42 | — |
| 1000 | Detector | 7.46 | 0.04 | 7.46 | +0.01 | 0.50 | PASS | 7.44 | 5.00 |
| 1000 | Detector / OBA (Fig. 6c, not tested) | 68.40 | | 68.46 | | | | | 58.00 |

