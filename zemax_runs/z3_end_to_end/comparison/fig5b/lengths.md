# Fig. 5b at three scattering lengths and two depths: Zemax's rays, by what the objective's rims do (#111)

**No treatment of the rims matches the paper at every circle, depth and scattering length, which is #111's criterion for an explanation. Not a verdict: the Fig. 5b checks stand as they are.**

- clear glass rims (every ray inside the Ø17.1 back aperture): 13 of 24 points within ±3; worst -16.7 points (l_s 100, 1000 µm, Ø17.1).
- imaging path only (as RayCrafter traces): 14 of 24 points within ±3; worst +12.2 points (l_s 50, 1000 µm, Ø38).

Zemax: share of the treatment's own back-aperture light that is inside each circle 58.45 mm behind the back aperture (percent). The denominator differs between treatments: "Back aperture" is its size, in percent of the emitted light (the paper's digitised Fig. 6b has 14 % at the surface and 9 % at 1000 µm for l_s 100, with its coatings; this model has no surface losses). Paper values are **digitised** (±2 points); at the surface the paper gives one curve for all three lengths. l_s is the paper's nominal value; the traced values are 48.95, 73.43 and 97.9 µm. 500 000 rays a run, one seed. The rims' shape and clear glass are this project's choices, not the patent's or the paper's.

| l_s (µm) | Depth (µm) | Rims | θ_f | Circle | Back aperture | Zemax | SE | Paper (digitised) | Zemax − paper | Within |
|---|---|---|---|---|---|---|---|---|---|---|
| 50 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 0° | Ø17.1 | 22.9 | 84.0 | 0.1 | 91 | -7.0 | no |
| 50 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 2.9° | Ø23 | 22.9 | 91.4 | 0.1 | 95 | -3.6 | no |
| 50 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 10° | Ø38 | 22.9 | 97.1 | 0.0 | 98 | -0.9 | yes |
| 50 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 18° | Ø55.1 | 22.9 | 97.8 | 0.0 | 98.5 | -0.7 | yes |
| 50 | 0 | imaging path only (as RayCrafter traces) | 0° | Ø17.1 | 21.8 | 87.3 | 0.1 | 91 | -3.7 | no |
| 50 | 0 | imaging path only (as RayCrafter traces) | 2.9° | Ø23 | 21.8 | 94.7 | 0.1 | 95 | -0.3 | yes |
| 50 | 0 | imaging path only (as RayCrafter traces) | 10° | Ø38 | 21.8 | 99.8 | 0.0 | 98 | +1.8 | yes |
| 50 | 0 | imaging path only (as RayCrafter traces) | 18° | Ø55.1 | 21.8 | 100.0 | 0.0 | 98.5 | +1.5 | yes |
| 50 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 0° | Ø17.1 | 13.8 | 40.0 | 0.2 | 56 | -16.0 | no |
| 50 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 2.9° | Ø23 | 13.8 | 62.9 | 0.2 | 73 | -10.1 | no |
| 50 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 10° | Ø38 | 13.8 | 88.9 | 0.1 | 87 | +1.9 | yes |
| 50 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 18° | Ø55.1 | 13.8 | 93.1 | 0.1 | 89 | +4.1 | no |
| 50 | 1000 | imaging path only (as RayCrafter traces) | 0° | Ø17.1 | 10.1 | 46.6 | 0.2 | 56 | -9.4 | no |
| 50 | 1000 | imaging path only (as RayCrafter traces) | 2.9° | Ø23 | 10.1 | 73.6 | 0.2 | 73 | +0.6 | yes |
| 50 | 1000 | imaging path only (as RayCrafter traces) | 10° | Ø38 | 10.1 | 99.2 | 0.0 | 87 | +12.2 | no |
| 50 | 1000 | imaging path only (as RayCrafter traces) | 18° | Ø55.1 | 10.1 | 100.0 | 0.0 | 89 | +11.0 | no |
| 75 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 0° | Ø17.1 | 20.5 | 85.8 | 0.1 | 91 | -5.2 | no |
| 75 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 2.9° | Ø23 | 20.5 | 92.1 | 0.1 | 95 | -2.9 | yes |
| 75 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 10° | Ø38 | 20.5 | 97.2 | 0.1 | 98 | -0.8 | yes |
| 75 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 18° | Ø55.1 | 20.5 | 97.8 | 0.0 | 98.5 | -0.7 | yes |
| 75 | 0 | imaging path only (as RayCrafter traces) | 0° | Ø17.1 | 19.6 | 89.0 | 0.1 | 91 | -2.0 | yes |
| 75 | 0 | imaging path only (as RayCrafter traces) | 2.9° | Ø23 | 19.6 | 95.3 | 0.1 | 95 | +0.3 | yes |
| 75 | 0 | imaging path only (as RayCrafter traces) | 10° | Ø38 | 19.6 | 99.8 | 0.0 | 98 | +1.8 | yes |
| 75 | 0 | imaging path only (as RayCrafter traces) | 18° | Ø55.1 | 19.6 | 100.0 | 0.0 | 98.5 | +1.5 | yes |
| 75 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 0° | Ø17.1 | 13.6 | 45.6 | 0.2 | 62 | -16.4 | no |
| 75 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 2.9° | Ø23 | 13.6 | 67.5 | 0.2 | 78 | -10.5 | no |
| 75 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 10° | Ø38 | 13.6 | 90.4 | 0.1 | 90 | +0.4 | yes |
| 75 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 18° | Ø55.1 | 13.6 | 94.0 | 0.1 | 91 | +3.0 | yes |
| 75 | 1000 | imaging path only (as RayCrafter traces) | 0° | Ø17.1 | 10.5 | 52.1 | 0.2 | 62 | -9.9 | no |
| 75 | 1000 | imaging path only (as RayCrafter traces) | 2.9° | Ø23 | 10.5 | 77.5 | 0.2 | 78 | -0.5 | yes |
| 75 | 1000 | imaging path only (as RayCrafter traces) | 10° | Ø38 | 10.5 | 99.3 | 0.0 | 90 | +9.3 | no |
| 75 | 1000 | imaging path only (as RayCrafter traces) | 18° | Ø55.1 | 10.5 | 100.0 | 0.0 | 91 | +9.0 | no |
| 100 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 0° | Ø17.1 | 19.2 | 87.3 | 0.1 | 91 | -3.7 | no |
| 100 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 2.9° | Ø23 | 19.2 | 92.9 | 0.1 | 95 | -2.1 | yes |
| 100 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 10° | Ø38 | 19.2 | 97.3 | 0.1 | 98 | -0.7 | yes |
| 100 | 0 | clear glass rims (every ray inside the Ø17.1 back aperture) | 18° | Ø55.1 | 19.2 | 97.8 | 0.0 | 98.5 | -0.7 | yes |
| 100 | 0 | imaging path only (as RayCrafter traces) | 0° | Ø17.1 | 18.3 | 90.4 | 0.1 | 91 | -0.6 | yes |
| 100 | 0 | imaging path only (as RayCrafter traces) | 2.9° | Ø23 | 18.3 | 96.0 | 0.1 | 95 | +1.0 | yes |
| 100 | 0 | imaging path only (as RayCrafter traces) | 10° | Ø38 | 18.3 | 99.8 | 0.0 | 98 | +1.8 | yes |
| 100 | 0 | imaging path only (as RayCrafter traces) | 18° | Ø55.1 | 18.3 | 100.0 | 0.0 | 98.5 | +1.5 | yes |
| 100 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 0° | Ø17.1 | 13.5 | 51.3 | 0.2 | 68 | -16.7 | no |
| 100 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 2.9° | Ø23 | 13.5 | 72.5 | 0.2 | 82 | -9.5 | no |
| 100 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 10° | Ø38 | 13.5 | 91.9 | 0.1 | 92 | -0.1 | yes |
| 100 | 1000 | clear glass rims (every ray inside the Ø17.1 back aperture) | 18° | Ø55.1 | 13.5 | 94.7 | 0.1 | 93 | +1.7 | yes |
| 100 | 1000 | imaging path only (as RayCrafter traces) | 0° | Ø17.1 | 10.9 | 57.6 | 0.2 | 68 | -10.4 | no |
| 100 | 1000 | imaging path only (as RayCrafter traces) | 2.9° | Ø23 | 10.9 | 81.5 | 0.2 | 82 | -0.5 | yes |
| 100 | 1000 | imaging path only (as RayCrafter traces) | 10° | Ø38 | 10.9 | 99.4 | 0.0 | 92 | +7.4 | no |
| 100 | 1000 | imaging path only (as RayCrafter traces) | 18° | Ø55.1 | 10.9 | 100.0 | 0.0 | 93 | +7.0 | no |

θ_f 2.9° and 10° are the paper's rounded labels for its Ø23 and Ø38 apertures (10° is 10.14°); 18° has no aperture, and is read at the nearest circle traced. A point at the edge of ±3 (l_s 75 at 18°, clear rims) counts as within by less than its standard error.

## Every rim variant of #100, at the three apertures

Points within tolerance over Ø17.1, Ø23 and Ø38, both depths and the three lengths. None has all of them.

| Rims | Within | Worst difference (points) |
|---|---|---|
| everything (clear glass rims) | 8 of 18 | -16.7 |
| without light beside a lens (a barrel at the rims) | 8 of 18 | -16.3 |
| without the flat annulus on the back of L8 | 7 of 18 | -14.0 |
| without any flat annulus | 11 of 18 | -11.6 |
| without any flat annulus or lens cylinder (black rims) | 11 of 18 | +11.9 |
| imaging path only | 11 of 18 | +12.2 |
