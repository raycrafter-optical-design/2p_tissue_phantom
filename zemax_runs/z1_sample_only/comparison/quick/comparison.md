# Z1 comparison, set `quick`: Zemax NSC against RayCrafter Stage A

**VERDICT: PASS.** 4 grid points compared of 4 expected, 0 failed.


RayCrafter commit `fad9b4a11a`, 8 replicates of the Zemax photon count (seeds 0 up). Tolerance, decided (log.md): fractions 4 x combined SE with a floor of 0.5 points of emitted; distributions KS distance D at the same tail probability with a floor of 0.02.

## Fractions of the emitted power

| point | quantity | Zemax | RayCrafter | difference | sigma | tolerance | verdict |
|---|---|---|---|---|---|---|---|
| fresnel, l_s 97.9 um, depth 0 um | escape fraction | 0.8248 +- 0.0016 | 0.8262 +- 0.0006 | +0.0013 | 0.8 | 0.0068 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 0 um | inside NA 0.95 cone | 0.3209 +- 0.0020 | 0.3197 +- 0.0007 | -0.0012 | 0.6 | 0.0084 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2464 +- 0.0019 | 0.2462 +- 0.0007 | -0.0002 | 0.1 | 0.0079 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2361 +- 0.0018 | 0.2361 +- 0.0007 | -0.0001 | 0.0 | 0.0078 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 400 um | escape fraction | 0.7312 +- 0.0019 | 0.7308 +- 0.0009 | -0.0004 | 0.2 | 0.0085 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 400 um | inside NA 0.95 cone | 0.3927 +- 0.0021 | 0.3955 +- 0.0011 | +0.0029 | 1.2 | 0.0097 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.2920 +- 0.0020 | 0.2928 +- 0.0009 | +0.0008 | 0.4 | 0.0089 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.2817 +- 0.0020 | 0.2820 +- 0.0009 | +0.0004 | 0.2 | 0.0088 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 0 um | escape fraction | 0.8529 +- 0.0016 | 0.8532 +- 0.0006 | +0.0004 | 0.2 | 0.0067 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | inside NA 0.95 cone | 0.2922 +- 0.0020 | 0.2930 +- 0.0007 | +0.0009 | 0.4 | 0.0086 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2328 +- 0.0019 | 0.2328 +- 0.0007 | -0.0000 | 0.0 | 0.0080 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2225 +- 0.0019 | 0.2230 +- 0.0007 | +0.0005 | 0.3 | 0.0079 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 400 um | escape fraction | 0.7410 +- 0.0020 | 0.7424 +- 0.0011 | +0.0015 | 0.7 | 0.0089 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | inside NA 0.95 cone | 0.3881 +- 0.0022 | 0.3917 +- 0.0009 | +0.0037 | 1.5 | 0.0095 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.2922 +- 0.0020 | 0.2920 +- 0.0008 | -0.0003 | 0.1 | 0.0087 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.2812 +- 0.0020 | 0.2812 +- 0.0008 | -0.0001 | 0.0 | 0.0086 (sigma) | variant, pass |

## Distributions (KS distance D between the CDFs)

| point | quantity | D | tolerance | median Zemax / RayCrafter | p90 Zemax / RayCrafter | verdict |
|---|---|---|---|---|---|---|
| fresnel, l_s 97.9 um, depth 0 um | radius at tissue top (um) | 0.0026 (at 1059) | 0.0200 (floor) | 64.5 / 65 | 2816 / 2795 | pass |
| fresnel, l_s 97.9 um, depth 0 um | polar angle in water (deg) | 0.0042 (at 55.44) | 0.0200 (floor) | 52.17 / 52.35 | 76.59 / 76.68 | pass |
| fresnel, l_s 97.9 um, depth 400 um | radius at tissue top (um) | 0.0057 (at 683.5) | 0.0200 (floor) | 1052 / 1042 | 3504 / 3504 | pass |
| fresnel, l_s 97.9 um, depth 400 um | polar angle in water (deg) | 0.0062 (at 52.72) | 0.0200 (floor) | 43.33 / 43.2 | 67.03 / 66.82 | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | radius at tissue top (um) | 0.0028 (at 2114) | 0.0200 (floor) | 53 / 53 | 2485 / 2501 | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | polar angle in water (deg) | 0.0025 (at 66.5) | 0.0200 (floor) | 56.2 / 56.12 | 81.9 / 81.84 | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | radius at tissue top (um) | 0.0056 (at 1370) | 0.0200 (floor) | 1018 / 1027 | 3435 / 3451 | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | polar angle in water (deg) | 0.0049 (at 51.16) | 0.0200 (floor) | 44.06 / 43.87 | 68.53 / 68.4 | pass |

## Zemax-side differences (stated, not copied; Rob decides)

- fresnel mode only: each Zemax ray has a definite random polarisation, RayCrafter uses the s/p mean at each face (equal in expectation); N-BK7 absorbs about 2e-4 per mm in OpticStudio, RayCrafter's coverslip absorbs nothing.
- OpticStudio cuts a ray at 4000 intersections (a bulk scatter counts as one); the share of power this affects is in each run's meta.json and shown as a warning when above 1 %.
- Edge footprint: RayCrafter counts photons that leave the tissue top near the box edge. In Zemax those leave through the coverslip's side (0.02 to 0.09 % of emitted) or miss the 10 mm detector (0.03 to 0.13 %; the reviewer's estimate from RayCrafter's rays).

## What this comparison can and cannot see

- The floors set every tolerance on the planned grid: the escape fraction is at least about 0.6, so the KS limit D_4sigma is about 0.013 on the quick grid and 0.004 on the full grid (the floor is 0.02), and 4 x SE of a fraction is about 0.8 points on quick and below the 0.5-point floor on full. Noise alone fails nothing; a real difference has to exceed the floors. Reviewer's checks of what that detects (RayCrafter against itself, 200 000 photons): radius scaled by 5 % gives D = 0.018 at depth 400 (passes) and 0.041 at depth 0 (fails); polar angle shifted by 1 degree gives D = 0.020 (borderline) and by 2 degrees 0.037 (fails); g from 0.9254 to 0.90 moves the escape fraction by 1.8 to 3 points (caught) but the radius D only to 0.017 to 0.021; l_s changed by 10 % moves the escape fraction by 0.8 to 1.3 points (caught) and the radius D by less than 0.008.
- In this stack (tissue 1.335, water 1.33588, N-BK7 1.52016) nothing is totally internally reflected, so Z1 does not test RayCrafter's total-internal-reflection branch in either mode (a point for Z2 and Z3).

<details><summary>More detail: what is compared</summary>

Zemax rows are the segments that hit the detector in the water, 0.02 mm above the coverslip. RayCrafter's escaped photons are carried through the coverslip and water (Snell's law, straight rays) to the same plane. Radius is taken at the tissue top by carrying the Zemax rays back the same way. Angles are in the water, where Zemax records them. The OFA is the share crossing a O4.4 mm disc at the objective's front vertex, the rays straight through the water. The objective is in focus on the emitter, as in the WP5 reproduction: the water gap above the coverslip is 1.9694 mm at depth 0 (read from `reproduction/results/`) less depth x n_water / n_tissue (here 1.9694 mm for the first point). The labelled variant uses the patent's 2.05 mm at depth 0 with the same shift. The plan's NA 0.95 cone is `n sin(theta) <= 0.95` in the water. The error of a Zemax fraction is the spread of its per-ray power; RayCrafter's is the larger of the binomial and the replicate error. Distributions are binned (0.5 um, 0.01 degree), so D is the largest difference at the bin edges, short of the exact KS distance by at most the largest bin's share of either sample.

</details>
