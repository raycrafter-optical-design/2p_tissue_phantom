# reproduction/

Zinter & Levene (2011) Figs 5a, 5b, 6b, 6c and 7b (simulated) reproduced in RayCrafter
(issues #28, #29). Paper values are **digitised** by eye (±1-2 points). Disagreements are
reported, not tuned away. Every table below is written by the script from the results JSON.

```
uv run python -m reproduction.zinter_levene_design                  # rebuild the .raycrafter
uv run python -m reproduction.reproduce_zinter_levene --quick       # 100 um steps, ~1 min
uv run python -m reproduction.reproduce_zinter_levene               # 25 um steps, 5e5 photons, ~11 min
uv run python -m reproduction.reproduce_zinter_levene --focus patent_wd --no-build   # variant
uv run python -m reproduction.reproduce_zinter_levene --quick --focus fixed --no-build
```

**Set-up (assumptions in bold).** Source plane = tissue top (n 1.335 model glass); 0.1 mm N-BK7
coverslip 0.005 mm behind it; water to the Olympus part (`objectives/.../user_part`, from PR #44;
Ø17.1 back aperture = stop = OBA). Behind the OBA, from `paper/zinter_levene_2011_setup.json`:
Ø38 aperture at 58.45 mm (dichroic), Lens 1 (derived, plano first) at 79.96, LA1805 convex at
175.28, photocathode at 207.54. H7422 recess from #30: front face at 191.24 (7.32 mm behind Lens 2),
**1.0 mm fused-silica window** (glass not stated) Ø10.2 at 197.64, Ø7.2 bore stops at 198.64 and
206.04, Ø5 cathode. **HC125: no recess geometry is known**, bare Ø21 cathode.

**Focus (assumed; coordinator's decision, Rob may override).** **The objective is in focus on the
emitter at every depth.** At depth 0 the water gap (1.969 mm) is the one at which the direct light
from the tissue top leaves the OBA collimated (real rays, least-squares slope against height). At
depth z the objective moves z × n_water / n_tissue towards the sample. The paper does not say how
its model was focused. The variant **"patent WD behind coverslip"** keeps the patent's 2.05 mm of
water behind the coverslip, so the focus sits about 80 um above the emitter. The paper's model may
have had this. Its tables come second. With no refocusing at all (sensitivity, last) everything
fails.

Fig. 5b uses RayCrafter's `scattered_rays_at` at the dichroic's plane. The detector angle test
(#27) is not in the pinned RayCrafter.

<details><summary>More detail</summary>

- Designs 5–7 repeat 1, 3 and 4 with a Ø23 aperture. 8–11 repeat 0, 1, 3 and 4 with a bare Ø5
  cathode (no recess). 12 is Lens 2 only, turned plano first (its rear principal plane at
  f = 30 mm before the cathode). The paper does not say which way round its Lens 2 only was.
- "× T (MgF₂)" multiplies each place behind the objective by the objective's estimated
  transmission (`objective_transmission.py`). This assumes normal incidence and one quarter-wave
  MgF₂ layer at 520 nm on each of the 17 air–glass faces, with cemented and water faces bare. Glass
  absorption comes from RayCrafter. It estimates the paper's model, not the real objective, and is
  probably 1–3 % optimistic. RayCrafter cannot coat an imported lens yet (raycrafter#316); its own
  uncoated value is given beside the estimate. These curves are shown beside the geometric ones,
  never in a verdict (#45; Rob decides).
- Tolerances are the plan's §WP5, and the trend tolerances are in `acceptance.py` and `log.md`
  (proposed, awaiting Rob). Fig. 6c ordering ignores pairs the paper puts within 4 points of each
  other. "Optimised falls < 10 %" fails on a rise and is marked **not discriminating**: the
  digitised curve itself falls 13 %, so the paper fails its own sentence. The rule is kept as the
  plan states it until Rob decides. A digitised range is met if every model value over it is within
  tolerance of the y range.
- Plots: `plots/<mode>_fig_*.png`. Results: `results/zinter_levene_<mode>.json`.

</details>

## Findings

Failures grouped by cause (full run, in focus; all are kept as fails). The numbers are read from
the tables below.

- **The objective's surface loss (#45): 7 fails.** These are the Figs 5a and 6b OBA, Dichroic,
  Lens 1 and Lens 2, which are 5–7 points high. Our shares are geometric. Times the estimated MgF₂
  transmission (T ≈ 0.79), every one is within 2.1 points (extra table). Whether the verdict should
  use × T is Rob's decision.
- **Fig. 5b shape: 3 fails** (Ø38 at 1000 um is 99 % against 87–92 %). Ours is *wider* over 0–3°
  (θ_f = 0 is about 10 points lower), agrees at 2.9°, and has no tail: about 100 % is inside 10°,
  where the paper still has 7–11 % beyond 18°. The paper's tail is probably non-imaged light, for
  example through the flat annulus around the front lens, which the real objective blocks and an
  NSC model needs an absorbing ring for (see #34's absorbing-ring note). Our objective passes
  nothing from more than about 2 mm off axis (the stop and clear semi-diameters from #44).
- **Paths behind the dichroic: Lens 2 only +21, HC125 +28 and Lens 1 only −8, plus the ordering.**
  Our direct light reaches these detectors completely, so the paper's model loses light there in
  something we do not model (HC125 housing or window, more Ø23 stops, a different layout). Lens 2
  turned plano first (design 12) brings Lens 2 only to −7.8 (RMS 6.0), so its orientation matters
  and is not stated. WP6 Z3 (this geometry in Zemax) is the decisive test.
- **The focus (depth 0): Optimised −8.4 at 0 um, and the detector not parallel to the OBA.** In
  focus on the emitter, Optimised is flat with depth (58.6 → 58.1 %), where the paper falls 67 → 58.
  With the variant "patent WD behind coverslip" (focus about 80 um above the emitter), Optimised
  passes (−1.4) and falls 65.6 → 58.9 % (the paper's shape), and the detector runs parallel. But
  Lens 1 only gets worse (−10.4), the Fig. 6b detector fails (+3.4) and the fall (10.3 ± 0.4 %)
  fails the non-discriminating rule. The total is the same, 16 of 30. The paper's model may have had
  this offset. With no refocusing at all, 26 of 30 fail (quick).

What passes: the OFA (all of Figs 5a and 6b), the Fig. 6b detector, No lenses, and the plan's
trends (OFA rise and plateau, OBA peak at about 2 l_s, Lens 2 only halving: 0.49 against 0.42).
"Optimised falls < 10 %" passes but is not discriminating.

## Full run (in focus on the emitter)

<!-- acceptance-full:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_full.json` (full run: 524288 photons a depth in 4 replicates, depths every 25 um; RayCrafter 85b65bd). Paper values are **digitised** (±1-2 points). In focus on the emitter at every depth: in focus on the tissue top (the direct light leaves the OBA collimated), then moved towards the sample by depth x n_water / n_tissue (assumed: the paper does not say; a microscope images the plane it excites). In focus on the tissue top, the water gap is 1.969 mm. **16 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 um | ±3 points | +7.1 | 97.9-146.85 | 0.05 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 um | ±3 points | +6.1 | 146.86-220.29 | 0.07 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 um | ±3 points | +5.5 | 195.8-293.7 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 50 um | ±3 points | +12.2 | 1000 | 0.06 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 75 um | ±3 points | +9.3 | 1000 | 0.02 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 100 um | ±3 points | +7.4 | 1000 | 0.03 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.5 | 200 | 0.06 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.0 | 0 | 0.03 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.1 | 0 | 0.03 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.1 | 0 | 0.03 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | -8.4 | 0 | 0.22 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.4 | 200 | 0.29 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +28.2 | 0 | 0.29 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -7.9 | 0 | 0.26 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 um: Optimised / HC125; 200 um: Optimised / Lens 2 only, Optimised / HC125; 400 um: Optimised / Lens 2 only, Optimised / HC125 |
| **FAIL** | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.6 to 7.9; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OFA, l_s 50 um | ±3 points | +2.0 | 489.5 | 0.13 |  |
| PASS | Fig. 5a OFA, l_s 75 um | ±3 points | +2.0 | 293.72-734.3 | 0.12 |  |
| PASS | Fig. 5a OFA, l_s 100 um | ±3 points | +2.4 | 195.8 | 0.09 |  |
| PASS | Fig. 6b OFA | ±3 points | +1.5 | 200 | 0.08 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.2 | 200 | 0.06 |  |
| PASS | Fig. 6c No lenses | ±6 points | -5.1 | 0 | 0.15 | 4 No lenses |
| PASS (not discriminating) | Optimised falls by < 10 % (relative) over 0-1000 um | 0 <= fall < 10 % |  |  |  | not discriminating: the digitised curve itself fails. Model 58.6 -> 58.1 %, fall 0.8 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +6.1, range 2.7; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.6 l_s, falls 6.9; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.0, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 8.5; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.2, range 1.8; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.8 l_s, falls 9.5; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 um | 1000 um / 0 um in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra, not a verdict (#45):** each place behind the objective times the objective's estimated transmission (single-layer MgF₂ at normal incidence with RayCrafter's glass absorption: T = 0.787; RayCrafter's own value, uncoated, 0.452), and every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees for these).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5a OBA x T (MgF2), l_s 50 um | ±3 points | +1.5 | 97.9-146.85 | 0.04 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 75 um | ±3 points | +1.3 | 146.86-220.29 | 0.06 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 100 um | ±3 points | +1.2 | 195.8-293.7 | 0.03 |  |
| PASS | Fig. 6b OBA x T (MgF2) | ±3 points | +1.1 | 200 | 0.05 |  |
| PASS | Fig. 6b Dichroic x T (MgF2) | ±3 points | +1.0 | 0 | 0.02 |  |
| PASS | Fig. 6b Lens 1 x T (MgF2) | ±3 points | +1.1 | 0 | 0.02 |  |
| PASS | Fig. 6b Lens 2 x T (MgF2) | ±3 points | +2.1 | 0 | 0.02 |  |
| PASS | Fig. 6b Detector x T (MgF2) | ±3 points | -0.9 | 0 | 0.04 |  |
| **FAIL** | Fig. 5b z 0 um, l_s 50 um, every point | ±3 points | -3.5 | 0 | 0.09 |  |
| PASS | Fig. 5b z 0 um, l_s 75 um, every point | ±3 points | -1.9 | 0 | 0.08 |  |
| PASS | Fig. 5b z 0 um, l_s 100 um, every point | ±3 points | +1.8 | 10 | 0.05 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 50 um, every point | ±3 points | +12.0 | 10 | 0.15 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 75 um, every point | ±3 points | -10.0 | 0 | 0.39 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 100 um, every point | ±3 points | -10.5 | 0 | 0.25 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -8.4 | 4.6 | **no** |
| 1 Lens 2 only | Lens 2 only | +21.4 | 18.8 | **no** |
| 2 HC125 | HC125 | +28.2 | 18.1 | **no** |
| 3 Lens 1 only | Lens 1 only | -7.9 | 4.9 | **no** |
| 4 No lenses | No lenses | -5.1 | 2.4 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.4 | 18.8 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -8.4 | 5.7 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | -5.1 | 2.4 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -9.5 | 5.5 | **no** |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.2 | 18.3 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -8.3 | 5.1 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | -5.1 | 2.4 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | -7.8 | 6.0 | **no** |
<!-- acceptance-full:end -->

## Full run: variant "patent WD behind coverslip"

<!-- acceptance-full_patent_wd:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_full_patent_wd.json` (full_patent_wd run: 524288 photons a depth in 4 replicates, depths every 25 um; RayCrafter 85b65bd). Paper values are **digitised** (±1-2 points). Variant 'patent WD behind coverslip': the patent's 2.05 mm of water behind the coverslip at depth 0 (focus about 80 um above the tissue top, which the paper's model may have had), then moved by depth x n_water / n_tissue. In focus on the tissue top, the water gap is 1.969 mm. **16 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 um | ±3 points | +7.1 | 97.9-146.85 | 0.04 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 um | ±3 points | +6.1 | 146.86-220.29 | 0.06 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 um | ±3 points | +5.5 | 195.8-293.7 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 50 um | ±3 points | +12.1 | 1000 | 0.06 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 75 um | ±3 points | +9.3 | 1000 | 0.04 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 100 um | ±3 points | +7.4 | 1000 | 0.02 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.5 | 200 | 0.06 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +4.9 | 0 | 0.03 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.0 | 0 | 0.03 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.0 | 0 | 0.03 |  |
| **FAIL** | Fig. 6b Detector | ±3 points | +3.4 | 200 | 0.05 |  |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.8 | 200 | 0.37 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +28.2 | 0 | 0.35 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -10.4 | 0 | 0.28 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 um: Optimised / HC125; 200 um: Optimised / Lens 2 only, Optimised / HC125; 400 um: Optimised / Lens 2 only, Optimised / HC125 |
| **FAIL** (not discriminating) | Optimised falls by < 10 % (relative) over 0-1000 um | 0 <= fall < 10 % |  |  |  | not discriminating: the digitised curve itself fails. Model 65.6 -> 58.9 %, fall 10.3 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA, l_s 50 um | ±3 points | +0.7 | 489.5 | 0.13 |  |
| PASS | Fig. 5a OFA, l_s 75 um | ±3 points | +0.8 | 293.72-734.3 | 0.13 |  |
| PASS | Fig. 5a OFA, l_s 100 um | ±3 points | +1.3 | 195.8 | 0.10 |  |
| PASS | Fig. 6b OFA | ±3 points | -0.8 | 0 | 0.07 |  |
| PASS | Fig. 6c Optimised | ±6 points | -1.4 | 0 | 0.28 | 0 Optimised (paper) |
| PASS | Fig. 6c No lenses | ±6 points | +4.2 | 400 | 0.12 | 4 No lenses |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +6.0, range 2.7; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 3.1 l_s, falls 6.6; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.9, range 1.6; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 8.2; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.1, range 1.6; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.8 l_s, falls 9.3; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.6 to 6.6; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 um | 1000 um / 0 um in 0.35-0.65 |  |  |  | model 0.50; digitised 0.42 |

**Extra, not a verdict (#45):** each place behind the objective times the objective's estimated transmission (single-layer MgF₂ at normal incidence with RayCrafter's glass absorption: T = 0.787; RayCrafter's own value, uncoated, 0.452), and every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees for these).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5a OBA x T (MgF2), l_s 50 um | ±3 points | +1.5 | 97.9-146.85 | 0.03 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 75 um | ±3 points | +1.3 | 146.86-220.29 | 0.05 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 100 um | ±3 points | +1.2 | 195.8-293.7 | 0.03 |  |
| PASS | Fig. 6b OBA x T (MgF2) | ±3 points | +1.1 | 200 | 0.05 |  |
| PASS | Fig. 6b Dichroic x T (MgF2) | ±3 points | +0.9 | 0 | 0.03 |  |
| PASS | Fig. 6b Lens 1 x T (MgF2) | ±3 points | +1.0 | 0 | 0.03 |  |
| PASS | Fig. 6b Lens 2 x T (MgF2) | ±3 points | +2.0 | 0 | 0.03 |  |
| PASS | Fig. 6b Detector x T (MgF2) | ±3 points | +0.5 | 200 | 0.04 |  |
| PASS | Fig. 5b z 0 um, l_s 50 um, every point | ±3 points | +1.8 | 10 | 0.09 |  |
| PASS | Fig. 5b z 0 um, l_s 75 um, every point | ±3 points | +1.8 | 10 | 0.06 |  |
| PASS | Fig. 5b z 0 um, l_s 100 um, every point | ±3 points | +1.8 | 10 | 0.07 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 50 um, every point | ±3 points | +12.0 | 10 | 0.21 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 75 um, every point | ±3 points | +9.2 | 10 | 0.42 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 100 um, every point | ±3 points | -9.3 | 0 | 0.28 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -1.4 | 0.9 | yes |
| 1 Lens 2 only | Lens 2 only | +21.8 | 19.6 | **no** |
| 2 HC125 | HC125 | +28.2 | 19.2 | **no** |
| 3 Lens 1 only | Lens 1 only | -10.4 | 6.8 | **no** |
| 4 No lenses | No lenses | +4.2 | 2.7 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.8 | 19.6 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -10.9 | 7.8 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +4.2 | 2.7 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -2.2 | 1.2 | yes |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.6 | 19.2 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -10.6 | 7.0 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | +4.2 | 2.7 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +13.6 | 7.1 | **no** |
<!-- acceptance-full_patent_wd:end -->

## Quick run (in focus on the emitter)

<!-- acceptance-quick:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick.json` (quick run: 131072 photons a depth in 4 replicates, depths every 100 um; RayCrafter 85b65bd). Paper values are **digitised** (±1-2 points). In focus on the emitter at every depth: in focus on the tissue top (the direct light leaves the OBA collimated), then moved towards the sample by depth x n_water / n_tissue (assumed: the paper does not say; a microscope images the plane it excites). In focus on the tissue top, the water gap is 1.969 mm. **16 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 um | ±3 points | +7.1 | 97.9-146.85 | 0.07 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 um | ±3 points | +5.9 | 146.86-220.29 | 0.12 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 um | ±3 points | +5.4 | 195.8-293.7 | 0.08 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 50 um | ±3 points | +12.2 | 1000 | 0.10 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 75 um | ±3 points | +9.4 | 1000 | 0.07 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 100 um | ±3 points | +7.2 | 1000 | 0.07 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.4 | 200 | 0.09 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.1 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.2 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.2 | 0 | 0.07 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | -8.5 | 0 | 0.62 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.4 | 200 | 0.48 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +28.2 | 0 | 0.39 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -7.9 | 0 | 0.56 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 um: Optimised / HC125; 200 um: Optimised / Lens 2 only, Optimised / HC125; 400 um: Optimised / Lens 2 only, Optimised / HC125; 600 um: Optimised / Lens 2 only |
| **FAIL** | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.5 to 7.8; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OFA, l_s 50 um | ±3 points | +1.9 | 489.5 | 0.17 |  |
| PASS | Fig. 5a OFA, l_s 75 um | ±3 points | +2.0 | 293.72-734.3 | 0.25 |  |
| PASS | Fig. 5a OFA, l_s 100 um | ±3 points | +2.3 | 195.8 | 0.16 |  |
| PASS | Fig. 6b OFA | ±3 points | +1.6 | 800 | 0.18 |  |
| PASS | Fig. 6b Detector | ±3 points | +2.1 | 200 | 0.11 |  |
| PASS | Fig. 6c No lenses | ±6 points | -5.2 | 0 | 0.11 | 4 No lenses |
| PASS (not discriminating) | Optimised falls by < 10 % (relative) over 0-1000 um | 0 <= fall < 10 % |  |  |  | not discriminating: the digitised curve itself fails. Model 58.5 -> 58.3 %, fall 0.3 ± 0.6 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.8, range 2.9; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 7.0; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.6, range 1.8; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 8.3; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.1, range 1.6; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 9.2; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 um | 1000 um / 0 um in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra, not a verdict (#45):** each place behind the objective times the objective's estimated transmission (single-layer MgF₂ at normal incidence with RayCrafter's glass absorption: T = 0.787; RayCrafter's own value, uncoated, 0.452), and every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees for these).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5a OBA x T (MgF2), l_s 50 um | ±3 points | +1.5 | 97.9-146.85 | 0.05 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 75 um | ±3 points | +1.1 | 146.86-220.29 | 0.10 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 100 um | ±3 points | +1.0 | 195.8-293.7 | 0.06 |  |
| PASS | Fig. 6b OBA x T (MgF2) | ±3 points | +1.0 | 200 | 0.07 |  |
| PASS | Fig. 6b Dichroic x T (MgF2) | ±3 points | +1.1 | 0 | 0.06 |  |
| PASS | Fig. 6b Lens 1 x T (MgF2) | ±3 points | +1.2 | 0 | 0.06 |  |
| PASS | Fig. 6b Lens 2 x T (MgF2) | ±3 points | +2.2 | 0 | 0.06 |  |
| PASS | Fig. 6b Detector x T (MgF2) | ±3 points | -0.8 | 0 | 0.09 |  |
| **FAIL** | Fig. 5b z 0 um, l_s 50 um, every point | ±3 points | -3.3 | 0 | 0.08 |  |
| PASS | Fig. 5b z 0 um, l_s 75 um, every point | ±3 points | -1.9 | 0 | 0.22 |  |
| PASS | Fig. 5b z 0 um, l_s 100 um, every point | ±3 points | +1.8 | 10 | 0.25 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 50 um, every point | ±3 points | +12.2 | 10 | 0.49 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 75 um, every point | ±3 points | -9.6 | 0 | 0.71 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 100 um, every point | ±3 points | -10.5 | 0 | 0.26 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -8.5 | 4.7 | **no** |
| 1 Lens 2 only | Lens 2 only | +21.4 | 18.8 | **no** |
| 2 HC125 | HC125 | +28.2 | 18.2 | **no** |
| 3 Lens 1 only | Lens 1 only | -7.9 | 4.8 | **no** |
| 4 No lenses | No lenses | -5.2 | 2.5 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.4 | 18.8 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -8.4 | 5.7 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | -5.2 | 2.5 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -9.5 | 5.6 | **no** |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.2 | 18.3 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -8.2 | 5.1 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | -5.2 | 2.5 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | -7.9 | 6.0 | **no** |
<!-- acceptance-quick:end -->

## Quick run: variant "patent WD behind coverslip"

<!-- acceptance-quick_patent_wd:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick_patent_wd.json` (quick_patent_wd run: 131072 photons a depth in 4 replicates, depths every 100 um; RayCrafter 85b65bd). Paper values are **digitised** (±1-2 points). Variant 'patent WD behind coverslip': the patent's 2.05 mm of water behind the coverslip at depth 0 (focus about 80 um above the tissue top, which the paper's model may have had), then moved by depth x n_water / n_tissue. In focus on the tissue top, the water gap is 1.969 mm. **15 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OBA, l_s 50 um | ±3 points | +6.9 | 97.9-146.85 | 0.07 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 um | ±3 points | +5.9 | 146.86-220.29 | 0.11 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 um | ±3 points | +5.4 | 195.8-293.7 | 0.08 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 50 um | ±3 points | +12.2 | 1000 | 0.11 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 75 um | ±3 points | +9.3 | 1000 | 0.07 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 100 um | ±3 points | +7.3 | 1000 | 0.06 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +5.4 | 200 | 0.11 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.0 | 0 | 0.08 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.1 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.1 | 0 | 0.07 |  |
| **FAIL** | Fig. 6b Detector | ±3 points | +3.4 | 200 | 0.11 |  |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.8 | 200 | 0.53 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +28.1 | 0 | 0.42 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -10.3 | 0 | 0.44 | 3 Lens 1 only |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 um: Optimised / HC125; 200 um: Optimised / Lens 2 only, Optimised / HC125; 400 um: Optimised / Lens 2 only, Optimised / HC125 |
| PASS | Fig. 5a OFA, l_s 50 um | ±3 points | -0.8 | 97.9 | 0.12 |  |
| PASS | Fig. 5a OFA, l_s 75 um | ±3 points | +0.8 | 293.72-734.3 | 0.25 |  |
| PASS | Fig. 5a OFA, l_s 100 um | ±3 points | +1.1 | 195.8 | 0.15 |  |
| PASS | Fig. 6b OFA | ±3 points | -0.8 | 0 | 0.18 |  |
| PASS | Fig. 6c Optimised | ±6 points | -1.5 | 0 | 0.52 | 0 Optimised (paper) |
| PASS | Fig. 6c No lenses | ±6 points | +4.3 | 400 | 0.22 | 4 No lenses |
| PASS (not discriminating) | Optimised falls by < 10 % (relative) over 0-1000 um | 0 <= fall < 10 % |  |  |  | not discriminating: the digitised curve itself fails. Model 65.5 -> 59.2 %, fall 9.7 ± 0.6 %; digitised 67 -> 58 %, fall 13.4 % |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +5.6, range 2.9; digitised rise +7.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.5; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.4, range 1.9; digitised rise +4.0, range 1.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.7 l_s, falls 8.0; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +3.9, range 1.3; digitised rise +2.0, range 1.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 9.1; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 4.5 to 6.6; digitised 4.0 to 4.5 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 um | 1000 um / 0 um in 0.35-0.65 |  |  |  | model 0.51; digitised 0.42 |

**Extra, not a verdict (#45):** each place behind the objective times the objective's estimated transmission (single-layer MgF₂ at normal incidence with RayCrafter's glass absorption: T = 0.787; RayCrafter's own value, uncoated, 0.452), and every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees for these).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5a OBA x T (MgF2), l_s 50 um | ±3 points | +1.4 | 97.9-146.85 | 0.06 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 75 um | ±3 points | +1.1 | 146.86-220.29 | 0.09 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 100 um | ±3 points | +1.1 | 195.8-293.7 | 0.06 |  |
| PASS | Fig. 6b OBA x T (MgF2) | ±3 points | +1.1 | 200 | 0.09 |  |
| PASS | Fig. 6b Dichroic x T (MgF2) | ±3 points | +1.0 | 0 | 0.06 |  |
| PASS | Fig. 6b Lens 1 x T (MgF2) | ±3 points | +1.1 | 0 | 0.06 |  |
| PASS | Fig. 6b Lens 2 x T (MgF2) | ±3 points | +2.1 | 0 | 0.06 |  |
| PASS | Fig. 6b Detector x T (MgF2) | ±3 points | +0.4 | 200 | 0.09 |  |
| PASS | Fig. 5b z 0 um, l_s 50 um, every point | ±3 points | +1.8 | 10 | 0.13 |  |
| PASS | Fig. 5b z 0 um, l_s 75 um, every point | ±3 points | +1.8 | 10 | 0.24 |  |
| PASS | Fig. 5b z 0 um, l_s 100 um, every point | ±3 points | +1.8 | 10 | 0.22 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 50 um, every point | ±3 points | +12.1 | 10 | 0.43 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 75 um, every point | ±3 points | +9.3 | 10 | 0.69 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 100 um, every point | ±3 points | -9.3 | 0 | 0.39 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | -1.5 | 0.9 | yes |
| 1 Lens 2 only | Lens 2 only | +21.8 | 19.7 | **no** |
| 2 HC125 | HC125 | +28.1 | 19.2 | **no** |
| 3 Lens 1 only | Lens 1 only | -10.3 | 6.8 | **no** |
| 4 No lenses | No lenses | +4.3 | 2.8 | yes |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.8 | 19.7 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -10.8 | 7.7 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +4.3 | 2.8 | yes |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | -2.3 | 1.3 | yes |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.5 | 19.3 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -10.6 | 7.0 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | +4.3 | 2.8 | yes |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +13.5 | 7.1 | **no** |
<!-- acceptance-quick_patent_wd:end -->

## Sensitivity: no refocusing, in focus on the tissue top (quick)

<!-- acceptance-quick_fixed_focus:start -->
Generated by `reproduce_zinter_levene.py` from `results/zinter_levene_quick_fixed_focus.json` (quick_fixed_focus run: 131072 photons a depth in 4 replicates, depths every 100 um; RayCrafter 85b65bd). Paper values are **digitised** (±1-2 points). Sensitivity: in focus on the tissue top at every depth (no refocusing). In focus on the tissue top, the water gap is 1.969 mm. **26 of 30 checks fail.**

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| **FAIL** | Fig. 5a OFA, l_s 50 um | ±3 points | -4.9 | 195.8-489.5 | 0.13 |  |
| **FAIL** | Fig. 5a OBA, l_s 50 um | ±3 points | +6.8 | 97.9-146.85 | 0.12 |  |
| **FAIL** | Fig. 5a OFA, l_s 75 um | ±3 points | -7.3 | 293.72-734.3 | 0.26 |  |
| **FAIL** | Fig. 5a OBA, l_s 75 um | ±3 points | +5.4 | 146.86-220.29 | 0.13 |  |
| **FAIL** | Fig. 5a OFA, l_s 100 um | ±3 points | -8.1 | 391.6-979 | 0.16 |  |
| **FAIL** | Fig. 5a OBA, l_s 100 um | ±3 points | +4.8 | 0 | 0.08 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 50 um | ±3 points | +12.2 | 1000 | 0.05 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 75 um | ±3 points | +9.2 | 1000 | 0.07 |  |
| **FAIL** | Fig. 5b Ø38 at 1000 um, l_s 100 um | ±3 points | +7.3 | 1000 | 0.07 |  |
| **FAIL** | Fig. 6b OFA | ±3 points | -7.3 | 1000 | 0.17 |  |
| **FAIL** | Fig. 6b OBA | ±3 points | +4.8 | 0 | 0.12 |  |
| **FAIL** | Fig. 6b Dichroic | ±3 points | +5.1 | 0 | 0.05 |  |
| **FAIL** | Fig. 6b Lens 1 | ±3 points | +5.2 | 0 | 0.06 |  |
| **FAIL** | Fig. 6b Lens 2 | ±3 points | +6.2 | 0 | 0.06 |  |
| **FAIL** | Fig. 6b Detector | ±3 points | +5.6 | 200 | 0.13 |  |
| **FAIL** | Fig. 6c Optimised | ±6 points | +15.3 | 400 | 0.43 | 0 Optimised (paper) |
| **FAIL** | Fig. 6c Lens 2 only | ±6 points | +21.2 | 0 | 0.33 | 1 Lens 2 only |
| **FAIL** | Fig. 6c HC125 | ±6 points | +28.2 | 0 | 0.38 | 2 HC125 |
| **FAIL** | Fig. 6c Lens 1 only | ±6 points | -12.7 | 400 | 0.38 | 3 Lens 1 only |
| **FAIL** | Fig. 6c No lenses | ±6 points | +22.3 | 200 | 0.35 | 4 No lenses |
| **FAIL** | Fig. 6c ordering of the five configurations | same order (paper gaps < 4 points tied) |  |  |  | 0 um: Optimised / HC125; 200 um: Optimised / Lens 2 only, Lens 1 only / No lenses; 400 um: Lens 1 only / No lenses |
| **FAIL** (not discriminating) | Optimised falls by < 10 % (relative) over 0-1000 um | 0 <= fall < 10 % |  |  |  | not discriminating: the digitised curve itself fails. Model 58.5 -> 69.8 %, fall -19.3 ± 0.7 %; digitised 67 -> 58 %, fall 13.4 % |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 50 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +4.1, range 3.3; digitised rise +7.0, range 1.5 |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 75 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +2.4, range 5.2; digitised rise +4.0, range 1.0 |
| **FAIL** | Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 um | rise >= 1, plateau range <= 3 points |  |  |  | model rise +1.5, range 6.9; digitised rise +2.0, range 1.5 |
| **FAIL** | Fig. 6b detector parallel to the OBA | OBA - detector varies <= 3 points |  |  |  | model OBA - detector 2.9 to 7.8; digitised 4.0 to 4.5 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 50 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 2.0 l_s, falls 6.4; digitised peak at 2.5 l_s, falls 4.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 75 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.4 l_s, falls 8.1; digitised peak at 2.5 l_s, falls 5.0 |
| PASS | Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s 100 um | peak at 1-4 l_s, fall to 10 l_s >= 1 points |  |  |  | model peak at 1.0 l_s, falls 9.2; digitised peak at 2.5 l_s, falls 6.0 |
| PASS | Fig. 6c Lens 2 only roughly halves over 0-1000 um | 1000 um / 0 um in 0.35-0.65 |  |  |  | model 0.49; digitised 0.42 |

**Extra, not a verdict (#45):** each place behind the objective times the objective's estimated transmission (single-layer MgF₂ at normal incidence with RayCrafter's glass absorption: T = 0.787; RayCrafter's own value, uncoated, 0.452), and every digitised Fig. 5b point (the 'at depth' column is theta_f in degrees for these).

| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE (points) | Detail |
|---|---|---|---|---|---|---|
| PASS | Fig. 5a OBA x T (MgF2), l_s 50 um | ±3 points | +1.3 | 97.9-146.85 | 0.10 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 75 um | ±3 points | +0.9 | 0 | 0.10 |  |
| PASS | Fig. 5a OBA x T (MgF2), l_s 100 um | ±3 points | +0.8 | 0 | 0.06 |  |
| PASS | Fig. 6b OBA x T (MgF2) | ±3 points | -1.2 | 600 | 0.10 |  |
| PASS | Fig. 6b Dichroic x T (MgF2) | ±3 points | +1.1 | 0 | 0.04 |  |
| PASS | Fig. 6b Lens 1 x T (MgF2) | ±3 points | +1.2 | 0 | 0.04 |  |
| PASS | Fig. 6b Lens 2 x T (MgF2) | ±3 points | +2.2 | 0 | 0.04 |  |
| PASS | Fig. 6b Detector x T (MgF2) | ±3 points | +2.1 | 200 | 0.10 |  |
| **FAIL** | Fig. 5b z 0 um, l_s 50 um, every point | ±3 points | -3.3 | 0 | 0.08 |  |
| PASS | Fig. 5b z 0 um, l_s 75 um, every point | ±3 points | -1.9 | 0 | 0.22 |  |
| PASS | Fig. 5b z 0 um, l_s 100 um, every point | ±3 points | +1.8 | 10 | 0.25 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 50 um, every point | ±3 points | +12.0 | 10 | 0.74 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 75 um, every point | ±3 points | +9.1 | 10 | 0.23 |  |
| **FAIL** | Fig. 5b z 1000 um, l_s 100 um, every point | ±3 points | +7.2 | 10 | 0.45 |  |

**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).

| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |
|---|---|---|---|---|
| 0 Optimised (paper) | Optimised | +15.3 | 12.9 | **no** |
| 1 Lens 2 only | Lens 2 only | +21.2 | 18.9 | **no** |
| 2 HC125 | HC125 | +28.2 | 18.5 | **no** |
| 3 Lens 1 only | Lens 1 only | -12.7 | 10.8 | **no** |
| 4 No lenses | No lenses | +22.3 | 12.9 | **no** |
| 5 Lens 2 only, Ø23 aperture (sensitivity) | Lens 2 only | +21.2 | 18.9 | **no** |
| 6 Lens 1 only, Ø23 aperture (sensitivity) | Lens 1 only | -13.7 | 12.0 | **no** |
| 7 No lenses, Ø23 aperture (sensitivity) | No lenses | +22.3 | 12.9 | **no** |
| 8 Optimised, bare Ø5 cathode (sensitivity) | Optimised | +14.6 | 12.2 | **no** |
| 9 Lens 2 only, bare Ø5 cathode (sensitivity) | Lens 2 only | +21.1 | 18.6 | **no** |
| 10 Lens 1 only, bare Ø5 cathode (sensitivity) | Lens 1 only | -12.7 | 10.9 | **no** |
| 11 No lenses, bare Ø5 cathode (sensitivity) | No lenses | +22.4 | 12.8 | **no** |
| 12 Lens 2 only, plano first (sensitivity) | Lens 2 only | +14.8 | 8.2 | **no** |
<!-- acceptance-quick_fixed_focus:end -->
