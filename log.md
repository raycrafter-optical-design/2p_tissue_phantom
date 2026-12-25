# Decision log

Append-only. See `CLAUDE.md` ("Decision log") for the format.

## 2026-12-07: Repository set-up
**Decision:** Validation, Zemax NSC scripts and pages live in this repo, not in `evaluation`.
RayCrafter changes go on its long-lived `tissue-phantom` branch (off `dev`); Rob merges that into
`dev`. Agents may merge PRs into this repo's `main` after tests pass and an independent review
has been answered.
**Why:** Rob's decisions at the start of the project. The work goes beyond the `evaluation` repo's
remit (Zemax-vs-Optiland per design) and would crowd it.

## 2026-12-07: Z1 modes mirror RayCrafter's Fresnel modes; ZRD files are not kept
**Decision:** The two Zemax modes are `fresnel` (Split NSC Rays and Use Polarization on) and
`no_fresnel` (both off), matching RayCrafter `fresnel=True` and `fresnel=False` (analogue Fresnel
with reflected photons returning to the tissue; no partial reflection, total internal reflection
kept). Splitting off with polarisation on is not run. The Z1 script deletes each ZRD after writing
the escaping rays to `rays.csv.gz` unless `--zrd-dir` is given. Source depth is the top face of the
1 µm slab, as RayCrafter's emitter `depth_um`.
**Why:** Splitting off with polarisation on keeps weight T on the transmitted ray and discards the
reflection, which matches neither RayCrafter mode (review of raycrafter PR #306). An unfiltered ZRD of
5 x 10^5 scattered rays is gigabytes per run, which Dropbox and git cannot hold.

## 2026-12-07: Z1 scene follows RayCrafter's sample (review of PR #43)
**Decision:** The tissue cube's sides and bottom are absorbing in Zemax (only the top face, to the
coverslip, is open), and so is the detector. Water is 1.33588 and N-BK7 1.52016 at 520 nm (RayCrafter's
values), read back and checked. `SimpleRaySplitting` is pinned off and recorded. Failed runs,
superseded output and session logs are kept in `failed_runs/`, `superseded/` and `sessions/` beside
`Zemax_reference_output/`, which holds only complete runs. A run whose counts show the numbers cannot
be trusted (energy budget not closed, ray errors, detector flux not matching the ZRD, light coming back
through the detector) is failed, not warned. Whether `no_fresnel` keeps the full weight or the weight T is
settled by the interface probe, not assumed (see `mapping_verdict`).
**Why:** The independent review found the cube would have reflected photons back from its sides (air),
the detector was transparent, and several warnings could let a wrong scene look like a result.
**Not done:** a numpy parser of the uncompressed ZRD (reading goes through the ZOS-API, which is slow
for a full grid; `--quick` prints the projected time).

## 2026-12-07: Z0 results: OpticStudio caps intersections per ray at 4000
**Decision:** Z1 asks for large limits but accepts what OpticStudio gives (Z0: 4000 intersections per
ray, 500 segments and 100 intersections by default, minimum relative ray intensity 1e-3 by default),
records the cap, and counts rays that reach it (`meta.json` `truncation`; a warning, not a failure).
`NCE.GetIndex` is called with the system's number of wavelengths (a new system has three) and a .NET
array; the system is reduced to one wavelength; if it still fails, indices come from Snell's law
(`snell_index.py`). The HG DLL has two parameters, `Transmission` and `g`, counted from 0; the mean free
path is the volume's `MeanPath`.
**Why:** A bulk scatter counts as an intersection (Zemax community, Jeff Wilde), so a photon that scatters
more than 4000 times is cut off. A random-walk estimate puts that at about 6 to 9 % of photons for the 1000 µm
source at l_s 48.95 µm (RayCrafter averages about 213 events per escaping photon at 1200 µm, with a
long tail), 3 % at 400 µm. Fallbacks if Z0's measured fraction matters: apply the same 4000-event cap in
RayCrafter's Monte Carlo (like for like), or relaunch the truncated rays from their last segment with a
Source File.

## 2026-12-07: WP5 reproduction: focus on the emitter (decided, Rob)
**Decision:** The reproduction's objective is in focus on the emitter at every depth. At depth 0 the
water gap is the one where the direct light from the tissue top leaves the OBA collimated: real rays,
a least-squares fit of slope against height, about 1.97 mm. The objective then moves towards the
sample by depth x n_water / n_tissue. The patent's 2.05 mm of water placed behind the coverslip
(the focus is then about 80 µm above the emitter) is kept as a labelled variant,
"patent WD behind coverslip", and both acceptance tables are reported, in focus first. No refocusing
is a sensitivity run.
**Why:** Two-photon fluorescence comes from the excitation focus, so the emitter depth is the focal
depth. The paper does not say how its model was focused. The first version used the patent WD behind
the coverslip and called it "in focus" (review of PR #47, H1). The paper's model may have had that
offset too, so it is shown, not adopted. Decided by Rob, 2026-12-07.

## 2026-12-07: WP5 acceptance tolerances and trend checks (decided, Rob, 2026-12-08)
**Decision:** `reproduction/acceptance.py` uses these tolerances and rules:
- **Plan §WP5:** ±3 points for Figs 5a, 5b and 6b, and ±6 for Fig. 6c.
- **Fig. 6c ordering:** pairs the paper puts within 4 points of each other count as tied and are not
  checked (`ORDER_TIE_POINTS`). Each digitised value is uncertain by about 2 points, so two of them
  can swap within 4.
- **Plan trends, with these tolerances:**
  - the OFA rises by at least 1 point from 0 to 2 l_s (the paper's rise is 2–7) and varies by at most
    3 points from 2 to 10 l_s (the paper's varies by at most 2);
  - the OBA peaks at 1–4 l_s (the paper says 2–3; ±1 allows for the grid and the digitising) and
    falls by at least 1 point by 10 l_s (the paper's falls 4–6);
  - OBA − detector varies by at most 3 points over 0–1000 µm (the paper's varies by 0.5; 3 is the
    figure's point tolerance);
  - Lens 2 only keeps 0.35–0.65 of its 0 µm value at 1000 µm ("roughly halves"; the paper has 0.42).
**Why:** The plan gives the trends without numbers. Each tolerance is about the paper's own spread
plus the digitising uncertainty (review of PR #47, H2, M4). Rob reviewed and accepted them on
2026-12-08: most fails are far outside any reasonable tolerance, and widening them would only hide the
explained objective-surface loss (#45).

## 2026-12-07: WP5 Optimised fall check compared with the digitised fall (decided, Rob)
**Decision:** The check passes if the Optimised path's relative fall in photocathode / OBA over
0–1000 µm is within 5 percentage points of the digitised curve's own fall (67 -> 58 %, 13.4 %)
(`FALL_TOLERANCE_POINTS`). It replaces the plan's "falls by less than 10 %".
**Why:** The digitised curve itself fails "< 10 %", so that rule could not discriminate, and the
model's verdict flipped between runs within one standard error (review of PR #47, H3). Decided by
Rob, 2026-12-07.

## 2026-12-07: WP5 objective transmission: an estimate, not in verdicts (decided, Rob)
**Decision:** The "x T (MgF2)" curves use `reproduction/objective_transmission.py`. It assumes a
single quarter-wave MgF2 layer on each air–glass face at normal incidence, and takes RayCrafter's
glass absorption. RayCrafter's own uncoated value is reported beside it. This is shown as an extra
for every place behind the objective, never in a verdict.
**Why:** RayCrafter cannot give an imported lens a coating (raycrafter#316). The estimate is of the
paper's model, not of the real objective, and is probably 1–3 % optimistic (no angle dependence).
Rob, 2026-12-07: the × T curves are shown and labelled as an estimate, not counted in verdicts (#45).

## 2026-12-07: Z0 second run: GetIndex works; placement check was too strict
**Decision:** `place` compares positions to 1e-9 mm and reports what was asked and what was read
(the detector's z, 0.1 + 0.02, is 0.12000000000000001 in Python and 0.12 in OpticStudio; an exact
comparison refused it and failed every scene build). Each Z1 session first finds, by Snell's law, the
`nd` that gives 1.335 and 1.33588 at 520 nm (Z0: 1.33282 and 1.33369); each scene starts from it and
refines it with `GetIndex`, which works (1.3350001 read back).
**Why:** A model glass is defined at 587.6 nm. Z0 also showed that the segments limit goes to
2 000 000 (only the intersections are capped, at 4000), that the ZRD reader worked in the Snell probe
(positions, hit object and face), and that a Rectangular Volume's faces are numbered from 1 with the
front (z = 0 side) as 1 and the rear as 2.

## 2026-12-07: Z0 third run: ZRD parents are 0-based; the cap is not a concern
**Decision:** A ZRD's `SegmentParent` is the 0-based index of the parent segment, so segment 2 has
parent 0 and segment 3 parent 1; the reader now turns it into a 1-based number (0 for the first
segment). Read as 1-based, every ray had two leaves, the energy budget counted each ray twice
(`unaccounted` -1.0), the fresnel detector power showed as 3e-5 and the interface verdict failed.
Faces of a Rectangular Volume for coat/scatter are three (0, 1, 2), not six; the top-face search
absorbs one face at a time, and the face setting is read back from a fresh object (the first search
read back the object it had set, found identical flux for every face and so no top). A run fails if
over 0.1 % of the power leaves into air although the faces should absorb.
**Truncation:** the 9 % random-walk estimate was far too high. Measured at 1000 µm, l_s 48.95 µm,
2000 rays: no_fresnel 0 of 2000 rays reached the 4000 cap (longest path 3884 segments), fresnel 6 of
2000 (power 4.6e-4), the fresnel count made with the wrong parent index, which halved path lengths, so
it is to be repeated. The cap is not a concern for no_fresnel; fresnel to be re-checked.
**Why:** these were in Z0's third run, `20261207_145720`.

## 2026-12-07: Z0 fourth run: the top face is named, not tested; fresnel sums short at the cutoff
**Decision:** the tissue's top is the face named Back Face (face 2 of 3: 0 Side Faces, 1 Front Face =
bottom at z = -10 mm, 2 Back Face = top at z = 0). It is checked by the power budget, not found by
absorbing it. Absorbing face 2 changed nothing (0.516 W) because it is coincident with the
coverslip's front face; where two objects share a face OpticStudio's nesting rule is said to let the
later object (the coverslip) govern (the Zemax support article covers overlaps, none found says it for
exactly coincident faces). Absorbing face 0 alone or face 1 alone both gave 0.4945 W (baseline
0.516): the 43 of 2000 rays above the upward 0.4945 W reflect off both the sides and the bottom (total
internal reflection) before returning up, so removing either removes them. The upward half of the
light is 989 rays of 2000. With sides and bottom absorbing the budget should show `left_the_scene`
about 0 and the power ending at object 1 or the detector.
**Mapping:** the fresnel verdict was grouped wrongly. A segment's hit object and flags describe where
it ends, so events were filed under the first child's next hit. They are now keyed by the parent's
own end event. Sums down to 0.5 at every interface while the whole budget closes (unaccounted 2e-5)
fit children being dropped below the Minimum Relative Ray Intensity (1e-6 of the ray's power) when a
deeply split ray's parent is at about 1e-6 of the source; the verdict now allows that and shows the
worst events and their size over the source power. Not yet confirmed by a run.
**HitFace:** every hit_face was 0 because the trial read the basic ZRD format; the Snell probe,
which reads the full format, got faces 1 and 2. The trial's interface trace now reads the full format.
**Why:** Z0's fourth run, `20261207_154519`.
**Open:** detector multiple hits in fresnel (1652 of 1737 rays) are not explained. Light that reflects
at the coverslip and in the cube (air sides in this trial) and returns would give some, but 2719 child
segments ending at the detector carry the flags reflected+transmitted, so the ABSORB detector may
itself split rays (a reflection off the detector, which RayCrafter does not have). The interface
probe's `by_parent_flags` for object 4 shows it in the next run; the detector is left out of the verdict.

## 2026-12-07: Z0 passed (fifth run, `20261207_160727`); the fresnel deficit is N-BK7 absorption
**Decision:** Z0 is passed. Run `20261207_160727`: `failed_probes` empty; the top face is 2 (Back Face);
`left_the_scene` is 0.0005 (fresnel) and 0.0010 (no_fresnel, 2 of 2000 rays that leave sideways past the
detector's edge); the budgets close (unaccounted 2.2e-5 and -5e-8); no ray reaches the 4000 cap; `no_fresnel`
mapping is confirmed. Z1 is next, starting with `--quick`.
**Fresnel mapping:** the deficits (up to 3.6e-5 of the source power) occur only on segments through the
coverslip: events at the coverslip, and at the water face when the parent crossed the coverslip. The water
and tissue model glasses show none. N-BK7 absorbs: Schott's data sheet gives internal transmittance 0.994 at
500 nm and 0.996 at 546 nm over 25 mm, about 0.995 at 520 nm, which is 2.0e-4 per mm. A child crossing the
0.1 mm coverslip at the largest angle before the critical one (61 degrees) has 0.21 mm of glass and loses
4.2e-5; ray 1378's reflected child (about 0.21 mm) lost 4.3e-5 of its power, as measured. The verdict now
expects that loss on each child's path in the glass (twice the data sheet's, as margin) plus the 1e-6
cutoff, and reports the absorption the events imply. The sums near 0.5 are strong reflections near the
critical angle (ray 1378: 0.000129 W to the detector, 0.000119 W reflected, of 0.000248 W), with the
missing power tiny. OpticStudio's own catalogue data were not read (the API has
`IMaterialsCatalog.GetInternalTransmissionData`, untried); the data sheet value is used and the implied
value is reported beside it.
**no_fresnel:** nothing is absorbed in the coverslip (every child has its parent's power exactly), so the
two modes differ by about 4e-5 of the power through the coverslip. The reason is not known (OpticStudio may
apply the glass's internal transmittance only when polarisation is on); it is negligible.
**RayCrafter:** Stage A has no coverslip absorption; the coverslip is a Stage B element. RayCrafter does
model glass absorption: `core/transmission.py` multiplies the central ray's loss in each glass (exp(-4 pi k L /
wavelength), Optiland's extinction coefficient) into the collection result, so Stage B can include it. The
size here, about 4e-5 per pass, is negligible against the comparison's tolerance.
**Detector multiple hits:** in `fresnel` mode 1486 rays hit the detector more than once, and every child
segment of an event at the detector is `terminated`. They are distinct split branches that each reach the
detector, not a reflection from the detector, so the fourth run's doubt (the ABSORB detector splitting
rays) is withdrawn.
**Z1 readiness:** Z1's check that no more than 0.1 % of the power leaves into air would have failed
`no_fresnel` (0.0010000000475); it is now 1 % (a face setting that fails gives about 0.25). Z1's meta.json
records the face numbers seen (`hit_faces_seen`; the basic ZRD format gives 0 only).
**Time:** from the fifth run, the trace takes 2.5 s per 2000 rays and reading about 40 000 segments a second;
`fresnel` has about 550 segments a ray at l_s 97.9 µm, depth 400 µm and `no_fresnel` about 85, so the quick
run (4 points of 50 000 rays) should take about 30 minutes and the full grid days.

## 2026-12-07: Z1 comparison tolerances and planes (decided, Rob via the coordinator)
**Decision:** `compare_sample.py` passes a grid point when each fraction of the emitted
power (escape, inside the NA 0.95 cone, through the O4.4 mm OFA disc) satisfies
`|RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points of emitted)` and each distribution (radius
at the tissue top, polar angle in the water) has a Kolmogorov-Smirnov distance
`D <= max(D_4sigma, 0.02)`. Overall PASS needs every expected point present and passing; a failed
point gives FAIL, an unreadable or crashed one ERROR, a missing one INCOMPLETE (worst wins; exit
status 1, 2, 3). Rob accepted these as proposed ("do those things. Just log them", 2026-12-07,
relayed by the coordinator after the review of PR #52).
**Why:** the plan's Z1 criterion is `max(4 x combined SE, 0.5 points)` and `max |dCDF| <= 0.02`; this
keeps both numbers. `D_4sigma = c sqrt(1/n1 + 1/n2)` with `c = sqrt(-ln(p/2)/2) = 2.28` for the
two-sided tail `p` of 4 Gaussian sigma and Kish effective sample sizes (Zemax's split rays carry
fractional weights; the segments of one ray are not independent, which only makes n_eff look larger,
and in real `fresnel` data the extra segments carry about 0.4 % of the power). On the planned grid the
floors set every tolerance (the escape fraction is at least about 0.6, so D_4sigma is about 0.013 on
the quick grid and 0.004 on the full one), so noise fails nothing and a real difference must exceed
them: the review found a 5 % radius scale detected at depth 0 but not 400, a 1 degree angle shift
borderline and 2 degrees detected, and a change of g or of l_s (10 %) caught by the escape fraction.
Zemax's SE is the spread of the per-ray power; RayCrafter's is the larger of the binomial error of all
replicates pooled and the replicate spread (8 replicates by default, so the spread alone is poorly
known). There are 5 statistical comparisons a point plus 3 data checks; 50 honest synthetic
comparisons at 50 000 photons (25 seeds, 2 grid points; worst fraction 2.8 sigma, worst KS 0.48 of its
tolerance) gave no false failure.
The two floors stop a real but small model difference (Zemax's extra 0.4 % Fresnel reflections, the
0.03 to 0.13 % of rays at the 10 mm edge) from failing a comparison made precise by many rays.
**Planes:** the Zemax detector is in the water 0.02 mm above the coverslip and a segment's direction
is the one it travelled before the hit (Z0's ray dump: a bulk-scattered segment keeps the direction it
arrived with, the next one has the new direction), so rows at the detector have the direction in
the water. Angles are compared there; RayCrafter's tissue directions are refracted by Snell's law.
Radius is compared at the tissue top: Zemax's detector rows are carried back through the water and
the coverslip (this does not depend on the coverslip rows, whose intensity is that of the segment
before the interface splits it). **The OFA disc** (O4.4 mm: the Olympus front surface's clear
diameter, `apertures_embodiment4.csv`; the surface is flat, so the vertex plane is exact) follows the
focus decision above: the objective is in focus on the emitter, so the water gap between the coverslip
and the front vertex is `water_gap_in_focus_mm` (1.9694 mm, read from `reproduction/results/`, not
typed) at depth 0 less `depth x n_water / n_tissue` (1.57 mm at 400 µm, 0.97 mm at 1000 µm), as
`reproduction/` does. The labelled variant "patent WD behind coverslip" (2.05 mm at depth 0, the same
shift) is also reported and is not in the verdict. A first version used a fixed 2.05 mm and said it
was as `reproduction/` places the objective, which was wrong (review of PR #52, B1); it matters for
what the number is called and for reading it against Fig. 5a, not for the verdict.
**Memory:** the CSV is read in chunks and folded into per-ray power sums and fixed-bin histograms (0.5 µm
radius, 0.01 degree angle bins); KS is taken at the bin edges, short of the exact D by at most the
largest bin's share (reported as `resolution`). A synthetic point of 4.27 M rows (3.67 M detector rows,
500 000 rays, 8 RayCrafter replicates of 500 000 photons) took 26 s and a peak of 1.0 GB.
**Not tested here:** this stack has no total internal reflection (tissue 1.335, water 1.33588, N-BK7
1.52016), so Z1 does not exercise RayCrafter's TIR branch; that is for Z2 and Z3.

## 2026-12-07: Nikon 16x and Olympus 40x from patents: defaults and assumptions (#53, logged at the coordinator's request)
**Decision:** (1) **Nikon CFI75 LWD 16X W** uses Example 1 of JP 2005-189732 A as the default
(Examples 2 and 3 are transcribed and close too). (2) **Olympus LUMPLFLN40XW** uses Example 1 of
JP H08-292374 A (the patent is the 1995 design; the match to the product is not confirmed).
(3) The Nikon front face (surface 1) is capped at a semi-diameter of 2.9 mm: the O6.0 mm nose tip
of the Thorlabs drawing TTN035360-E0W less an assumed 0.1 mm wall. (4) Field radii are 0.69 mm for
the Nikon (FN 22 assumed, unverified) and 0.33 mm for the Olympus 40x (FN 26.5, "Edmund page,
unverified extract"). (5) Back apertures are 2 F NA as for the 20x: O20.0 mm and O7.2 mm (the
Edmund entrance pupil is also O7.20 mm). (6) The Olympus 40x tables were checked against Google's
Japanese text only: no page image exists (no Google PDF, Espacenet refuses, J-PlatPat needs
JavaScript); Rob could fetch the PDF from J-PlatPat for an image-level check.
**Why:** Nikon Example 1 is the only example whose sample-to-last-vertex length (79.35 mm) fits the
80.0 mm object-to-rear-end of the Thorlabs drawing (Example 3 81.65 mm and Example 2 91.6 mm
protrude), and Rob says the real front is a thick glass nose, which Example 3's window plate
contradicts. Olympus Examples 1 and 2 have the same F, NA and WD, so the first was taken. The
Olympus 40x off-axis collection depends on the unknown lens diameters and stop position (6.7 to
9.3 % at 0.33 mm across plausible and implausible variants; the default gives 6.92 %), so it is
not a design-limited number. The patent's Nikon Example 2 condition (2) grouping inconsistency is
recorded, not corrected.

## 2026-12-07: a fast ZRD reader (`block`)
**Decision:** add a third ZRD reader, `block`, and make it the first that `auto` tries. A short
C# class, compiled at run time with .NET Framework's own compiler against the loaded ZOS-API, does
the per-segment loop and returns flat arrays; numpy does the summary. The `properties` reader stays
as the fallback and as the reference: `z1 --compare-readers` reads the same ZRD both ways and fails
the run if any count, kept row or power (to 1e-9) differs.
**Why:** the first point of the `rays100000` grid (fresnel, l_s 48.95 µm, depth 0) had 279 million
segments; the trace took 12 s and the read 8932 s (about 32 us a segment, six to eight Python-to-.NET
calls each). The quick runs, on which the 17 h estimate was based, had about five times fewer
segments a ray, so that grid will take roughly 25 to 35 h. The ZOS-API has no block read for a ZRD.
**Tests:** on the Mac, the same loop in Python (`python_blocks`) with the numpy summary gives the
properties reader's summary exactly (every count and kept row; powers to 1e-12) on random split
trees, block sizes of 1, 7 and 10 000 segments, with and without the coverslip, cap and scatter
detail, and on records shorter than `NumSegments`. The C# itself has not been compiled or run: no
.NET on the Mac. Its first run is the Zemax test in RUN_ZEMAX_SCATTERING.md.
**Also fixed:** `ZrdSummary.as_dict` raised if a ray had no segments (a `None` key in the sort).


## 2026-12-08: Zemax output in git without the ray files
**Decision:** commit `zemax_runs/` (meta.json, run.json, run.log, scene.zmx, sessions, comparison reports: about 10 MB) but not Z1's `rays.csv.gz`, which stay in Rob's Dropbox copy (Rob chose this).
**Why:** the 42 ray files of the `rays100000` set are 1.4 GB, three are over GitHub's 100 MB limit; Git LFS was the alternative. The verdicts, the numbers behind them and the plots are in the committed reports; only re-running `compare-sample` needs the ray files.

## 2026-12-08: Z2 (#33): scope, rays, places and the Zemax trace
**Cut: Cousa.** Z2 runs the Zinter Optimised and Lens 2 only designs and `paraxial_collection` design 1.
`cousa_collection` designs 1 and 4 are left out: RayCrafter's `save_zmx` refuses a black box, and
evaluation's splice (`black_box_export.py`) exports only a box that is the bench's **last** element,
whereas there the Cousa is the objective, at the front and turned round, and the space its surrogate's
rays are defined in (air at the source, against the vendor's coverslip and SEAWATER) is still open (plan
WP4.4). A front-box export would not fit before the Zemax licence ends (14 December); a follow-up is for the coordinator to decide.
**Rays.** One Stage A run per design (`z2_make_inputs.py`): l_s 97.90 µm, g 0.9254, n 1.335, depth 400 µm,
65 536 photons, seed 17, `fresnel=True`. Zinter designs: the paper's 100 x 100 x 1 µm box, the designs
as in the project file (in focus on the tissue top, not refocused for the depth: Z2 compares two tracers
on the same rays, not collection). Paraxial design: a 1 µm disc of the field radius (2 mm), at the
design's 555 nm (the phantom's index kept at 1.335), the tissue directly under air as the design has no
coverslip. The rays given to Zemax are RayCrafter's own launched rays (refracted into the source gap and
stepped back to the source plane), so both sides trace identical rays. 47 759, 47 759 and 35 343 rays;
the inputs (8 MB) are committed.
**Places** (`z2_layout.py`): the objective's elements are one place (front surface, or inside up to the
OBA), as RayCrafter's `scattered_collection` reports them; RayCrafter's "missed image" and "outside image
opening" are one (Zemax tells them apart only as error against vignetting); Zemax rays that reach the
image are put on or beside the detector by RayCrafter's own `detector.contains`. RayCrafter's places
come from `objective_trace` and `_behind_objective` (private functions used, not copied); a
surface-by-surface trace gives the first surface each ray is lost at, compared as a diagnostic (it
agrees with the places for every ray of the three designs).
**Zemax trace:** `CreateDirectUnpol` (real coordinates and direction cosines, not Hx/Hy/Px/Py) from
surface 0, the object surface, which the `.zmx` puts on the source plane in the source medium; a check
first traces two rays to surface 1 against a straight run through the object gap. Ray aiming is turned
off (a direct trace does not use it). A glass Zemax lacks (old Ohara names) gets a model glass with
RayCrafter's index at the wavelength, with a warning; `--glass model` does that everywhere. `--quick`
takes 2000 rays spread through each file (Stage A writes the early, mostly unscattered photons first).
**Verdict:** as the issue: place agreement >= 99.5 % and detector share within 0.5 points (of the rays
traced) for real-lens designs. The rays are the same on both sides, so there is no sampling error: any
difference is a ray the two tracers send to different places.
**Review of PR #58 (same day):** `ok` in a batch trace result is `ReadNextResult`'s own return value, "a
result was read": Z0's probe had it True, with the error and vignetting codes given separately. A
False, or a batch run that does not complete, now fails the design. The fate is in the codes. The
quick sets also trace each ray to every surface (`per_surface.npz`). If INDX cannot report the object
space, RayCrafter's index is assumed for it, with a warning. Rob runs both glass settings in one
session.

## 2026-12-08: Z3 end to end: how the scene is built (agent's choices, logged as Rob asked)
**Decision:** (1) The NSC scene is built object by object from `zemax_runs/z3_end_to_end/geometry.json`,
which `z3_geometry.py` writes from RayCrafter's own WP5 designs (`reproduction/`), not with the ZOS-API's
Convert to NSC Group tool. Each piece of glass is a Standard Lens with a model glass of RayCrafter's index
at 520 nm (no absorption; read back with `GetIndex`), edges at the larger clear radius of its two faces.
(2) **The scene has no stops.** A ray reaches a place if, from the objective's front face on, its ZRD
path meets every surface of the sequential design in order, each inside its clear semi-diameter
(`z3_sequence.py`); apertures with no glass (OBA, dichroic, bore stops, detector) are planes crossed by
the path. (3) Mode `no_fresnel` only, and the comparison runs RayCrafter's WP5 set-up with
`fresnel=False` to match (WP5's own `fresnel=True` values are shown, not tested: at 0 µm they differ by
1.2 points at the OFA, 24.5 against 23.3 %). (4) The water's sides and top are absorbing beyond the
objective's front face, which is coincident with the water's top and governs it as the later object.
(5) The ZRD keeps only rays that hit the objective's first two pieces of glass (`H5|H6`); if that saves
none, the point fails as a broken scene (suggesting `--water-top open`) rather than being traced again
without the filter. With no filter (`--zrd-filter none`) the run also checks that every launched ray is in
the ZRD and that the energy budget closes (each ray's power on its last segment against its first; no
bulk absorption in `no_fresnel`), as Z1 does. (6) The tissue's top face is Z0's (2) and is not searched again.
(7) Test per place: Z1's (`max(4 x combined SE, 0.5 points)`), via `compare_stats.fraction_verdict`.
**Why:** (1) the conversion tool's output (object types, apertures, origin) cannot be checked without
Zemax, and building from RayCrafter's designs makes the two traces the same system by construction; a test
traces rays through RayCrafter's sequential system and finds every ray stopped at the same surface by
`z3_sequence` (Optimised, Lens 2 only, HC125), which also checks positions, radii and signs. (2) In NSC a
ray outside a lens's clear aperture goes on through the air beside it; absorbing annuli at each rim would
cut through the neighbouring lenses (the front meniscus wraps the hemisphere), so RayCrafter's sequential
rule is applied to the paths instead. (3) RayCrafter's objective and path are geometric (no Fresnel or
coating loss); Zemax's `fresnel` mode would add a loss at each of about 40 surfaces and split every ray.
(4) RayCrafter loses light that misses the OFA; open, it would be totally reflected back into the tissue.
(5) Reading is the bottleneck; about three quarters of the rays never reach the objective.
**Known approximation (review of PR #59, not corrected):** a ray totally reflected at the last face of
Lens 1, Lens 2 or the window is counted as reaching that place, because the place is the face it met
in sequence. RayCrafter's sequential trace would stop it there. With these indices and angles it is
negligible.
**Safeguard (review of PR #59):** the "scene is broken" check tests the OBA, not the OFA: a ray reaches the
OFA by geometry even if the water's absorbing top took it there, but the OBA only if the objective
transmitted it. `compare-z3` flags every point not run with `--water-top absorbing` and gives it no
verdict.

## 2026-12-08: Z3 cuts (deadline: the Zemax licence ends on 14 December)
**Decision:** Z3 runs l_s 97.9 µm only, depths 0-1000 µm by 200, configurations Optimised and Lens 2
only (the plan's minimum; the other three of Fig. 6c are available with `--configs all`), one seed per
point (the error is the per-ray spread). Not done: Fig. 5a (the other l_s) and Fig. 5b (theta_f; `rays.npz`
keeps each ray's OBA and dichroic-plane crossings, so it can be done later without Zemax), the "patent
WD behind coverslip" focus, the `fresnel` mode, MgF2 coatings and glass absorption (RayCrafter has neither in
its places), any recess beyond WP5's geometric one. The paper's values are reported only.
**Why:** Rob must be able to run Z3 by 10 December with time for one fix and a rerun; these are what the
plan names as the minimum or what can be done afterwards from the saved rays.

## 2026-12-08: Virtual objective in Zemax: the MRC-LMB DLL, as its author set it up (#5)
**Decision:** (1) The DLL is `ImmersionObjective.dll` (David Nguyen, MRC-LMB, Zemax Community thread
319, 2020), Hwang and Lee's model (Opt. Express 16, 21170, 2008). Its parameters, read from the DLL's
own strings and its sample file, are Par 1 "Objective lens focal length" and Par 2 "Immersion medium
refractive index" (the thread's text lists them the other way); the script maps them by name and
falls back to that order with a warning. (2) The system copies the sample file: stop f in front of
the DLL surface, surface radius n f, image n f behind it, object at infinity. (3) Two image-space
media are run: none (`sample_air`, as the sample file) and a model glass of the immersion index
(`immersion`), because it is not known whether the DLL uses OpticStudio's index after the surface;
the ray directions and OPD of the two show it. (4) Values: f, NA and n_d from each objective's
stated-values JSON (the same as RayCrafter's catalogue: 9.005/0.94/1.333, 12.5/0.8/1.33306,
4.5/0.8/1.33304); the Olympus 20x is also run with its datasheet f 9 mm, NA 1.0. Back aperture
2 f NA. Field radius from each `apertures.json` (0.66, 0.69, 0.33 mm), sampled at angles
atan(r f^-1 x {0, 0.25, 0.5, 0.75, 1}). (5) Wavelength 587.56 nm, the d line of the n_d values
(the sample file's too). (6) Checks: see the review entry below (the on-axis sine check alone is
not a validation). Off-axis aberrations are recorded, not judged (#7).
(7) Licence: none is given in the thread; the DLL is not committed and each user downloads it. Our
outputs are published with the thread and the paper cited.
**Why:** the brief asked for the datasheet values checked against the repository's and those used
where they differ; only the 20x differs (datasheet NA 1.0 against the patent's 0.94), so both are
run, the patent's as primary. The author wrote that he could not reproduce Hwang and Lee's results
and did not use the DLL in the end, hence the sine-condition check before anything is exported.
The DLL was inspected (strings) but not run on the Mac.

## 2026-12-08: Review of PR #60: what the DLL checks can show (#5)
**Decision:** (1) The on-axis check h = f n sin(theta) stays, but as a **consistency check of the
set-up, not a validation**: with a collimated beam and a surface of radius n f centred on the focus,
any ray that reaches the focus has sin(theta) = h / (n f) by geometry, so it cannot see a swapped or
ignored parameter. (2) What can tell: **near-axis coma**, the tangential OSC = (mean of the +1 and -1
marginal rays' heights - chief height) / chief height at 0.5, 1 and 2 % of the rated field; pass
|OSC| <= 1e-3 at 1 % (aplanatic: OSC goes to 0 with the field, about doubling when the field
doubles; coma linear in field: constant). Zemax's OSCD is recorded with both argument layouts
(not checked against the manual). (3) **Parameter response:** Par n and then Par f scaled by 1.05,
radius kept; a parameter counts as read if a direction cosine or OPD changes by more than 1e-9. Not
reading one is a warning, reported in the summary. (4) **Focus:** real and paraxial marginal axis
crossings recorded; real rays more than 0.1 µm (about a tenth of lambda / NA^2) from the n f plane
trigger the wave-optics analyses again at Quick Focus (RMS wavefront), in `at_best_focus_not_n_f/`.
(5) A system whose rays all fail is recorded as that system's failure; only a missing DLL at the
start stops the run. `--check` traces one ray through the DLL. (6) Any failure sends the whole run to
`failed_runs/`, never `Zemax_reference_output/`. (7) Grids written for wavefront maps and PSFs; DLL
names matched without folder, case or `.dll`; INDX wrapped in `attempt`; the summary notes that
image space is telecentric and that ISNA in `sample_air` reads about NA / n.
**Why:** the review's findings (coordinator, 2026-12-08).

## 2026-12-08: First DLL run (#5): image surface in the medium; OPD not usable
**Decision:** (1) In `immersion` the image surface also gets the model glass; both media still run.
(2) Zemax's wave-optics exports from the DLL are kept as raw data but are not the objective's
wavefront (summary note; a warning if the on-axis RMS wavefront is above 0.1 waves). No change to
Zemax's OPD reference.
**Why:** run 20261208_150126 (in `zemax_runs/objective_dll/failed_runs/`). In `sample_air` all four
objectives passed: h = f n sin(theta) to machine precision, near-axis OSC about 1e-13, both parameters
read, real rays focused at n f. In `immersion` the rays leaving the DLL surface had the same
direction cosines as in `sample_air` (sin theta = NA / n at the edge, right for the medium), but the
image surface had no glass, so Zemax refracted them into air there (sin theta x n): the check failed
by n - 1 and the NA 1.0 objective's edge rays were lost (error 3 at the image only). The OPD at the
pupil edge equals n f (1 - cos theta) / lambda, the DLL surface's sag / lambda, to machine precision,
and is the same in both media: path before the surface, not after it, so the DLL appears to return
no path term. (A first version of this fix blamed the DLL for the angles and the exit-pupil
reference for the OPD; the independent review showed both were wrong.)

## 2026-12-08: Objective DLL reference run (#5)
**Decision:** `zemax_runs/objective_dll/Zemax_reference_output/20261208_174139/` is the Zemax reference
for the virtual objective. All eight systems (four objectives x `sample_air`, `immersion`) pass:
h = f n sin(theta) to 1e-6, near-axis OSC below 2e-13, both parameters read, real rays focused at
n f; in `immersion` the image surface's index reads back n. The on-axis RMS wavefront warning fired
for every system (589 to 1983 waves), as expected from the DLL's missing path term: its wave-optics
exports are raw data only, pending Rob's decision on whether to use any of them.
**Why:** rerun after PR #61.

## 2026-12-08: Objective DLL: only its rays are used (#5)
**Decision (Rob):** from the DLL reference, only geometric ray output is used as Zemax reference:
single rays, fans, footprints, spot diagrams, the sine-condition and near-axis coma checks, focus.
Its OPD, wavefront maps, Zernikes, Huygens PSFs, RMS wavefront and Strehl are kept in the run
folder as raw data but are not compared against or quoted.
**Why:** the OPD Zemax reports for this DLL is the surface's sag / lambda (the DLL adds no path
term), so it is not the objective's wavefront. Subtracting the sag would give a wavefront we had
derived ourselves, not an independent Zemax reference.

## 2026-12-08: Z2 first runs: Zemax's error code is a kind, not a surface
**Decision:** (1) A ray's stopping surface is its vignetting code, else the first surface with an
error in `per_surface.npz`; a ray with an error and neither gets its own place ("stopped by a ray
error at a surface Zemax's output does not give"), counted as a disagreement. (2) Runs trace every
ray stopped by an error and not vignetted to each surface, and the Windows-side agreement line uses it; the run summary counts missed surfaces (code 2) and TIR (code 3).
(3) Pass criteria unchanged (99.5 % same place, 0.5 points on the detector). (4) Rerun with
`--rays 50000` (both glass settings) as new sets.
**Why:** `first_stopping_surface` took min(|error code|, vignette code), so codes 2 and 3 read as
surfaces 2 (coverslip rim) and 3 (objective front). In the 6 quick runs (2 glass settings x 3 designs) the codes are only 2 and 3,
code 3 only where the index falls, and the vignetting code equals RayCrafter's first-lost surface.
With the codes read correctly the quick sets agree 100 % and the full sets 98.3 to 98.9 % (94.4 %
for Lens 2 only); every remaining disagreement is a ray lost in both tools whose Zemax surface the
first full runs did not record (519, 2685 and 600 rays). Detector share agrees to 0.000 points in
every set.

## 2026-12-08: Z3 end-to-end runs: PASS (#34)
**Decision:** `zemax_runs/z3_end_to_end/Zemax_reference_output/{quick,full}/` are the Z3 reference
(small files in git; `rays.npz`, `segments.npz` in Dropbox only). Both sets PASS at every place and
depth: full set (500k rays, Optimised and Lens 2 only, 0 to 1000 µm) detector differences at most
0.06 points (Zemax SE 0.03 to 0.05), e.g. Optimised 0 µm 10.69 against 10.69, Lens 2 only 1000 µm
4.72 against 4.72. The block ZRD reader was used (12 runs, 14 minutes); the Z1 reader test
(`rays2000`) had it agree with the properties reader, 8.6 times faster.
**Why:** Z3's pass criterion (Z1 tolerances, per place). The paper's digitised values are shown
beside, not tested.

## 2026-12-08: Z2 rerun with every ray: PASS (#33)
**Decision:** sets `rays50000` and `rays50000_model_glass` (every ray of each design, lost rays
traced surface by surface) are the Z2 reference. Both PASS: place agreement 100 % (Optimised, Lens 2
only) and 99.9943 % (Paraxial design 1: 2 of 35343 rays, objective front in RayCrafter against L1 in
Zemax), detector share identical (Δ 0.000 points) in every design, with catalogue and model glass.
**Why:** the first full sets lacked the per-surface trace for rays stopped by an error (log entry above).

## 2026-12-08: WP7 user designs under scattering: set-up (#35, #36; agent's choices, logged as Rob asked)
**Decision (Rob, 2026-12-08):** 520 nm phantom presets (fields stay at 555 nm); paraxial back aperture
Ø20 default, Ø12 compared; H7422 acceptance as WP5's bore geometry (22 degrees half-angle at the
cathode centre); 0.17 mm N-BK7 coverslip and the objective's immersion (air for both objectives).
**Agent's choices:** (1) The originals are copied once to `*_scattering.raycrafter`; the copy keeps
them unchanged and adds new named designs (S1-S3 paraxial in both back apertures, C1-C4 Cousa,
F1-F4 follow-ups), built by `user_designs/designs.py`. (2) Coverslip Ø25 on the tissue (source
plane 5 µm in front, source medium the tissue model glass of WP5); objective in focus on the tissue
top at 520 nm by WP5's collimation test, then refocused on the emitter at each depth by
depth x n_air / n_tissue. Air gaps: 19.893 mm (paraxial), 20.692 mm (Cousa; the vendor's 20.006
focuses below the tissue top). (3) The H7422 window and bore are put at WP5's distances in front of
Rob's 3.5 x 3.5 mm detector, which stays the detector; the module's front face (16.3 mm in front of
the cathode) would overlap Rob's L2 (11 mm), so the bore numbers say what the acceptance costs,
not a buildable layout; the bare detector (Rob's ballistic criterion) is reported beside it.
(4) The Cousa is marked as the back aperture (#25). (5) Main phantom l_s 97.9 µm (the one Z3
validated); 48.95 and 73.43 reported as sensitivity. Emitters: 1 µm discs of radius 2 mm and
0.25 mm. 2^20 photons a depth in 8 replicates (SE from their spread). (6) Follow-ups: positions
found by a grid search maximising delivered/emitted averaged over 0 and 1000 µm (l_s 97.9, 2 mm
disc, 2^18 photons, the same seeds as the scoring); the shorter L1-to-cube gap is not tried, as
Rob's gaps are already 2 and 3 mm. The search's own photons are the scoring's first seeds, so a
follow-up's score is slightly optimistic (selection bias, well under a point).
**Why:** Rob's decisions above; the rest are routine modelling choices to be stated on the
write-up (Rob: log, don't ask).

## 2026-12-08: WP7 results and follow-ups (#35, #36)
**Decision:** `user_designs/results/wp7_full.json` (2^20 photons a depth, 8 replicates) is the WP7
result; the tables (`user_designs/report/wp7_tables.md`) and `working.md`'s "Scattering" section come
from it. With a bare detector S1 (DFM2/M) delivers 6.31 -> 5.84 % of emitted (0 -> 1000 µm, 2 mm disc);
the smaller cubes lose 29 % (DFM32R1/M) and 45 % (DFM1) of the OBA light at their entrance port. With
the H7422 recess Rob's layouts deliver 25-40 % of the OBA light (L2 11 mm from the cathode). Follow-ups:
F1 (detector re-placed) gains nothing, F2 (Ø2" condenser) and F3 (AC508-075 L1) lose; F4 (L2 clear of
the H7422 module) gains 23 % (paraxial) and 11 % (Cousa) over the designs with the recess. F2's search
optimum was at the edge of its range; a probe beyond it (`results/l2_beyond_search_range.txt`) reaches
S1's level only with L2 about 160 mm behind the cube, so the range was not widened.
**Why:** as the plan's WP7; the >10 % deep-delivery fall is met by the smaller cubes, the Cousa and
most H7422 cases, which triggered the follow-ups.

## 2026-12-08: WP7 review fixes, Ø5 H7422 cathode and the PDA45 (#35, #36, PR #69)
**Decision:** (1) The H7422 variants now end on the module's Ø5 round photocathode, not Rob's
3.5 mm square, and F4's search was rerun with it (best: LA1805-A for both objectives). The whole
of `wp7_full.json` was rescored. (2) Rob's detector is a Thorlabs PDA45 (3.0 x 3.0 mm, not the 3.5 mm
of task.md; flagged). From the STEP model (TTN305143-E0W) it is a Ø9.9 opening 2.1 mm in front of
the 3.0 mm square; no window was found, so none is modelled. The opening never stopped a ray: in
all 646 runs the PDA45 equals a bare 3.0 mm square exactly. The 3.5 mm bare square stays as Rob's
as-designed reference. (3) Clearances from the last lens: every design leaves room for the PDA45's
Ø26.3 SM1 boss (3.3 mm in front of the sensor; smallest margin 6.8 mm, C4) and its 52.9 x 59.2 mm
face (1.14 mm in front); the H7422 front (16.3 mm before the cathode) collides in all of Rob's
layouts (-5.2 mm paraxial, -4.5 mm Cousa), and fits only F2 and F4. (4) A fall within 1 SE of 10 % is
"borderline" (`fall_se` in results.json; the site shows it). (5) F4 is recommended per emitter:
with an H7422 it gains 65-71 % over S1 + recess for the 2 mm disc, but only 4-14 % for the 0.25 mm
disc; for the Cousa and the 0.25 mm disc it is 3 % worse at 0 µm and 6 % better at 1000 µm.
**Why:** PR #69 review (must-fix 1-2, should-fix 3-5) and Rob's PDA45 geometry.

## 2026-12-09: Landing-page showcase (#76; agent's choices, logged as Rob asked)
**Decision:** the landing page opens with a showcase (`pages_showcase.py`): a question as the
title, four headline numbers, the problem in three steps, RayCrafter's window with numbered
parts, the Detector tab at l_s 1000/100/30 µm, angle histograms, evidence cards (failures first)
and a short Limits strip. The older sections follow unchanged. Screenshots and histograms use the
paper's Optimised path (`reproduction/zinter_levene_2011.raycrafter`, focused at the tissue top
as saved) with the l_s 100 preset, l_s changed, and a 25 µm disc emitter 300 µm deep; they come
from RayCrafter `dev` (b04551ed), run read only by `showcase/*.py` and committed with their JSON.
The headline per l_s is detector / objective back aperture (98, 86, 73 %), not detector /
emitted, which rises with scattering here because more of the downward light is turned back up.
The user-design number is the largest best-over-worst ratio at 1000 µm among rows behind the
same objective and detector (2 mm emitter): 2.4x. Best over worst across all rows (7x) was
rejected in review: it compares objectives and detectors, and is the same at the surface.
**Why:** Rob asked for a selling summary for a demo. The 4f relay example was tried first: it
collects a wide field, so scattering barely changes what it delivers and the halo is weak; the
paper's path shows the loss. A 2x-scaled window was tried and rejected (cramped layout). The
angle histograms are not in the GUI (Rob, raycrafter 12de36a), and the site's Fig. 5b is a
different view (share inside a circle), so they are drawn here, inline SVG from the JSON.

## 2026-12-09: A simple model of the scattered light, against the full model (#74; agent's choices, logged as Rob asked)
**Decision:** The simple model (`simple_model/model.py`): the emitter sends light evenly over 4 pi;
the downward half is lost; an upward photon from depth z at angle theta is ballistic with
probability exp(-z / (l_s cos theta)) and leaves where its straight path meets the top; every other
upward photon (0.5 minus the ballistic share) leaves from a uniform disc of radius emitter radius +
depth (a 45 degree spread; a box emitter counts as the disc of equal area), Lambertian in the medium
in front of the objective, so all of it gets out (no Fresnel, no total internal reflection; in a
medium denser than the tissue, only the cone the tissue can reach). Ballistic light beyond the
critical angle is lost at the coverslip's air face. No number comes from the full model. The
photons go through RayCrafter's own Stage B (`scattered_collection._traced_replicate` and
`_depth_collection`, private), so the two models differ only in the light leaving the tissue.
Scope as #74: l_s 97.9 µm, 0-1000 µm by 200, the WP7 rows (2 mm and 0.25 mm discs, every detector
variant) against `wp7_full.json`, and the five Fig. 6c layouts with the paper's 100 µm box emitter
(the one the full run used) against `zinter_levene_full.json`; 2^20 photons a depth in 8
replicates. Two rows count as told apart when they differ by more than 2 SE of the difference
(about 95 % two-sided: a pair of rows that differ only by sampling noise is rarely counted as
misordered, while real design differences of a few per cent, several SE at these photon counts, are
kept); a best pick within 2 SE of the full model's best counts as as good, and rows the simple model cannot
tell apart from its own best (2 SE) count as a tie, scored by the one the full model rates lowest. The
full model's SEs come from its own runs (WP7 8 x 2^20 photons, Fig. 6c 4 x 500k). The comparison also
runs the full model's Stage A (`escaping_photons`, WP7's coverslip and air) to set the real glow's
size and angles beside the simple one. RayCrafter stays pinned at fad9b4a (the commit both full
runs used); the new `scattered_paths` and `phantom_footprint` on RayCrafter `dev` are not used
here (the angle histograms are left to the showcase work).
**Why:** the issue's suggested default, with the radius rule and the share set from l_s and depth
alone, so the comparison stays independent. Tracing through the same Stage B, rather than
RayCrafter's ordinary field sources, keeps the optics identical and needs no new source type.
Result: the simple model picks the full model's best design for the 2 mm disc and the Fig. 6c
layouts, but has more light from 1 mm than from the surface in every WP7 row (the full model less),
misses the 0.25 mm disc's detector choice, and is 0.3-2.5x off in absolute value.

## 2026-12-13: The simple-model page shows one plot per finding (#74)
**Decision:** `simple_model.html` opens with a two-sentence intro and four findings, each a heading
that states the finding, one plot and a short caption (numbers read from `comparison.json`): the
Fig. 6c layouts (agrees), one typical WP7 design with the scattered-light share beside it (light
against depth), the 0.25 mm emitter's full-best and simple-pick rows, and simple / full for every
row. The typical design and the small-emitter rows are the deepest depth's best rows, chosen in
`compare.featured_rows` and stored in `comparison.json`. The summary table, glow check, method and
every-row tables moved into collapsed "More detail" sections. Plots are drawn by `compare.py`; the
scatter plot (simple against full) was dropped as no finding needed it.
**Why:** Rob asked for "a simple analysis page that shows these differences". The 0.25 mm pick is
the simple model's pick at 1000 µm (it changes with depth).

## 2026-12-13: Another emission wavelength is a scaling in RayCrafter; the site stays at 520 nm (#37)
**Decision:** RayCrafter's `set_tissue_phantom(preset, wavelength_nm=...)` scales a preset's 520 nm
scattering with the brain power law of Jacques (2013, Phys. Med. Biol. 58:R37, Table 2:
mu_s' proportional to lambda^-1.611, in the 400-1300 nm the review recommends for it; g, index and absorption held). Every result and
page here keeps Zinter & Levene's 520 nm values, so the RayCrafter pin is unchanged. The 520 nm warning
on the overview page now says the scaling exists but is not used here.
**Why:** Rob (2026-12-08, #37): 520 nm for now, a way to set other wavelengths later. The exponent
is uncertain (SD 1.063 about the mean of n = 8 cited values), so scaled values are an estimate, not a measurement.

## 2026-12-13: A dry reference objective, Olympus UPLSAPO10X from US 7,158,310 (#2; agent's choices, Rob asleep)
**Decision:** Embodiment 4 of US 7,158,310 B2 (Olympus, infinity corrected, F 18 mm with the 180 mm
imaging lens, NA 0.4, WD 3.8 mm, 10x, cover glass 0.17 mm) is `objectives/olympus_uplsapo10x/`, with
Embodiment 5 as the alternative. The product match (UPLSAPO10X) is **inferred**. Rejected: US 7,982,961 and
US 2010/0177404 (dry 20x but NA 0.8 to 0.95, WD not printed), US 11,199,687 (NA 0.8 to 0.9), US 5,729,391
(NA 0.75, 1997), US 9,341,832 (50x to 150x); see the README. Conventions: the WD is the air gap from the cover
glass's front face to the first vertex (closure: 3.9117 - 0.17/1.521 = 3.7998); the object (air) is
on the cover glass's back face; the forward `.zmx` has no cover glass (object in air at 3.8 mm);
RayCrafter checks add a 0.17 mm window of model glass (n_d 1.521, V_d 56.02). The pipeline gained
dry and cover-glass support (`phantom_tools/patent_objective*.py`), tested. Apertures derived as for
the water objectives (back aperture O14.4 mm). Collection checks launch at NA 0.6 (0.95 gave a 1.1 %
mismatch, 0.5 % at 0.6). The Zemax wavelength is 520 nm. K-GFK70 and N-KZFS2 names are unchecked in
Zemax (a model-glass file is kept). Licence: patent expired per Google Patents; **Rob has not
confirmed publication**.
**Why:** #2 asks for a dry reference beside the three water objectives, ready for the 14 Dec Zemax
session. The Pacific Optica Cousa (black box, no prescription) is the second dry reference and is
handled in the evaluation repository.

## 2026-12-13: The H7422 window glass is assumed fused silica (#39; agent's choice, Rob asleep)
**Decision:** The H7422's 1 mm window is modelled as fused silica. The paper does not give its glass; the pages that show numbers behind the window say "assumed" and link here.
**Why:** a window glass is needed to trace the bore; fused silica is the usual choice for a PMT window. The effect on shares is small (the window's loss is in the lost-light lists of the user-designs page); Rob can name another glass.

## 2026-12-13: The aplanatic virtual objective prototype: where it lives, what it assumes (#6; agent's choices, Rob asleep)
**Decision:** (1) **Place:** `virtual_objective/` in this repository (the issue names `evaluation_tools/`, which is not here), labelled a prototype that moves to RayCrafter (#9) after #7 and is then deleted here. (2) **Spec:** `sine-condition-and-virtual-objective.md` §7 to 8 was searched for once on the machine (outside Library) and is **not there**; the model is built from the texts of #1, #5, #6 and #7. (3) **Mapping:** `f` is the stated focal length (image side, in air); the object-side focal length is n f; a ray of direction (L, M, N) from the object point Y leaves at the transverse position Y + n f (L, M), so its height from the point's own chief ray is **n f sin(theta)** and the back aperture of the marginal ray (n sin(theta) = NA) is **f NA, 2 f NA across, whatever n is** (the index sits inside the NA; same as the Zemax DLL: sphere n f about the focus). Azimuth is kept. The beam of a field point is collimated and tilted by tan(alpha) = |Y| / f (the ideal lens's image height: no distortion added). (4) **Path:** two reference spheres: n times the length to the sphere of radius n f about the on-axis focus, then re-launched from the image sphere (the plane at the vertex, for the infinite conjugate) at no cost. Derivation in `aplanatic.py`: zero OPD on axis to rounding at any NA; terms linear in the field cancel (no linear coma). (5) **Back aperture** 2 f NA at the **back focal plane** by default (as the DLL's sample file: stop f in front of the sphere), which makes the model telecentric in object space with the chief ray parallel to the axis and the NA cone of every field point exactly the cone about the axis. (6) **Finite conjugate** is implemented (magnification M, image in air: spheres n f (1 + 1/M) and f (1 + M), image point -M Y), tested for stigmatic focus and no linear coma. (7) **Field limit** (Rob's proposal, #6 comment): off by default; `FieldFalloff` (table of accepted share of the NA cone against object height, exact at its points, zero beyond the last height; cut by a chord of the cone, so the solid-angle share is exact) and `FrontAperture` (diameter and distance in object space), with `calibrate_front_aperture` and `read_collected_share`. The worked example reads `objectives/olympus_xlumplfln20xw/forward_checks_results.json` (PR #44), its **Gauss-stop NA 0.94 variant**, which is where the issue's 1.00 / 0.80 / 0.59 / 0.38 come from (0.801, 0.591, 0.377); the file's default variant is 0.789, 0.582, 0.372. (8) **Optiland:** the model is also an interaction model on a sphere of radius -n f; the surface is given the type "paraxial" and `f` so that Optiland's paraxial tools (f1, f2, aiming) read an ideal lens of focal length f; the physics is one function shared by `trace_rays` and the model (Optiland 0.6.3, as RayCrafter pins). (9) **Review:** by a fresh agent as asked in this task (sonnet); CLAUDE.md says Opus.
**Why:** (3) is the sine condition read literally (the issue: "a ray leaving the object point at angle theta ... height h = f n sin(theta)"). A first version took the exit position from where the ray meets the sphere about the focus (the literal "two spheres"); it is also coma-free to first order, but it is not telecentric, its pupil cuts about 5 % of the NA cone at 1 mm for f 9 mm NA 0.8, and it adds a cubic coma. It was rejected for the direction-based one, which accepts the whole cone from every point (the property the issue assumes of a "pupil only" model, so that the field limit alone sets the fall-off) and, in the infinite conjugate, has no coma at any field. The model has a large field aberration by construction, which is not hidden: the second-order OPD is (Y.u)^2 / (2 f), 26 waves peak to valley and 6 waves rms at the Olympus 20x's 0.66 mm field (520 nm); a flat-field option was **not** added (it is for #7 to say whether it is wanted); the tilt left by tan against sin image mapping is third order and stays. A single front aperture at the 2.05 mm working distance cannot follow the Olympus fall-off (rms 0.29 on shares), the best sits 0.94 mm from the object (rms 0.018): reported as a finding, and `FieldFalloff` is the faithful form.
**Review of PR #85 (fresh sonnet agent):** the sine mapping and n, the first-order path cancellation, the finite-conjugate geometry and the cutoff integral were found right. Its main finding: the sphere path leaves a second-order OPD and the rays are not normal to the wavefront (Malus), while the plane path n (rho - s.u) is exactly the Debye phase. **Decision:** both are kept; `field_path="sphere"` stays the default (the spec's two spheres, and what the DLL does), `field_path="plane"` is added (infinite conjugate), the choice is for #7. Also fixed: calibration search clipped to its range and a warning on a poor fit, on-axis tolerance for rounding in `FieldFalloff`, a test that pins the output tilt, and the limits (off-focal-plane sources, finite-conjugate sag, no independent aplanat yet) written in the docstring and README.

## 2026-12-13: Validation of the virtual objective: what is compared, and the tolerances (#7; agent's choices, Rob asleep)
**Decision:** The comparisons are in `virtual_objective/validation/` (results in `virtual_objective/results/*.json`, figures in `virtual_objective/plots/`, one page `docs/virtual_objective.html`). Tolerances, set before the results were read and not changed after (`tolerances.py`): (1) **Pupil mapping** 1 % of the marginal height f NA (where a ray of an object direction crosses the back focal plane): an error of this size moves the edge of the collected cone by 1 % of sin(theta) and the collected solid angle by about 2 %, as large as the differences between the aperture variants of the objectives' forward checks (0.01 to 0.06). (2) **Exit direction** 1 % of tan(alpha) = Y / f: the distortion the model must not add; a real plan objective is specified to a few tenths of a percent. (3) **Wavefront**: the M1 tolerance of the issue (RMS 0.01 waves absolute, Strehl 0.02) where both sides have a wavefront and the comparison is of the same quantity, namely the box in RayCrafter against Zemax's own RMS wavefront (Cousa); and **Marechal's 1/14 wave** for the virtual against a real objective: above it the two disagree even on whether the lens is diffraction limited. The 10 % relative part of M1 is not used because the real wavefronts are 0.15 to 0.5 waves, where 10 % would be 0.015 to 0.05, tighter than the model's own simplification. (4) **Accepted share against field** 0.05 of the NA cone: the largest difference the forward checks find between plausible aperture choices (back aperture +-10 %). (5) **Coma** 1e-3 waves per mm of field: the virtual objective and the ideal lens are about 1e-11, Optiland's own ideal-lens path 24 to 360, so the check can fail and does on the control. **The DLL is compared on rays only** (its OPD is its sag, 2026-12-08): the DLL's rays are the two-sphere rule to 1e-14; the wavefront "implied by its rays" is the OPD the rays are normal to, which is zero (stigmatic at every field), and the sphere path's is what a ray trace of its own rays does not give. Like for like: each comparison uses the same f, NA, n, field height, 520 nm (the Cousa 920 nm); real-objective rays are traced from the on-axis focal point and the field by Optiland (`RealObjective`); the real objective clips an asymmetric part of the pupil at field, so every wavefront is reported on the rays that both sides pass and the whole-pupil figure of the virtual objective is kept beside it. A figure fed the real curve (`FieldFalloff` from the real acceptance) is **calibrated, not independent**: it is shown, labelled so and left out of the tallies.
**Why:** The tolerances come from what each quantity does to the collected light or the focus (above) rather than from a wish for a pass; the page shows each failure first. Results do not all pass: see the field_path entry.

## 2026-12-13: The default field_path is "plane" for the infinite conjugate (#7; agent's choice, Rob asleep)
**Decision:** `AplanaticObjective.field_path` now defaults to "plane" where it exists (the infinite conjugate) and "sphere" for a finite conjugate; "sphere" stays selectable. The rays, so the pupil mapping and the acceptance, are the same for both. **Supersedes** the 2026-12-13 prototype entry's "sphere stays the default".
**Why:** (a) The sphere path's second-order OPD (Y.u)^2/(2f) is **not physical for an aplanatic-only system**: its rays are stigmatic at every field (the DLL's are the same rays, and the wavefront they imply is flat to 1e-12 waves), so a wavefront that is 2 to 6 waves RMS at the field edge contradicts its own rays (Malus). It is an artefact of the path convention, not an aberration the sine condition leaves. (b) Real objectives do not show it: at the field edge the four patent objectives have 0.15 (Olympus 20x), 0.49 (Nikon 16x), 0.26 (40x) and 0.28 (UPLSAPO 10x) waves RMS, against 2.8, 2.7, 1.1 and 3.1 waves for the sphere path, and the plane path's best-focus difference from the real objective at the field edge is 0.12, 0.46, 0.10 and 0.27 waves (the 20x's 0.15 is mostly its own residual plus focus; all four are above 1/14, so the first-order model does not give a real objective's residual design). (c) The Cousa box, 0.058 waves RMS to 3 degrees (Zemax's own: 0.058), against the sphere path's 1.9 waves. So "6 waves at the 20x's field edge" of #6 is an artefact; the plane path is what the virtual objective should give, and what the evidence supports. The real objectives' residual (0.1 to 0.5 waves at best focus) is what the first-order aplanatic baseline cannot give; it is **not** reproduced by the model. The rays and the acceptance are identical for the two paths, so the change affects only the wavefront; it gives up parity with the DLL's sphere-path OPD convention (the DLL's OPD is unusable anyway), and applies to the infinite conjugate only. The DLL's pupil rule (the literal two spheres) fits the real objectives worse than the sine mapping used here (6.0, 4.1, 4.9 and 4.3 % of f NA at the field edge against 4.2, 1.4, 1.1 and 0.8 %), and fails the 1 % tolerance for all of them; so does the prototype for the 20x and the Nikon 16x (both above 1 %); this is shown on the page as FAIL.

## 2026-12-13: One validation page; the Cousa as the datasheet-only case (#7, #2; agent's choices, Rob asleep)
**Decision:** (1) One page, "Virtual objective" (`docs/virtual_objective.html`), a section per comparison (Cousa first: the case the model is for), each with its verdict chip, one figure, short text, failures first, the numbers collapsed; chosen over a page per comparison because the comparisons share the tolerances and the field_path conclusion and are each short. (2) **The Cousa** is `objectives/pacific_optica_cousa/` (README, `datasheet.json`, `zemax_reference_values.json`): black-box tier, no prescription. It is traced as Zemax is (collimated beam in at the box's stop, 20.006 mm of air, 0.17 mm N-BK7, water, image at the file's plane), by RayCrafter's surrogate at 920 nm, with the virtual objective (f 20, NA 0.5, n 1) choosing the rays. The box's own RMS wavefront here is checked against Zemax's (`zemax_reference_values.json`; worst difference under 0.001 waves to 3 degrees, within 0.01; the RMS spot also agrees). The virtual objective has no coverslip and water: the real lens is corrected for them and the comparison is of the lens, stated on the page. (3) The datasheet's 20 mm working distance is beyond the virtual objective's rim limit (n f cos(theta_max) = 17.3 mm), which the model refuses; the front-aperture limit is therefore put at the rim (0.999 of it). (4) The nominal scan of +-3 degrees and the usable +-5 degrees are judged separately.
**Why:** The Cousa is the reason the virtual objective exists (a datasheet and no prescription), so it is placed first and its failures are in the same form as the others. The 5 degree line is separate so that the nominal-scan pass is not mistaken for a pass of the whole usable field.
**Review (fresh sonnet agent) and what changed:** statistics for the DLL are now over the rays both objectives pass (the 20x edge is 6.4 % of f NA, not 8.6 %); patent wavefront verdicts are at best focus, acceptance verdicts within the rated field radius; the coma negative control and the Cousa-against-Zemax trace check are information rows (they test the check and the trace, not the model); the tally separates the sphere path's failures. Stated on the page: the Cousa 3 degree wavefront pass is the box's own aberration (0.058 waves) against Marechal, tighter M1 (0.01) would fail it; the surrogate is checked against Zemax only to 3 degrees, so the 4 to 5 degree results and the (absent) vignetting rest on it; the Cousa's datasheet front aperture is constructed at the model's rim limit.

## 2026-12-13: The DLL pupil-position difference is a convention (#7 follow-up; agent's choice, Rob asleep)
**Decision:** The 3.8 to 6.9 % of f NA between the virtual objective and the DLL at the field edge is **not a prototype error and not a plane or distance mismatch**. The DLL's rule (reproduced to 1e-15) refracts a ray on the sphere of radius n f about the on-axis focus and then runs the collimated beam; the prototype places it n f along the ray from its own field point (object-space telecentric) on a plane, not the sphere. Two terms, computed in `dll.py`, explain the difference to rounding (the residual is 0): the sphere centre (n f - t)(L, M) and the DLL's beam running on from the sphere point instead of a plane, tilt x (n f - t N). The difference is ray-dependent, so propagating both to a common plane removes only a per-field mean shift (1.5 to 2.6 % of f NA); 2.3 to 4.3 % remain. Verdict unchanged (FAIL at 1 %), now stated with its cause; the real objectives follow the prototype's mapping better than the DLL's rule (4.2, 1.4, 1.1, 0.8 % against 6.0, 4.1, 4.9, 4.3 %), so the prototype is kept.
**Why:** Like for like was checked by the diagnosis fields in `results/dll.json` (`position_error_after_common_shift_max_over_f_na`, `position_error_beyond_both_terms_max_over_f_na`). A reviewer first found the one-term account explained only half; the second term closed it. The patent comparison (4.2, 1.4, 1.1, 0.8 % against 6.0, 4.1, 4.9, 4.3 %) is in `results/patents.json`.

## 2026-12-13: Hand-over of the objectives to RayCrafter: what was done, what is left (#9; agent's choices, Rob asleep)
**Decision:** (1) The `objective` part kind is **specified, not built**: raycrafter#355 (equations, the plane path and the DLL convention difference, parameters, file format as a new element type without a version bump, GUI and catalogue, the 45 tests to port, the evidence of #7 with failures). Building it is Rob's product decision. (2) **Provenance tags** (`datasheet-only`, `patent-pre-2010`, `patent-post-2010`, `full-prescription`, `measured`, `black-box`) are `CatalogEntry.provenance` in RayCrafter (raycrafter#354) and, for the patent objectives, a manifest column and record key in lens-vault (lens-vault#11, stacked on its dry-objective PR, left open for Rob since it rebuilds a catalogue). The cut is the **filing date** against 2010-01-01 (dates from Google Patents): US 6,501,603 (2001-06-20), JP 2005-189732 (2003-12-26), JP H08-292374 (1995-04-25), US 7,158,310 (2005-08-18): all four, so all nine catalogue records, are `patent-pre-2010`. Every Whitebox black box, the Cousa included, is `black-box`. (3) The Optiland offer is drafted as a comment on evaluation#183 ("Upstream drafts (Rob files)", opened because no general Upstream issue existed; the others are one per topic). Nothing was posted to Optiland. (4) The prototype stays here until RayCrafter has the part kind.
**Why:** The tier says how far to trust an objective's numbers; patents filed before the US worked-example rule are less reliable (#1), and the filing date is a fact that can be checked, unlike the grant or publication dates. Tagging all black boxes rather than the Cousa alone is consistent and costs nothing. The tooltip is the only place the GUI shows it (the browser's details). The agent's choices were reviewed by a fresh sonnet agent (neutral wording for non-US patents, a tolerant read of the key, a test that the tag matches).

## 2026-12-13: Objective transmission from the manufacturer's curve, as extra rows (#73; decided (Rob, 2026-12-14))
**Decision:** An independent figure exists: Evident's published "Transmittance" graph for the
XLUMPLFLN20XW (`reproduction/objective_transmission_independent.json` holds the URLs, the image's
SHA-256 and how it was read). Digitised at 520 nm: 78.9 %, uncertainty ±1.0 point (the reading is
good to about 0.5; the rest is rounding). `acceptance.independent_rows` re-runs the eight
OBA-offset checks (Fig. 5a OBA × 3, Fig. 6b OBA, Dichroic, Lens 1, Lens 2, Detector) with each
place times T, at T and at T minus / plus its uncertainty. A row passes only if it passes at all
three; its worst difference is the largest of the three, and its detail says if the outcome
depends on T. The rows are extras with their own PASS/FAIL; the uncorrected rows and the checks in
`acceptance.py` are unchanged and remain the verdict. The value is not fitted to the
paper or to this reproduction (it was read after the 5-7 point excess was known, by a mechanical
pixel reading of the line's centre).
**Why:** The issue asks for a transmission that does not come from the paper's own numbers (the
MgF₂ estimate was calibrated to them, #45). Treating a pass that depends on where T lies in its
uncertainty as FAIL keeps the extra row from flattering the model. Caveats: the manufacturer does
not say how the curve was measured (typical or per unit, light geometry), and the 2 mm water gap
and the paper's model differ from the real objective. Result: all eight pass, at every end of the
reading uncertainty (not a per-unit spread, which is unknown: about ±3 points on T would flip
Lens 2), worst differences 0.9-2.4 points against the ±3 tolerance. The change alters how an
extra row is reached, so it waited for Rob, who approved the merge on 2026-12-14 (decided (Rob, 2026-12-14)): the independent 78.9 % at 520 nm brings the 8 OBA-offset checks from 5-7 points high to within 0.9-2.4 points.

## 2026-12-14: The simple-model page covers 100 to 1000 µm; the 100 µm runs (#74; Rob's requests)
**Decision:** (1) The page's depths are 100, 200, 400, 600, 800 and 1000 µm, where the light passes
through scattering tissue; 0 µm stays in the JSON files but is neither compared nor discussed (Rob:
at 0 µm there is no tissue above the emitter, and that never happens in his experiments). (2) The
100 µm depth was run on 2026-12-14 for WP7 (`wp7_full_extra_100um.json`, l_s 97.90 µm only, 41 s)
and the simple model (`simple_full_extra_100um.json`, 46 s), with `--depths 100` options of
`score_designs.py` and `simple_model/score.py`: same photons per depth (2^20), 8 replicates, seeds
(17, 1017) and RayCrafter fad9b4a as the existing depths, which are unchanged; `compare.py` merges
the files. The Fig. 6c full run already had 100 µm. fad9b4a cannot open the project files re-saved
at pin 43e7aa4, so the runs used copies with the format version set back and the newer keys
removed (parts and Fig. 6c file from git `a6a831b^`); this reproduced the full run's 200 µm row for
one design exactly. (3) The finding "for a small emitter it picks the wrong detector" and its plot
were removed (it added nothing; the 0.25 mm rows stay in the tables). (4) The depth-trend finding
is rewritten: over 100 to 1000 µm the 2 mm emitter's trend agrees (less light at 1000 µm in all 63
rows in the full model and the simple one), but for 0.25 mm the simple model has more light at
1000 µm than at 100 µm in 47 of 63 rows (the full model in none). "More light from deep than near
the surface" for the 2 mm emitter came from the 0 µm point and is gone. (5) The absolute-values
sentence now says the simple model's numbers cannot be trusted for how much light reaches the
detector, 0.37 to 2.51 times the full model's.
**Why:** Rob's reading of the page. Rejected: re-running every depth (not needed, the seeds are
per depth); running at pin 43e7aa4 (RayCrafter's physics changed since fad9b4a, the old depths
would not match).

## 2026-12-13: The evaluation snapshot now includes the dry UPLSAPO10X
**Decision:** `evaluation_snapshot.py` reads four objectives; snapshot refreshed from evaluation dcabd30b (PR #184, Zemax run of the dry objective: 16 match, 1 partial, 7 fail, the same ray-by-ray and footprint rows as the water objectives). Page text says four, three water and one dry.
**Why:** the dry objective's Zemax output exists now; the page had said it was not in the snapshot.

## 2026-12-14: Aplanatic-objective validation page: structure, tolerances, what is compared (#9; agent's choices, Rob away)
**Decision:** (1) One page, `docs/aplanatic_objective.html` ("Aplanatic objective"), replaces the prototype page `virtual_objective.html` of #7. Nine sections: the idea, how the model works, a verdict table (failures first) with a "when to use which model" box, checks of the model, the paraxial ideal lens, the four patent objectives and the Cousa, the Zemax DLL, the pending Cousa 4 to 5 degrees, and the case for Optiland. The code is `objective_validation/` (scripts, `results/*.json`, `plots/*.png`), run on RayCrafter's own `AplanaticObjective`; `virtual_objective/`, its tests and #7's scripts are deleted (the prototype's rays survive frozen in `objective_validation/prototype_reference.json`, so the port is checked against them). #7's findings are carried over: its tolerances below, its verdicts in the new table, its log entries stay. (2) **Tolerances**, each set before the result was read: model identities 1e-9 mm and 1e-5 waves (double-precision rounding of sums of paths of tens of mm); agreement with the prototype 1e-9 mm; a FieldFalloff fed a table returns it to 1e-3 of the cone (five times the quadrature error of 2e-4); coma 1e-3 waves per mm (the control, an ideal lens with Optiland's own path, shows 24 or more, rounding is 1e-11); pupil position 1 % of f NA (moves the collected cone's edge by 1 %, its light by about 2 %); exit direction 1 % of tan(alpha); wavefront 1/14 wave (Marechal); accepted share 0.05 of the cone (the size of the differences between plausible aperture choices); DLL wavefront 0.01 wave; Zemax wavefront trace 0.01 wave (the evaluation's tolerance). (3) **Against the paraxial ideal lens nothing passes or fails**: the models are meant to differ, so the page reports the difference as DIFFERS and gives the NA at which it reaches 1, 5 and 10 % (5 % is the smallest error in a collected light or a back aperture that changes a design decision and is far above the scattering runs' sampling error). (4) The delivered light of a stand-in against the patent model may differ by 10 % of the patent model's (the replicate spread is under 1 %; 10 % is the accuracy a light budget needs to rank designs). (5) A check fed from the answer (the FieldFalloff built from the patent model's own table) is labelled calibrated, shown as INFO and counted nowhere. (6) The Cousa at 4 and 5 degrees is PENDING (surrogate only; Zemax's file stops at 3); `Cousa_wide_field` in the evaluation repository awaits Rob's Zemax run.
**Why:** Rob asked for a thorough, well-explained page with respect to the paraxial and the patent lens, the case for the upstream feature. A tolerance chosen after the result would be a wish for a pass.
**Rejected:** the sphere path (kept only as the control in `model_checks`), a page per comparison, passing the paraxial lens against a tolerance.

## 2026-12-14: Aplanatic-objective validation: the RayCrafter pin moves to b8c2c28e (#9; agent's choice, Rob away)
**Decision:** The `pyproject.toml` pin of RayCrafter moves to dev commit `b8c2c28e281595c5a20b5f167ec69decac8c13e7`, the first that includes `AplanaticObjective` (RayCrafter #357). The reproduction results re-run at the new pin differ from the committed ones by at most 1.1e-4 in a share, so the committed results were left as they are (not re-committed) and nothing on the other pages changed.
**Why:** the page runs the implementation that ships, not a copy. Checked: the committed JSON of the other pages is unchanged by the move.

## 2026-12-14: Aplanatic-objective validation: the stand-in objective in the phantom (#9; agent's choice, Rob away)
**Decision:** The delivered-light comparison replaces the Olympus patent objective in the reproduction's design "0 Optimised (paper)" by a stand-in made from the datasheet (f 9.005 mm, NA 0.95, water, working distance 2.05 mm; the project's patent model has NA 0.948): its back focal plane is put where the patent objective's back focal point is, the coverslip and source plane move with the sample, and everything behind the objective is unchanged. Kinds: patent model; aplanatic with no field limit; with a datasheet front aperture; with a FieldFalloff from the patent model's own table (calibrated, not independent); and the paraxial lens at the objective's back aperture and at the aperture for the same cone. 131 072 photons, 4 replicates, seed 17, depths 0 to 1000 µm. The paraxial lens matches the detector number within about 20 % by a cancellation (it over-collects at the back aperture by 1.6 to 3.3 times with no limit and is within about 10 % only with the calibrated falloff), and the page says so.
**Why:** a like-for-like comparison holds everything but the objective fixed. Rejected: the MTF at the same cone as a comparison (the tangent law claims bandwidth beyond 2 NA / wavelength, which is non-physical; it is drawn once and explained).

## 2026-12-14: Aplanatic-objective validation page: what the two fresh reviews changed (#9; agent's choices, Rob away)
**Review (two fresh sonnet agents, technical and newcomer):** the code checks are out of the tally and the table gains a "where a difference comes from" column; the "model is good for what it was built for" and "when to use" claims were rewritten to what the evidence shows (the aplanat for pupil geometry, a measured field limit needed, absolute light 14 to 46 % high); the 1 % back-aperture claim now rests on the 20x only (0.13 %; the other three are set equal to 2 f NA); the PSF claim was removed; the Cousa front aperture is stated to be the 17.3 mm stop, not the datasheet's 20 mm; the Cousa wavefront is stated at the box's fixed focus (mostly defocus) and the pending rows that already exceed tolerance on the surrogate are said so; delivered-light ranges are min to max; terms are defined on the page.

## 2026-12-24: Optiland follows RayCrafter's pin (decided, Rob)
**Decision (Rob, 2026-12-24):** this repository follows RayCrafter's Optiland pin. It lists no
Optiland requirement of its own, so a pin move brings the version RayCrafter names (now 0.7.1, was
0.6.3).
**Why:** the old cap, `optiland<0.7`, came with the repository's set-up (a99d221) with no reason
recorded. It equals RayCrafter's own requirement of the time, and it stopped the pin from moving.

## 2026-12-24: The RayCrafter pin moves to 597dc855 (#99; proposed, awaiting Rob)
**Decision (proposed):** the RayCrafter pin moves from b8c2c28e to `dev` commit 597dc855.
`z2_make_inputs.py` takes `local_z` and `transmitted` from their new place, `core.field_launch`. No
verdict changes.
**Why:** #99 needs a coating on a lens the catalogue does not know (raycrafter#316).
**What moved:** the committed results were made at fad9b4a and not made again at the last pin move
(2026-12-14), so the comparison spans two pin moves. Shares of all light emitted are identical, except
at the "Lens 2" place of design 12 (Lens 2 only, plano first). There the full run falls from 49.8 to
37.8 % of the OBA's light at 1000 µm, and by 12.5 points at most (825 µm). RayCrafter now counts a ray
totally reflected at a lens's last face as lost at that lens (raycrafter#314), not at the next place.
Counted directly in the quick run at 1000 µm: 1718 such rays of 14139 at the OBA, 12.2 %. The
design's detector share does not change.
**Shares of the OBA's light are worked out differently** since RayCrafter 6ea755d4 (raycrafter#339),
already in b8c2c28e: the replicates pooled (sum over sum), where the committed results held the mean
of the replicates' own ratios. This feeds the Fig. 5b, Fig. 6c and fall checks. The effect is at most
0.03 combined standard errors; no check's worst difference moves by more than 0.005 points. In
`simple_model` the `oba` and `detector` shares are identical, and `detector_of_oba` changes by at most
1.1e-4 (690 of 786 values; 110 of 131 at 100 µm).
**The OFA's share of the OBA's light is now blank** (NaN), since RayCrafter b2cd9564, also in
b8c2c28e: the OFA comes before the OBA, so the ratio has no meaning. Nothing here reads it.
**Other pipelines:** `user_designs` and `objective_validation` move by far less than a standard error
or by rounding. The showcase's histograms are identical; its screenshots were not taken again.
**Found on the way:** `simple_model.score` failed from RayCrafter 6ea755d4 on, as `model._only` did
not cut the photons' new origins. Fixed, with a test.
**Z2 inputs:** left as they are. At the new pin the rays are the same bit for bit, and so are the
places and the first lost surfaces; image positions and directions of `paraxial_design1` differ by
at most 3e-14 (rounding). The text of `design.zmx` is reproduced only up to b8c2c28e. The
differences: the glass lines carry n_d and V_d; there are part-name comments (`COMM`); one value of
parameter 2 (1) is written in full precision; and in `paraxial_design1` the aspheric parameter 2 of
surface 9 is at the end of its block, not just after `TYPE`. Zemax is expected to read the new text the same; no Zemax
run has shown it.

## 2026-12-24: WP5: the paper's stated coatings as extra rows (#99; proposed, awaiting Rob)
**Decision (proposed):** the checks are also run with the coatings the paper states, and nothing else:
each place times the transmission up to it, from RayCrafter. MgF2 on the objective is one quarter-wave
layer at 520 nm on the 17 air-glass faces; Lens 1 is at OptoSigma's limit for A55 (0.6 % a face); Lens
2 is at Thorlabs' limit (0.5 %). The rows have their own PASS/FAIL and are outside the verdict. **For
Rob to decide:** whether they become the verdict (`acceptance.COATED_IS_PRIMARY`, off; flipping it
also needs the labels in `reproduction/README.md` changed).
**What it does:** full run in focus, 9 of 30 checks fail instead of 17; patent WD, 7 instead of 15.
Every check gained is in Figs 5a and 6b. No Fig. 6c check of the primary designs is fixed in any run,
and Optimised and Lens 1 only get worse. `sensitivity_fig6c_summary.json` has the same sets for the
replacement designs of #98 (`with_losses`, from their runs at RayCrafter b8c2c28e); it chooses none.
**Our assumptions, shown apart as sensitivities:** (1) a bare fused-silica window at every PMT (passes
93.1 %; the paper mentions none; the HC125's is given the H7422's value): 10 fail in focus, 8 with
patent WD, where Fig. 6c Optimised goes from PASS (-1.5) to FAIL (-7.5). (2) That every air-glass face
is coated is our reading of "all lenses": with the objective's outer faces only (one face, as the
front one is in water) it passes 47.6 %, not 78.8 %, and 17 fail in focus. (3) Lens 1 at its vendor's
theoretical curve (0.09 %), or the MgF2 designed for 550 nm (78.5 %): the counts do not change.
**Why:** the paper's model had its coatings in, so the geometric shares compare unlike things behind
the objective. The window was in the coated rows at first; it was moved out because the paper does not
state it (review of PR #106), not for its effect on the agreement. Normal incidence is RayCrafter's
(raycrafter#540 is open); at the real angles the objective passes 1 to 3 % less of the light it
collects (`coating_angle_error.py`). Evident's curve (#73) stays as the independent check.
**Rejected:** the home-made estimate of #45 (0.787 against RayCrafter's 0.788; kept as a test);
applying the real-angle factor to the rows (our own calculation, not RayCrafter's).
**Would supersede, if Rob agrees:** the 2026-12-07 "WP5 objective transmission" entry, for how T is
worked out.

## 2026-12-24: WP5: every design at one RayCrafter commit, and every check by cause (#101; proposed, awaiting Rob)
**Done:** designs 13-36, with the footprint, focus, dichroic-plane and angle scans and the Fig. 5b
comparison (#100), were run again at RayCrafter 597dc855 with the same seeds, photons and focus
settings. Designs 13-36 now all have a full run too. Every result in `reproduction/` is from that
commit. Only the "Lens 2" place of the plano-first designs 18 and 19 moved (raycrafter#314): down by
up to 14.0 points of the OBA's light. Every other value is identical, so at equal settings no
photocathode share, count or PASS/FAIL changed. This replaces "their runs at RayCrafter b8c2c28e" in the #99 entry above.
**Verdicts at quick and full settings differ in four of the designs new to full runs.** Design 17
(Lens 2 only, f1 = 80 mm) fails "roughly halves" (0.65 quick, 0.67 full; limit 0.65). Design 33
(square, Dichroic 2 at 131.2 mm) with the stated coatings fails Lens 1 only (+5.7, +6.1). Designs 24
and 25 (disc, Dichroic 2 at 131.2 and 162.6 mm) with the assumed window fail "detector parallel to the
OBA", as the primary designs do there. None changes a conclusion of #98.
**The rule for causes** (`reproduction/findings.py`; proposed): the paper states three things that the
verdict run leaves out: the coatings, the 5 x 5 mm photocathode, and Dichroic 2, whose place it does
not state. A failing check is *explained* if a committed full run passes it with the first two in, and
with Dichroic 2 at each of the three places tried. It is *tested, not demonstrated* if it passes only
with something the paper does not state, or, for Fig. 5b at l_s 100 µm, by the lens-rim test of #100.
Otherwise it is *unexplained*, with what the paper does not state beside it. "Unexplained" replaces
#101's "not decidable from the paper", as no run shows that the missing statement is the cause.
**What it gives:** 13 pass, 8 explained, 4 tested, 5 unexplained. **Seven of the eight rest on our
reading that every air-glass face of the objective is coated**: with only the outer faces coated they
fail again, and 17 of 30 fail. With Dichroic 2 at 99.8 mm, the square and the stated coatings, Fig. 6c
Optimised (+4.9), Lens 1 only (-2.8) and the fall (-2.4) pass and 6 of 30 fail, with no window
assumed. At 131.2 and 162.6 mm 9 still fail. The place is our assumption, and
Dichroic 2's Ø23 clear aperture is inferred (the paper states 25.4 × 36 mm), so these three stay
"tested". Lens 2 only is unexplained by 0.02 points: plano first with the square it is -6.02 ± 0.19
against ±6, and -5.2 (a pass) in the quick run.
**Why:** one RayCrafter commit removes a caveat from every table. The rule keeps a run that happens to
pass from being called an explanation.
**For Rob to decide (nothing here is changed):** (1) whether the rows with the stated coatings become
the verdict; (2) whether the paper's 5 x 5 mm photocathode replaces the disc of Ø5 mm in the primary
designs; (3) whether the pin stays at 597dc855; (4) whether this rule for causes is the right one.

## 2026-12-24: The RayCrafter pin moves to 85336285, the head of dev (#110; decided, Rob)
**Decision (Rob, 2026-12-24):** "Pin the current dev version of raycrafter". The pin moves from
597dc855 to `dev` commit 85336285, and Optiland follows RayCrafter's own pin.
**Done:** every pipeline was run again in full at the new pin, with the same seeds, photons and focus
settings: all 37 designs and their scans, the WP7 user designs, the simple model, the virtual
objective's validation and the Fig. 5b comparison.
**What moved:** nothing. Every number is identical to the 597dc855 results; only commit names, run dates
and timings differ. No verdict changes.
**Z2 inputs:** made again in a scratch folder, the rays, places and first lost surfaces of all three designs are
the same bit for bit. `paraxial_design1`'s image positions and directions differ by at most 3e-14, and
the text of `design.zmx` differs, both as at the last pin move. The committed inputs are unchanged.
**Found on the way:** `reproduce_zinter_levene` ran every design in the list, so since #98 a full run
would have made designs 13-36 too, and counted them twice in the merged runs. It now runs 0-12.
**Supersedes:** "The RayCrafter pin moves to 597dc855", proposed the same day, and with it question (3)
of "every design at one RayCrafter commit".

## 2026-12-24: The 5 x 5 mm square photocathode is the primary one (#110; decided, Rob)
**Decision (Rob, 2026-12-24):** "square cathode, even though that's weird". The primary designs of the
H7422 paths have the paper's 5 x 5 mm photocathode. The disc of Ø5 mm is a sensitivity run.
**Why it was open:** the paper states 5 x 5 mm (section 2.2), and calls the HC125's cathode "approximately
14 times larger", which fits the square (13.9), not a Ø5 disc (17.6). Hamamatsu's drawing has a Ø5
disc, which is what the module has and what the designs had until now.
**The design numbers keep their places, but the cathodes are exchanged:** 0 and 13, 1 and 14, 3 and
15, 4 and 16, 12 and 19, and 23-28 and 29-34. Designs 5-11, 17, 18 and 36 are now square too; they had
only the disc before. Older entries and issues, and the inputs and output of Z2 and Z3, use the old
numbers: their "0 Optimised (paper)" is design 13 now. The Zemax results are not changed, and the
square has not been traced in Zemax.
**What it changes:** with no surface losses 17 of 30 checks fail in focus, as with the disc, and 16
with the patent WD (15 with the disc). Optimised goes from -8.4 to +10.1 points, and Lens 1 only from
-7.9 to +6.9. "Fig. 6b Detector" now fails and "detector parallel to the OBA" now passes. It is
primary because the paper states it, not because it fits better.
**User designs:** they keep the Ø5 disc, the real module's (2026-12-08, WP7 review fixes).
**Supersedes:** question (2) of "every design at one RayCrafter commit".

## 2026-12-24: The stated coatings go into the primary model; the rule for causes stays (#110; decided, Rob, 2026-12-25)
**Decision (Rob, 2026-12-25):** the paper's stated coatings are in the verdict model. The coordinating
agent chose this on 2026-12-24, when Rob had no opinion; Rob confirmed it when asked directly. `acceptance.COATED_IS_PRIMARY`
is on: the verdict run is now what the paper states, its square photocathode and its coatings. The
window (not stated) and Dichroic 2 (its place is not stated) stay out. The run with no surface losses,
the verdict until now, is a sensitivity, as are the disc, the window and "outer faces only". No
tolerance and no check changed.
**What it gives:** 9 of 30 checks fail in focus and 8 with the patent WD. By cause: 21 pass, none is
explained by Dichroic 2 at every place tried, 3 are tested, 6 unexplained. The drop from 17 is the
coatings alone: 8 checks on the light behind the objective (Figs 5a and 6b).
**Caveats that go with the result:** (1) that every air-glass face of the objective is coated is our
reading of the paper; with only its outer faces coated these 8 checks fail, and 17 of 30 fail. (2) The
losses are at normal incidence, 78.8 % for the objective; at the rays' real angles it is 76.6 to
77.8 % (raycrafter#540 is open).
**Why:** the paper's model had its coatings in, so they belong in the model compared with it, and the
site can show one final model.
**The rule for causes** (`findings.py`) stays: a failing check is explained only if it passes with what
the paper states and the verdict run leaves out. That is now only Dichroic 2, at all three places.
The rule is the agents' (Rob had no opinion on it, 2026-12-24), but for Fig. 5b.
**Fig. 5b (Rob, 2026-12-25):** all three checks are unexplained. Until then the one at l_s 100 counted as
"tested, not demonstrated", for #100's test of the objective's lens rims, and the other two as
unexplained, on the same evidence. Clear rims match the paper inside Ø38 at all three scattering lengths
but not inside the narrower circles, and no treatment of the rims meets #111's test (every circle, depth
and scattering length). So the rim test counts for none of them. The alternative was "tested" for all
three.
**Rejected:** keeping the coated rows as extras. It compares a model with no losses with one that has
them.
**How the choice was made:** (a) Item 3 of issue #110 first recorded that `COATED_IS_PRIMARY` stays off;
the coordinating agent reversed that later the same day (noted on #110). (b) The outcome was known when
the choice was made: #99 and #101 had already given 9 of 30 fails with the coatings in. (c) The square
photocathode alone gives 17 fails in focus and 16 with the patent WD (the disc 17 and 15), so the whole
drop from 17 to 9 comes from the coatings. (d) Rob had no opinion on 2026-12-24. On 2026-12-25 he was
asked directly, was told that the whole drop comes from this choice and that it rests on reading "all
lenses" as every air-glass face of the objective, and confirmed it.
**Supersedes:** the open questions of "the paper's stated coatings as extra rows", and questions (1) and
(4) of "every design at one RayCrafter commit".

## 2026-12-24: The Zemax licence is available again (#110; Rob, 2026-12-24)
**Fact (Rob):** there is a Zemax licence, and runs can be asked for as needed. Earlier entries say that
it ended on 14 December (2026-12-08, Z2 and Z3 cuts); what they cut for that reason can be run. Z3 of
the other three layouts and at l_s 50 and 75 was run the same day (#111).
**What it opens:** repeating Z2 and Z3 with the square photocathode, which no Zemax run has yet.

## 2026-12-25: How Z3 traces the square photocathode (#111; agent's choice)
**Decision (agent):** `--cathode square` makes the detector on the image plane the 5 x 5 mm square
itself (half-widths 2.5 mm, sides along x and y, as RayCrafter's rectangle), with the wide absorbing
plane 1 mm behind it. The square is also applied to the ray paths, as every other opening is, and a run
fails if the two disagree for more than 0.1 % of the rays in the square. It has its own geometry,
RayCrafter values and sets (`full_square`). The test is Z3's, max(4 x combined SE, 0.5 points). The
disc's scene is unchanged.
**Why:** for the disc the detector is only the wide plane, and the opening is applied to the paths
alone. Doing the same for the square would trace the same scene with the same seed again and test
nothing new in Zemax. The plane is not coincident with the square, so nothing rests on which object
governs a shared face. The 0.1 % is for rays within rounding of an edge.
**Evidence without a new run:** the square applied to the rays Zemax traced with the disc scene
(`z3_square_from_disc.py`, `comparison/square_on_disc_rays/`) agrees with RayCrafter's square at all 24
points, to within 0.1 points. Zemax's own square detector object is not in that, so two runs are asked
for (Optimised, 0 and 1000 µm), not 24: the others would retrace the same rays with the same seed.
**Z2 is not repeated for the square:** Zemax never sees the photocathode there. RayCrafter writes the
same `design.zmx` text for designs 0 and 13, and for 1 and 14, and the detector is applied afterwards,
on the Mac, to where each ray lands.
**Status:** the scene with the square detector has not been run in Zemax.

## 2026-12-25: Zemax's own square detector: two runs (#111; a result, recorded by the agent)
**Result, not a decision:** Rob ran set `full_square` (Optimised, 0 and 1000 µm; session
`full_square_20261225T144556Z`). It passes Z3's test at every place, on the rays that pass every lens
in order; the detector and the test on the paths agree for every such ray.
**The detector's own readings,** which count every ray that lands on it: 13.50 and 7.99 % of the
emitted light, against RayCrafter's 13.37 and 7.46. The second is outside the 0.5-point tolerance.
The light off the imaging path is #123.
**Supersedes:** on this point only, "The 5 x 5 mm square photocathode is the primary one" (the square
"has not been traced in Zemax") and the status line of "How Z3 traces the square photocathode".

## 2026-12-25: The objective's lens rims: the site stays as it is, RayCrafter does not model that light (#123; Rob, 2026-12-25)
**Decision (Rob):** he agreed to two proposals of the coordinating agent.
1. The site is left as it is: it does not name clear rims as a candidate cause of the three Fig. 6c
   checks they bring within tolerance (Optimised, Lens 1 only, the fall with depth). It already says
   that Zemax carries this light with clear rims and that the paper's treatment is unknown.
2. RayCrafter will not model light outside the imaging path.

**Why:** for both, the light is probably not real in a mounted objective. This is an inference: the
patent gives no mounts. The evidence, for and against, is on #123.

## 2026-12-25: The simple model at the emitter sizes in use, Ø1.0 and Ø1.5 mm (#127)
**From Rob (2026-12-25):** his typical emitters are Ø0.5, 1.0 and 1.5 mm; he approved the runs; the
simple-model page leaves the site for the agent docs.
**The agent's choices:** (1) The user designs were run with both models at emitter radius 0.5 and
0.75 mm, with the settings of the committed runs of Ø0.5 and Ø4 mm: l_s 97.90 µm, 0 to 1000 µm by 200 and
100 µm, 2^20 photons a depth in 8 replicates, seeds 17 and 1017, the same project files, RayCrafter
85336285. (2) The sizes are a list of their own (`simple_model/score_sizes.py`) with their own result
files, so `score_designs.EMITTER_RADII_UM`, the committed results and the user-design verdicts are
unchanged. (3) No rule of the comparison changed. Two numbers were added to it: the standard error of
the light a pick loses, and how many rows rise with depth by more than 2 standard errors. (4) The page
builder and its tests are kept, not built; the result is in `agent_docs/off_the_site.md`. (5) The site's
table headers are no longer put in capitals, because "µm" read "MM".
**Result:** the simple model picks the best design and detector at 0, 1, 3 and 6 of 6 depths for Ø0.5,
1.0, 1.5 and 4 mm; a wrong pick loses 24 to 32 % of the light. It is not to be used to choose designs.
**Why:** the two sizes compared until now were the smallest he uses and one larger than any he uses.
