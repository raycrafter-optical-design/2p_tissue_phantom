# Olympus 20×/0.95W water objective from US 6,501,603 B2

The prescription Zinter & Levene (2011) used for their objective ("Olympus 20X 0.95NA
(XLUMPLFLN 20XW)", modelled "using the data available in the U.S. Patent 6,501,603 B2"), transcribed
for issue #20. The build, the checks and the test are in `phantom_tools/olympus_patent.py` and
`tests/test_unit/test_olympus_patent.py`. Run `uv run python -m phantom_tools.olympus_patent`.
The `.zmx` files, the RayCrafter user part and the apertures (issue #21) are described from
"Forward model, apertures and the RayCrafter part" on.

## Source

- **US 6,501,603 B2**, T. Kasahara, Olympus Optical Co., "Microscope objective lens". Priority
  JP 2000-214076 (2000-07-14), filed 2001-06-20, granted 2002-12-31. Pre-2010 patent.
- Read from Google Patents (`US6501603B2`): the full text, and the PDF
  (`patentimages.storage.googleapis.com/f4/46/e9/67ad0174b44df7/US6501603.pdf`, columns 9–11).
  The tables were parsed from the full text and checked digit by digit against the PDF scan, by
  the transcribing agent and again by the independent PR review (by program against the text, then
  by eye against 300–400 dpi crops). They agree.

## Which example

The patent has six embodiments. None is NA 0.95. Two are 20× water-immersion designs with
NA 0.94, and both are transcribed:

| Embodiment | β (with f = 180 mm tube lens) | NA | F | WD | Immersion |
|---|---|---|---|---|---|
| 3 (Table 3, 27 surfaces) | −20× | 0.94 | 9.006 mm | 2.04 mm | n_d 1.333, ν_d 55.79 |
| 4 (Table 4, 26 surfaces) | −20× | 0.94 | 9.005 mm | 2.05 mm | n_d 1.333, ν_d 55.79 |

(Embodiment 1 is 20×/0.8 dry, 2 is 20×/0.9 water, 5 and 6 are 60× and 100× oil.) The paper does
not say which embodiment it used. **Embodiment 4 is the default** (`DEFAULT_EMBODIMENT`);
Embodiment 3 stays available. The evidence is the Zemax panel of the paper's Fig. 2 (PMC
open-access PDF, PMC3482884, figure at 1024 × 636 px; panel about 150 × 560 px), and is moderate:

- G1B shows **two** cemented components and no separate singlet (Embodiment 4: 8.9 mm doublet,
  12.7 mm triplet; Embodiment 3: doublet, doublet, meniscus singlet).
- The first G1B component's cemented surface is convex toward the object, as Embodiment 4's
  r7 = +16.32; Embodiment 3's r7 = −11.99 would curve the other way.
- The second component has two strongly curved internal interfaces (Embodiment 4's triplet), and
  G2A's cemented interface is drawn flat (Embodiment 4's r14 = ∞).

Rob to confirm.

## Files

| File | What |
|---|---|
| `us6501603_table3_as_printed.csv`, `us6501603_table4_as_printed.csv` | The tables **exactly as printed**: surface, R, D, n_d, ν_d. Blank n_d/ν_d means air. Plane = `inf`. |
| `us6501603_stated_values.json` | What the patent states: β, NA, F, WD, immersion liquid, tube lens, Conditions (1) and (6)–(8), and the surface ranges of the groups those conditions use. |
| `corrections.csv` | Corrections to the printed tables, one row each with its reason. **Empty: none were needed.** |
| `glass_substitutions.csv` | Catalogue glass for each printed (n_d, ν_d), with the catalogue values and the difference. |
| `closure_check_output.txt` | Output of the check script. |
| `apertures.json` | **Inputs** to the aperture derivation (field radius, margin, edge limits, Gauss stop position) and the named variants (default: Ø 17.1 mm OBA, no Gauss stop). Edit, then re-derive. |
| `apertures_embodiment4.csv` | **Result** of the derivation, one row per surface: needed radius at each field, wanted, chosen semi-diameter and why. |
| `olympus_xlumplfln20xw_us6501603_emb4.zmx` | The forward `.zmx` (default: Ø 17.1 mm OBA as the stop), catalogue (Ohara/Schott) glass. |
| `olympus_xlumplfln20xw_us6501603_emb4_model_glass.zmx` | The same with model glass (n_d, ν_d as printed). |
| `user_part/Olympus XLUMPLFLN20XW (US6501603).raycrafter-part` | The RayCrafter user part (copy of the file RayCrafter saves). |
| `olympus_xlumplfln20xw_us6501603_emb4_gauss_stop.zmx` | The variant with the assumed Gauss-gap stop (NA 0.94), catalogue glass. |
| `forward_checks_output.txt`, `forward_checks_results.json` | Output of `phantom_tools/olympus_forward_checks.py`: text, and the numbers the README's collection tables are copied from (a test compares them). |

**Units:** mm; n_d and ν_d at the d line (587.56 nm). Surfaces are numbered from the object
side; D is the on-axis spacing to the next surface and the glass after a surface is on its row.

## What the patent does not give

- **No semi-diameters, no front or rear aperture, no stop position.** The reversed closure build
  leaves the semi-diameters to Optiland. The apertures of the forward model (stop, clear
  semi-diameters, back aperture) are our own assumptions, derived and explained in "Forward model,
  apertures and the RayCrafter part" below (#21).
- **No glass names**, only n_d and ν_d.
- **No tube-lens prescription**: only that β assumes an f = 180 mm imaging lens.

## Checks (Optiland 0.6.3)

The objective is built **reversed**: a collimated beam of diameter 2·F·NA = 16.93 mm enters the
rear lens (the stop) and focuses into water. On axis this is equivalent to sample → back aperture.

| Check | Embodiment 3 | Embodiment 4 |
|---|---|---|
| EFL (paraxial; stated F) | 9.0055 mm (9.006) | 9.0055 mm (9.005) |
| Condition (1) D/F (stated) | 8.913 (8.914) | 8.911 (8.911) |
| Condition (6) r_n/r_p (stated) | 0.3698 (0.369) | 0.3607 (0.361) |
| Condition (7) F/F_g2a (stated) | −0.6091 (−0.609) | −0.2883 (−0.288) |
| Condition (8) F/F_g2c (stated) | −0.0429 (−0.043) | −0.0359 (−0.036) |
| Paraxial WD, imaged to infinity (stated) | 2.0442 mm (2.04) | 2.0498 mm (2.05) |
| Real NA in water for Ø 2·F·NA | 0.9401 | 0.9404 |
| d-line best-focus WD (stated) | 2.0446 mm (2.04) | 2.0503 mm (2.05) |
| On-axis RMS WFE at best focus, d / 520 nm | 0.016 / 0.018 waves | 0.015 / 0.015 waves |

Both close with no corrections. Conditions (6)–(8) check the front meniscus and every surface
of the Gauss sets G2A and G2C, so together with the EFL, D/F and WD most single-digit typos
would show (the tests check all of them). The real marginal ray reaching NA 0.94 for a 2·F·NA beam shows
the sine condition holds. Both are diffraction-limited on axis (Strehl ≥ 0.95) at the d, F, C, g
lines and 520 nm, each at its own best focus; the focal shift across d–F–C–g is within 2 µm. With
the catalogue glasses the EFL changes by under 0.001 mm and the RMS by under 0.01 waves.

Embodiment 3 at its printed WD (2.04) has 0.87 waves RMS, because best focus is 4.6 µm further
out (2.0446). That is within the rounding of the printed 2.04, so it is not a transcription error.
The small mismatches elsewhere are also rounding: Embodiment 3's D/F is 8.9139 (prints as 8.914)
with the best-focus WD 2.0446 instead of the rounded 2.04, and the computed F (9.00549 and
9.00551) sits at the rounding boundary of the printed 9.006 and 9.005.

The chromatic results with **model glasses are an extrapolation**: `AbbeMaterial` builds each
glass from n_d and ν_d only, with no partial dispersion. This is an apochromat built on
FPL51/FPL53-type glasses, so the g-line and secondary-spectrum numbers depend on partial
dispersion. The catalogue build is the more meaningful chromatic check; it also passes
(Strehl ≥ 0.96 at d, F, C, g and 520 nm).

## Assumptions

1. **Model glasses** from the printed n_d and ν_d (Optiland `AbbeMaterial`, Buchdahl model)
   are the reference build. The patent defines its glasses only by these two numbers.
2. **Catalogue glasses** (`glass_substitutions.csv`, for #21's `.zmx`): the nearest Ohara or
   Schott glass in Optiland's database, preferring an exact n_d. The listed catalogue n_d and
   ν_d were computed from Optiland's dispersion data. Eight of eleven match exactly; fused silica
   (LITHOSIL-Q, Δn_d −0.00009, Δν_d −0.11), ν_d 81.08 (S-FPL51Y, Δν_d +0.06) and ν_d 94.99 (FPL53,
   Δν_d −0.03) do not. Several matches (SSL2, BPM4, PBM2Y, PBM3, PBM8, FPL53) are legacy Ohara
   glasses of the patent's era; Zemax may need its legacy Ohara catalogue for them.
3. **Water** is the patent's model liquid (n_d 1.333, ν_d 55.79) in both builds.
4. **NA 0.94 (patent) or 0.95 (paper).** The patent's designs are NA 0.94; Zinter & Levene and
   Olympus quote 0.95. The default model has no internal stop and a Ø 17.1 mm back aperture, which
   gives NA 0.948; the patent's 0.94 is the `gauss_stop_na_094` variant. Rob to choose.
5. **No cover glass.** Embodiments 3 and 4 are designed for water with no cover glass (the
   patent specifies a 0.17 mm cover glass only for the oil Embodiments 5 and 6). The phantom
   reproduction (plan §1.2) puts a 100 µm glass coverslip in the water path. For Embodiment 4 an
   N-BK7 plate of 0.1 mm adds about **0.24 waves RMS** of spherical aberration at 520 nm on axis
   after the best refocus (0.015 waves without it; independent review estimate 0.23). Geometric
   collection, which is what the paper measures, barely changes. The `.zmx` and user part (#21)
   and WP5 must not imply that the design is corrected for a coverslip.
6. **Product name.** The paper calls the objective "XLUMPLFLN 20XW". Olympus's current
   XLUMPLFLN20XW is NA 1.0; the NA 0.95 product was, as far as we know, the earlier XLUMPlanFl
   20×/0.95W. This folder keeps the issue's name. Flagged for Rob.

## Forward model, apertures and the RayCrafter part (#21)

**Orientation.** The patent lists surfaces from the object side, so the forward model is the
patent's own order, unreversed: the emitter in water 2.05 mm in front of surface 1, light going
left to right, leaving the last surface collimated. (`olympus_patent.py` reverses it only to
check closure.) The default `.zmx` has the object (surface 0) in the patent's water (n_d 1.333,
ν_d 55.79), 26 lens surfaces and a Ø 17.1 mm aperture at the rear vertex.

### Apertures: every choice and its reason

The patent gives none, and **these apertures decide how much light the model accepts**, so each
is an assumption of ours. The inputs are in `apertures.json` and the result in
`apertures_embodiment4.csv` (never constants in code); `uv run python -m phantom_tools.olympus_forward --derive`
rewrites the CSV and a unit test fails if the two disagree. `overrides_semi_diameter_mm` in the
JSON replaces any single value.

| Choice | Value | Reason |
|---|---|---|
| **Back aperture (OBA)** | **Ø 17.1 mm at the rear vertex**, marked `is_back_aperture`, and the aperture stop of the default model | The plan, issue #21 and the paper's own definition of θ_f (tan θ_f = (D/2 − 8.55)/58.45) use Ø 17.1. On axis it cuts nothing (the NA 0.94 marginal ray reaches 8.48 mm at the rear vertex), so it sets the on-axis NA at **0.948**, the paper's and Olympus's 0.95. |
| **Gauss stop** | **None by default.** Variant: in the 6.5 mm air gap between surfaces 15 and 16, 3.25 mm from each, radius 5.215 mm (on-axis NA 0.94 marginal ray) | The patent gives no stop; this one was our guess. It only caps the on-axis NA at the patent's 0.94: **off-axis collection is the same with or without it** (table below). It matters for the pupils and vignetting Zemax reports in sequential mode, not for collection. **Rob may override the default**: `default_variant` in `apertures.json` (`gauss_stop_na_094` for the patent NA), then re-derive. |
| **Field radius** | 0.66 mm | Rated field of a 20× objective with FN 26.5 (26.5 / 20 / 2), unverified (the XLUMPLFLN line may be FN 22). Fields 0, 0.33, 0.54 and 0.66 mm are used for the derivation. **It does not affect collection** (below). |
| **Needed radius** | Largest ray radius at each surface, over the NA 0.95 cone from object points at those fields, for rays that pass the OBA | Real ray traces (`olympus_forward.derive_semi_diameters`), not paraxial. |
| **Mechanical margin** | + 0.2 mm, rounded up to 0.05 mm | A lens mount needs something outside the beam. **It does not affect collection** (below). |
| **Edge thickness** | Glass pieces at least 0.1 mm thick and air gaps at least 0.05 mm at the rim; each surface flat beyond its own clear aperture | Keeps every edge positive. Where a surface cannot be as wide as the beam needs, it is **cut back, and light is lost** (next point). |

**What decides the collected light.** The fall-off with distance from the axis is the patent's
own geometry, not the choices above. The front element is the limit: surface 2 is a sphere of
radius 2.339 mm, so the 1.65 mm silica plate has zero edge at a clear semi-diameter of 2.235 mm
(0.1 mm of edge at 2.201 mm), against 2.18 mm for the on-axis marginal ray. The rear lens
(surfaces 21 to 26, the 23-24 air gap closing at 6.545 mm) is the other limit. Making **every**
lens as wide as the 0.1 / 0.05 mm edge rule allows gives the same collection as the derived
apertures at every distance tried (the "as wide as allowed" row), so the field radius, margin
and rounding have no effect on it; the zero-edge row is the physical upper bound, about 5 %
higher at 0.66 mm.

Collected share of all the light an isotropic emitter radiates (%):

| Emitter distance from the axis (mm) | 0 | 0.1 | 0.33 | 0.66 | 1 | 1.5 |
|---|---|---|---|---|---|---|
| Default: back aperture O17.1 mm at the rear vertex is the stop (on-axis NA 0.948, the paper's 0.95) | 14.80 | 13.95 | 11.67 | 8.62 | 5.50 | 1.14 |
| Assumed stop in the Gauss air gap sized to NA 0.94 (the patent's), back aperture O17.1 mm | 14.58 | 13.92 | 11.67 | 8.62 | 5.50 | 1.14 |
| Sensitivity: Gauss stop, back aperture O18.63 mm (the rear lens's own clear aperture, the first version of this model) | 14.58 | 14.10 | 12.08 | 9.30 | 6.44 | 1.87 |
| Sensitivity: back aperture O16.93 mm (2 F NA), no Gauss stop | 14.47 | 13.76 | 11.52 | 8.48 | 5.39 | 1.11 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 14.80 | 14.38 | 12.15 | 9.04 | 5.87 | 1.34 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 14.80 | 13.95 | 11.67 | 8.62 | 5.50 | 1.14 |

The same over the row's own on-axis share:

| Emitter distance from the axis (mm) | 0 | 0.1 | 0.33 | 0.66 | 1 | 1.5 |
|---|---|---|---|---|---|---|
| Default: back aperture O17.1 mm at the rear vertex is the stop (on-axis NA 0.948, the paper's 0.95) | 1.000 | 0.943 | 0.789 | 0.582 | 0.372 | 0.077 |
| Assumed stop in the Gauss air gap sized to NA 0.94 (the patent's), back aperture O17.1 mm | 1.000 | 0.955 | 0.801 | 0.591 | 0.377 | 0.078 |
| Sensitivity: Gauss stop, back aperture O18.63 mm (the rear lens's own clear aperture, the first version of this model) | 1.000 | 0.967 | 0.829 | 0.638 | 0.442 | 0.128 |
| Sensitivity: back aperture O16.93 mm (2 F NA), no Gauss stop | 1.000 | 0.951 | 0.796 | 0.586 | 0.373 | 0.077 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 1.000 | 0.972 | 0.821 | 0.611 | 0.397 | 0.091 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 1.000 | 0.943 | 0.789 | 0.582 | 0.372 | 0.077 |

(From `forward_checks_results.json`; `uv run python -m phantom_tools.olympus_forward_checks`
regenerates it and a unit test fails if these tables are not the generated ones. The rows with a
different back aperture have their lens apertures re-derived for it. Each point is 72 azimuths ×
200 equal-solid-angle rings, converged to 0.1 %: at 0.66 mm 8.619, 8.613, 8.616 and 8.611 % for
50, 100, 200 and 400 rings. An isotropic emitter in water sends 14.55 % of its light into an ideal
NA 0.94 cone.) RayCrafter's own `compute_collection` agrees with the forward trace to 0.3 %
(14.83 against 14.80 %, 12.76 against 12.75 % and 10.67 against 10.66 % for emitters spread over
discs of 0, 0.33 and 0.66 mm radius).

**Where the stop images, and F′.** In the default model the stop is the OBA, so the exit pupil is
at the rear vertex, the entrance pupil 4.0 mm in front of the first vertex, in the water, and the
chief ray from the 0.66 mm field edge leaves the object at 18.4°. With the Gauss-stop variant the
exit pupil is **37 mm inside the objective** (in front of the rear vertex), the entrance pupil 8.2 mm
in front of the first vertex and that chief ray leaves at 6.1°. (Same collection, different pupils.) The
paraxial back focal point F′ is **virtual, 54.4 mm in front of the rear vertex, 2.2 mm past
surface 10 inside the cemented triplet (surfaces 9 to 12)**: no stop in an air gap makes this
design telecentric on the object side, and the plan's fallback "OBA at the back focal plane" would
put the OBA inside the glass. The OBA is therefore at the rear vertex, as the paper defines it.
The collimated beam from one object point is about 2·F·NA wide but its centre moves across the
rear lens with the object point (widest ray 8.47 mm from the axis at 0 and 10.73 mm at 0.66 mm,
before any aperture), so a hard Ø 17.1 mm aperture takes a growing share of the light as the
emitter moves off axis, which is the fall-off in the table. Ø 18.63 mm (the rear lens's own clear
aperture, this model's first version) would raise the OBA curves at depth by about 8 to 17 %
relative at 0.66 to 1 mm (9.30 against 8.62 % at 0.66 mm, 6.44 against 5.50 % at 1 mm); a
hard Ø 16.93 mm (2·F·NA, with the patent's NA) cuts about 0.5 % of the on-axis cone (the marginal rays reach 8.47 mm, not F·NA = 8.46 mm).

**The front annulus.** The model is a thin silica plate in a glass cup, and the patent's drawing
has a flat annulus around the front lens. A flat annulus flush with the silica face, drawn as glass
(S-YGH51), passes light beyond NA 0.94 even on axis (1.37 times the NA 0.94 cone in the PR reviewer's
independent trace; the excess is unimaged ghost light). **A real objective blocks it with its metal nose, so
cutting at the front lens's edge, as this model does, is correct.** A Zemax non-sequential model
of this objective (WP6, #34) therefore needs an explicit absorbing ring there, or it collects that
light and biases the OFA/OBA comparison.

### The `.zmx` files

Written by Optiland, read by RayCrafter's `load_zmx` and written again by RayCrafter's `save_zmx`
(`phantom_tools/olympus_user_part.py --write`), so they are in RayCrafter's own export form
(`FLOA`, real ray aiming, fixed `DIAM`/`MEMA`/`CLAP` on every surface). Three object-height fields
(0, 0.33 and 0.66 mm, `zmx_field_heights_mm` in `apertures.json`), one wavelength (520 nm).
Float noise in a few numbers (`DISZ 2.0499999999999972`) is cosmetic.

- **Three files.** `..._emb4.zmx` (default: catalogue glass, Ø 17.1 mm OBA as the stop),
  `..._emb4_model_glass.zmx` (the same with model glass) and `..._emb4_gauss_stop.zmx` (catalogue
  glass, the Gauss stop sized to NA 0.94 and the Ø 17.1 mm OBA).
- **Glass.** The catalogue file names Schott LITHOSIL-Q, and Ohara S-YGH51, S-FPL51Y, S-BSL7 and
  the legacy glasses SSL2, FPL53, BPM4 and PBM2Y (embodiment 4 uses no PBM3 or PBM8), as
  chosen in `glass_substitutions.csv` (n_d and ν_d within 0.0001 and 0.11 of the patent's).
  **Zemax's Ohara catalogue may not hold the legacy names**; that has not been checked in Zemax
  (it needs Rob's run). If it does not, use the model-glass file, which uses the printed n_d and ν_d
  (the chromatic behaviour then follows Zemax's model-glass formula, not real dispersion).
- **Water** is the patent's model liquid as `___BLANK 1 0 1.333 55.79`. (Optiland writes a model
  glass with the index at 520 nm, which Zemax would read as n_d; the writer here corrects it.)
  RayCrafter's own `WATER` (Daimon, 20 °C; n 0.0004 higher at 520 nm) moves best focus 1.6 µm and
  gives 0.034 waves RMS at best focus, still diffraction limited; the phantom medium (n 1.335) and
  the coverslip are for WP5.
- **Working distance** is the printed 2.05 mm. On axis at 520 nm best focus is 0.8 µm nearer, and
  at this NA that alone is 0.18 waves RMS at the printed value against 0.019 at best focus, so
  check on-axis quality after refocusing, not at the printed WD.
- **No cover glass**, as in the patent (see Assumption 5 above).
- The image surface is a plane 1 mm behind the rear aperture. The output is collimated, so for
  wavefront or spot analysis in Zemax set **Afocal image space**.
- **RayCrafter reads the object NA of these files wrongly** (0.77 for the default, 0.73 for the
  Gauss-stop file, not 0.95 and 0.94): raycrafter-optical-design/RayCrafter#ISSUE_NA. Set the
  field NA by hand after importing a file (the checks do); the user part is not affected.

### The RayCrafter user part

`user_part/Olympus XLUMPLFLN20XW (US6501603).raycrafter-part` is what RayCrafter's `save_part`
writes (`user_parts.part_from_elements` on the imported lenses of the default `.zmx`). **Copy it into your RayCrafter parts
folder** (`~/Library/Application Support/RayCrafter/parts` on macOS) to use it; nothing in this repository writes there.
It holds 9 lenses ("Olympus L1" to "L9") and the back aperture ("Olympus back aperture", Ø 17.1 mm),
first vertex at z = 0. There is no internal stop; the Gauss-stop variant is the `.zmx` only.

To use it for collection: insert it, put the source plane 2.05 mm in front of the first vertex
with the source medium set to water (custom, n_d 1.333, ν_d 55.79; with RayCrafter's own water
the on-axis collection is 14.80 % instead of 14.83 %), make the fields object points,
and **mark the last element ("Olympus back aperture") as the back aperture**. A RayCrafter user
part does not store `is_back_aperture`, so the mark is lost on insertion; unmarked,
`collection.py` takes the first lens as the objective (`objective_last_surface` 3 instead of 27).
This is RayCrafter issue raycrafter-optical-design/RayCrafter#308 (being fixed); an
`xfail(strict=True)` test in `tests/test_unit/test_olympus_user_part.py` asserts the wanted
behaviour and will start failing when it is fixed. `phantom_tools/olympus_forward_checks.py` shows
the recipe in `design_with_part`.

### Checks in RayCrafter

`uv run python -m phantom_tools.olympus_forward_checks` (output `forward_checks_output.txt`, numbers
in `forward_checks_results.json`), on the user part inserted into a design:

| Check | Result |
|---|---|
| EFL, model-glass file, d line (stated F 9.005; paraxial 9.0055) | 9.0055 mm |
| EFL, part with catalogue glass, d line / 520 nm | 9.0065 / 8.9998 mm |
| NA in water: collected share of all light, on axis, default part | 0.14829 = NA 0.9475 (the paper's 0.95) |
| Same, Gauss-stop `.zmx` (marked, field NA set to 0.94) | 0.14566 = NA 0.9405; ideal NA 0.94 is 0.14548 |
| On-axis RMS wavefront at 520 nm, NA 0.94 pupil, at best focus | 0.0185 waves (limit 1/14 = 0.071) |
| Same, whole accepted pupil (NA 0.947) | 0.0195 waves at best focus |
| Same, at the printed WD 2.05 mm | 0.177 waves (best focus 0.8 µm nearer) |
| Back aperture marked: `objective_element_index` / `objective_last_surface` | 9 / 27, all 10 elements in `objective_only` |
| Edge thickness | positive for every glass piece and air gap (smallest 0.05 mm, the 23-24 air gap) |

## Licence

US patents are public documents. The USPTO's position is that the text and drawings of a patent
are typically not subject to copyright, and this patent carries no copyright notice. A lens
prescription is numerical data. The patent itself expired in 2021 (Google Patents: "Expired –
Lifetime, expires 2021-08-01"; the Japanese counterpart lapsed for unpaid fees), so using the
design is not restricted either. We see no obstacle to committing the transcription or a derived
`.zmx`, with this source cited. **This is not legal advice; Rob to confirm** before a `.zmx`
derived from it is published (plan §5 point 5).
