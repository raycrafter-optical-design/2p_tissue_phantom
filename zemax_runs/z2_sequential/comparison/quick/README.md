# Z2 sequential trace, set `quick`: **PASS**

Each ray's place (where it is stopped, or the detector) in Zemax against RayCrafter. Pass: agreement at least 99.5% and the detector share within 0.5 points (issue #33).

| Design | Verdict | Rays | Place agreement | Detector RayCrafter | Detector Zemax | Δ (points) |
|---|---|---|---|---|---|---|
| zinter_optimised | **PASS** | 2000 | 100.0000% | 0.1950 | 0.1950 | +0.000 |
| zinter_lens2_only | **PASS** | 2000 | 100.0000% | 0.1825 | 0.1825 | +0.000 |
| paraxial_design1 | **PASS** | 2000 | 100.0000% | 0.1225 | 0.1225 | +0.000 |

Reported only (not in the verdict):

- zinter_optimised: 0 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 668 rays past the objective's front in either tracer 100.0000%; detector relative difference +0.00%; first lost surface agreement 100.0000%; largest index difference 8.01e-09; model glass on surfaces none; Zemax warnings: none
- zinter_lens2_only: 0 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 668 rays past the objective's front in either tracer 100.0000%; detector relative difference +0.00%; first lost surface agreement 100.0000%; largest index difference 8.01e-09; model glass on surfaces none; Zemax warnings: none
- paraxial_design1: 0 rays stopped by an error at a surface Zemax's output does not give (no per-surface trace); agreement among the 517 rays past the objective's front in either tracer 100.0000%; detector relative difference +0.00%; first lost surface agreement 100.0000%; largest index difference 0.00e+00; model glass on surfaces none; Zemax warnings: INDX gave 1.0 for the object surface: RayCrafter's index 1.0 is assumed for it
