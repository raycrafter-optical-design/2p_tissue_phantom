# Z2 sequential trace, set `full_model_glass`: **FAIL**

Each ray's place (where it is stopped, or the detector) in Zemax against RayCrafter. Pass: agreement at least 99.5% and the detector share within 0.5 points (issue #33).

| Design | Verdict | Rays | Place agreement | Detector RayCrafter | Detector Zemax | Δ (points) |
|---|---|---|---|---|---|---|
| zinter_optimised | **FAIL** | 47759 | 98.9133% | 0.2008 | 0.2008 | +0.000 |
| zinter_lens2_only | **FAIL** | 47759 | 94.3780% | 0.1808 | 0.1808 | +0.000 |
| paraxial_design1 | **FAIL** | 35343 | 98.3024% | 0.1227 | 0.1227 | +0.000 |

Reported only (not in the verdict):

- zinter_optimised: 519 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 15929 rays past the objective's front in either tracer 96.7418%; detector relative difference +0.00%; first lost surface agreement 98.9133%; largest index difference 9.67e-13; model glass on surfaces [0, 1, 2, 3, 4, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 23, 24, 26, 27, 31, 33, 35]; Zemax warnings: none
- zinter_lens2_only: 2685 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 15929 rays past the objective's front in either tracer 83.1440%; detector relative difference +0.00%; first lost surface agreement 94.3780%; largest index difference 9.67e-13; model glass on surfaces [0, 1, 2, 3, 4, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 23, 24, 26, 27, 31, 33]; Zemax warnings: none
- paraxial_design1: 600 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 9217 rays past the objective's front in either tracer 93.4903%; detector relative difference +0.00%; first lost surface agreement 98.3024%; largest index difference 6.03e-13; model glass on surfaces [4, 5, 9]; Zemax warnings: INDX gave 1.0 for the object surface: RayCrafter's index 1.0 is assumed for it

## zinter_optimised: disagreements (RayCrafter → Zemax)

- 519 rays: inside the objective (past its front, lost before the OBA) → stopped by a ray error at a surface Zemax's output does not give

## zinter_lens2_only: disagreements (RayCrafter → Zemax)

- 2166 rays: element 12: Lens 2 (LA1805-A) → stopped by a ray error at a surface Zemax's output does not give
- 519 rays: inside the objective (past its front, lost before the OBA) → stopped by a ray error at a surface Zemax's output does not give

## paraxial_design1: disagreements (RayCrafter → Zemax)

- 598 rays: element 6: L2 ACL2520U-A (1" asphere) → stopped by a ray error at a surface Zemax's output does not give
- 2 rays: objective front surface (not at the OFA) → stopped by a ray error at a surface Zemax's output does not give
