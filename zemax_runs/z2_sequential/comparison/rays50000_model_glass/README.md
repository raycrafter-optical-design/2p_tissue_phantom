# Z2 sequential trace, set `rays50000_model_glass`: **PASS**

Each ray's place (where it is stopped, or the detector) in Zemax against RayCrafter. Pass: agreement at least 99.5% and the detector share within 0.5 points (issue #33).

| Design | Verdict | Rays | Place agreement | Detector RayCrafter | Detector Zemax | Δ (points) |
|---|---|---|---|---|---|---|
| zinter_optimised | **PASS** | 47759 | 100.0000% | 0.2008 | 0.2008 | +0.000 |
| zinter_lens2_only | **PASS** | 47759 | 100.0000% | 0.1808 | 0.1808 | +0.000 |
| paraxial_design1 | **PASS** | 35343 | 99.9943% | 0.1227 | 0.1227 | +0.000 |

Reported only (not in the verdict):

- zinter_optimised: 0 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 15929 rays past the objective's front in either tracer 100.0000%; detector relative difference +0.00%; first lost surface agreement 100.0000%; largest index difference 9.67e-13; model glass on surfaces [0, 1, 2, 3, 4, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 23, 24, 26, 27, 31, 33, 35]; Zemax warnings: none
- zinter_lens2_only: 0 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 15929 rays past the objective's front in either tracer 100.0000%; detector relative difference +0.00%; first lost surface agreement 100.0000%; largest index difference 9.67e-13; model glass on surfaces [0, 1, 2, 3, 4, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 23, 24, 26, 27, 31, 33]; Zemax warnings: none
- paraxial_design1: 0 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 9217 rays past the objective's front in either tracer 99.9783%; detector relative difference +0.00%; first lost surface agreement 99.9943%; largest index difference 6.03e-13; model glass on surfaces [4, 5, 9]; Zemax warnings: INDX gave 1.0 for the object surface: RayCrafter's index 1.0 is assumed for it

## paraxial_design1: disagreements (RayCrafter → Zemax)

- 2 rays: objective front surface (not at the OFA) → element 3: L1 AC508-100-A (2")
