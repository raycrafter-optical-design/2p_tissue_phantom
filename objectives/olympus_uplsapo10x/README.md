# Olympus UPLSAPO10X dry objective from US 7,158,310 B2

A dry (air) 10x/0.4 microscope objective prescription transcribed from the Olympus patent below,
for issue #2 (the fourth reference objective: the three others dip into water), in the same form
as the water objectives (`../olympus_lumplfln40xw/README.md`). The build and checks are the
generic `phantom_tools/patent_objective*.py`, driven by `objective.json` here; the tests are
`tests/test_unit/test_patent_objectives.py`. Run
`uv run python -m phantom_tools.patent_objective olympus_uplsapo10x`.

**The match of this patent to the product is not confirmed.** The patent's embodiments 4 and 5
are 10x, NA 0.4, F = 18 mm, field number 26.5, for a 180 mm tube lens and a 0.17 mm cover glass:
the published figures of the Olympus **UPLSAPO10X** (Universal Plan Super Apochromat 10x/0.40,
f = 18 mm, FN 26.5, cover glass 0.17 mm), and the patent's claims (UV to near-infrared
transmission, little auto-fluorescence) fit that family. **But** the products' working distance is
3.1 mm (vendor pages, unverified extracts), the patent's is 3.8 mm (embodiment 4) and 3.949 mm
(embodiment 5), so neither is the product's own prescription as it stands. The patent does not name
a product. Treat this as "an Olympus 10x/0.4 plan apochromat of that generation", **inferred**.

## Source

- **US 7,158,310 B2**, M. Sakakura and Y. Fujimoto, Olympus Corp., "Objective lens system for
  microscope", filed 2005-08-18 (application 11/206,089), priority JP 2004-247975 and
  JP 2004-248065 (2004-08-27), granted 2007-01-02. Google Patents status: Expired - Lifetime.
  The patent is from before 2010 (the preference in issue #2 was for later ones); its worked
  examples close to 0.002 % in F and 0.01 % in WD (below), which is the evidence that matters.
- Read from the PDF on Google Patents (columns 13 and 14, **page images**, read digit by digit)
  and from Google's text of the patent (which has OCR mistakes, e.g. in embodiment 4's last
  row). The tables and the imaging lens printed there were put in `us7158310_*_as_printed.csv`.
- **Embodiments 4 (default) and 5**, both F = 18 mm, 10x, NA 0.4, FN 26.5, are transcribed
  (the first composition: surfaces r1 to r15, nine glasses, 15 surfaces). Embodiments 1 to 3 are
  4x/0.16 (f 45 or 18), 6 to 8 are 40x/0.9 (second composition): **not transcribed**. The
  imaging lens (F = 180 mm, common to all) is transcribed.
- **A printing error:** embodiment 4's last lens prints "r14 = infinity" and then "r14 = 3.0324,
  n9 = 1.49700, v9 = 81.54". The second is the thickness d14 (it is in the d column; embodiment 5
  prints d14 = 3.2380 there). Entered as d14 = 3.0324; the prescription closes with it (F 17.9997
  mm). Not a correction of a number, so `corrections.csv` stays empty.

## Why this objective (choice, with rejected candidates)

Asked for: a dry, low-to-mid NA (about 10x/0.3-0.45 or 20x/0.5), infinity-corrected objective from
a patent with a complete worked example (r, d, n_d, nu_d and the stated F, NA, WD, magnification),
ideally resembling a real product. Searched 2026-12-13 (Google Patents text and PDFs, web search).

| Candidate | Why not |
|---|---|
| **US 7,158,310 B2, emb. 4 (chosen)** | 10x/0.4, F 18, WD printed, cover glass printed, 180 mm imaging lens printed; closes to 0.002 %. Pre-2010 (filed 2005). |
| US 7,982,961 B2 and US 2010/0177404 A1 (Olympus, filed 2010-01) | Dry 20x, but NA 0.8 to 0.95 (F 9): not low-mid NA; the working distance is not printed. |
| US 11,199,687 B2 (Olympus, filed 2019) | Dry 20x/0.8 to 0.9, F 9, cover glass 0.17: NA too high; WD not printed (only the spacing after the cover glass). |
| US 5,729,391 (Nikon, filed 1997) | Dry plan apochromat 20x/0.75 with WD 1.4 mm printed, but NA 0.75 and a 1997 design. |
| US 9,341,832 B2 (Nikon, filed 2013) | 50x to 150x: wrong magnification range. |

No post-2010 patent with a complete low-NA dry example was found; Rob may know a better one. The
10x/0.4 f = 18 mm design here was preferred to the 20x/0.75-0.9 ones because NA 0.4 is the
range asked for and the patent prints all the numbers a check needs.

## Which embodiment

| Embodiment | Surfaces | beta | NA | F | WD (to the cover glass) | Front lens |
|---|---|---|---|---|---|---|
| **4 (default)** | 15 | -10 | 0.4 | 18 mm | 3.8 mm | R1 = -10.0179 mm, d1 = 6.067 mm |
| 5 | 15 | -10 | 0.4 | 18 mm | 3.949 mm | R1 = -5.9965 mm, d1 = 2.982 mm |

Which embodiment is nearer the product is not established; **embodiment 4 is the default**
(`default_design` in `objective.json`) as the first 10x example and the one whose WD (3.8 mm) is
nearer the product's 3.1 mm. Embodiment 5 is transcribed and checked with the same closure
(alternative, not in the catalogue yet). Rob to confirm.

## The cover glass and the working distance

The patent states "a cover glass plate used in each of the first through fifth embodiments has a
thickness of 0.17 mm, a refractive index of 1.521 for the d-line and an Abbe's number of 56.02".
It is **not in the surface table**, and the patent does not say where the WD is measured from.
**Checked: the WD is the air gap from the cover glass's front face to the first lens vertex**, the
object being at the glass's back face. Paraxially an object in air at 3.9117 mm focuses at
infinity; 3.9117 - 0.17/1.521 = 3.7998 mm = the printed 3.8 mm (embodiment 5: 4.0603 - 0.1118 =
3.9486 mm against 3.949). The objective is therefore modelled with the glass, as a model glass of
the printed n_d and nu_d (always, as the water of the other three is), and:

- **Without the cover glass** the same prescription is still diffraction-limited but 10 times
  worse: best focus at WD 3.909 mm and 0.035 waves RMS at 520 nm, against 0.003 waves with it.
  The glass is part of the design, as for any dry objective of this kind; a sample without a
  coverslip is a different (slightly aberrated) use.
- **The catalogue file has no cover glass**: it is the lenses only, as for the water objectives,
  with the object in air at the printed WD. A user puts the glass in front as a window (n_d 1.521,
  V_d 56.02, 0.17 mm) with the object on its back face, WD = the air gap to the first vertex. Used
  with no glass the best focus is 3.909 mm, not 3.8 mm.

## The parfocal length

Vendor pages list the UPLSAPO10X / UPLXAPO10X as 45 mm parfocal (unverified extracts). The
patent's spacings from the first to the last vertex sum to 45.04 mm; adding the WD (3.8 mm) and the
glass (0.17 mm) gives 49.0 mm from the sample to the last vertex, 4.0 mm more than 45 mm, as for
the 40x (which is similar): consistent only if the rear vertex is about 4 mm behind the shoulder.
It neither supports nor excludes the product match.

## Files

| File | What |
|---|---|
| `us7158310_embodiment4_as_printed.csv`, `..._embodiment5_...` | The tables **exactly as printed**: surface, R, D, n_d, nu_d. Blank n_d/nu_d means air. Plane = `inf`. |
| `us7158310_imaging_lens_as_printed.csv` | The imaging lens (two cemented doublets). |
| `us7158310_stated_values.json` | What the patent states: beta, NA, F, WD, the cover glass, conditions with their ranges. |
| `corrections.csv` | Corrections to the printed tables. **Empty: none were needed.** |
| `glass_substitutions.csv` | Catalogue glass for each printed (n_d, nu_d), with the catalogue values and differences. |
| `closure_check_output.txt` | Output of the closure check for both embodiments, model and catalogue glass. |
| `apertures.json` | **Inputs** to the aperture derivation and the named variants. Edit, then re-derive. |
| `apertures_embodiment4.csv` | **Result** of the derivation, one row per surface. |
| `olympus_uplsapo10x_us7158310_emb4.zmx`, `..._emb4_model_glass.zmx` | The forward `.zmx` (catalogue glass, and model glass). |
| `user_part/Olympus UPLSAPO10X (US7158310).raycrafter-part` | The RayCrafter user part. |
| `forward_checks_output.txt`, `forward_checks_results.json` | Output of `phantom_tools/patent_objective_checks.py`: text, and the numbers the tables below are copied from (a test compares them). |

**Units:** mm; n_d and nu_d at the d line. Surfaces are numbered from the object side; D is the
spacing to the next surface and the glass after a surface is on its row.

## What the patent does not give

- **No semi-diameters, front or rear aperture, stop position or nose dimensions.**
- **No glass names**, only n_d and nu_d.
- **Partial dispersions** are printed for two glasses only (theta_Ct, for its conditions (3)); our
  tables have none, so condition (3) and the chromatic results with **model glass are an
  extrapolation** (n_d and nu_d only; this objective uses FPL51 and FPL53 type glasses). The
  catalogue build is the more meaningful chromatic check.
- **Where the WD is measured from** (settled above by closure, not stated).

## Checks (Optiland 0.6.x, model glass, the cover glass in)

Built **reversed**: a collimated beam of diameter 2 F NA = 14.40 mm enters the rear lens and
focuses in air at the back face of the cover glass, WD in front of the glass.

| Check | Embodiment 4 | Embodiment 5 |
|---|---|---|
| EFL, paraxial (stated 18) | 17.9997 mm | 17.9997 mm |
| Printed imaging lens F = 180 mm, magnification | 10.00x | 10.00x |
| Paraxial WD, glass taken off (stated 3.8 / 3.949) | 3.7999 mm | 3.9486 mm |
| Real NA for O14.40 (stated 0.4) | 0.3999 | 0.4001 |
| (1) vd(L1p) - vd(L1n) > 20 (printed 40.92) | 40.92 | 40.92 |
| (2) vd(L2p) > 75 (printed 81.54 / 94.93) | 81.54 | 94.93 |
| (5) abs(f(L2)/f) < 4 (printed 2.14 / 1.58; f(L2) -38.52 / -28.379) | 2.1400 | 1.5766 |
| (6) vd(L1p) > 75 (printed 94.93) | 94.93 | 94.93 |
| d-line best-focus WD | 3.8001 mm | 3.9487 mm |
| On-axis RMS WFE at best focus, d / 520 nm | 0.001 / 0.003 waves | 0.007 / 0.006 waves |
| Strehl at d, 520 nm, F, C, g | at least 0.99 | at least 0.99 |

**Both close with no corrections**, and every printed condition lies inside its claimed range
(conditions (3) and (4) are not computed: (3) needs partial dispersions, (4) is the stated F).
With catalogue glasses (`glass_substitutions.csv`) the EFL (17.9996 mm) and WD (3.7991 mm best focus
at 520 nm) are unchanged to a micrometre and the Strehl is at least 0.99; the catalogue match is
within 0.00001 in n_d and 0.04 in nu_d for every glass.

## Assumptions

1. **Model glasses** (Optiland `AbbeMaterial`) from the printed n_d and nu_d are the reference.
2. **Catalogue glasses**: the nearest Ohara/Schott/Hikari/Sumita glass in Optiland's database, in
   `glass_substitutions.csv`: Ohara S-NBH52, S-FPL51, S-FPL53 and S-FSL5, Sumita K-GFK70, Schott
   N-KZFS2 and Ohara S-BSL7 (embodiment 5). No legacy glass names. **Not checked in Zemax**
   (K-GFK70 and N-KZFS2 are in Zemax's Sumita and Schott catalogues, which the `.zmx` names in
   `GCAT`); use the model-glass file if a name is missing.
3. **The cover glass** is a plate of the patent's n_d and nu_d, not a catalogue glass.
4. **Dry**: the object is in air (n = 1).
5. **The product** is the UPLSAPO10X but the WD differs (above).

## Forward model, apertures and the RayCrafter part

The patent lists surfaces from the object side, so the forward model is the patent's order,
unreversed: the emitter in air on the cover glass's back face, the glass (two plane faces), 3.8 mm
of air, 15 lens surfaces and the OBA at the rear vertex. The catalogue `.zmx` has no glass: the
object in air 3.8 mm in front of surface 1.

### Apertures: every choice and its reason

The inputs are in `apertures.json` and the result is `apertures_embodiment4.csv`;
`uv run python -m phantom_tools.patent_objective_forward olympus_uplsapo10x --derive` rewrites the
CSV and a test fails if they disagree.

| Choice | Value | Reason |
|---|---|---|
| **Back aperture (OBA)** | **O14.4 mm at the rear vertex** (2 F NA = 2 x 18 x 0.4), `is_back_aperture`, and the stop | The same rule as the three water objectives. On axis the real marginal ray reaches 7.19 mm. |
| **Stop in the lens** | None | The patent gives none. |
| **Field radius** | 1.325 mm | FN 26.5 / 10 / 2 = 1.325 mm: the patent's field number 26.5. Field heights in the `.zmx`: 0, 0.6625, 1.325 mm. |
| **Needed radius** | Largest ray radius at each surface over the NA 0.405 cone (the design NA) from object points at 0, 0.66, 1.0 and 1.325 mm, for rays that pass the OBA | Real ray traces, as for the others. |
| **Mechanical margin** | +0.2 mm, rounded up to 0.05 mm | A mount needs something outside the beam. |
| **Edge thickness** | Glass at least 0.1 mm, air gaps at least 0.05 mm at the rim | Keeps every edge positive. |
| **Nose limit** | None | The nose dimensions are unknown. The front lens is 6.2 mm across. |
| **Launch cone** | NA 0.6 (in air) | Wide enough for every ray the O14.4 aperture passes from the field edge; fewer rings wasted than a cone to NA 0.95. |

Collected share of all the light an isotropic emitter **in air** at the cover glass's back face
radiates (%; this is not an emitter in a sample: the share is 4.17 % for an ideal NA 0.4 cone):

| Emitter distance from the axis (mm) | 0 | 0.25 | 0.66 | 1 | 1.325 | 2 |
|---|---|---|---|---|---|---|
| Default: back aperture O14.4 mm (2 F NA) at the rear vertex is the stop | 4.15 | 4.17 | 4.16 | 4.06 | 3.90 | 3.07 |
| Sensitivity: lens apertures sized for every ray that passes the back aperture (NA 0.6 cone) | 4.15 | 4.17 | 4.18 | 4.11 | 3.97 | 3.48 |
| Sensitivity: back aperture O13.0 mm | 3.35 | 3.37 | 3.38 | 3.39 | 3.34 | 2.62 |
| Sensitivity: back aperture O16.0 mm | 4.95 | 4.93 | 4.76 | 4.61 | 4.43 | 3.57 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 4.15 | 4.17 | 4.16 | 4.06 | 3.90 | 3.07 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 4.15 | 4.17 | 4.18 | 4.11 | 3.97 | 3.48 |

The same over the row's own on-axis share:

| Emitter distance from the axis (mm) | 0 | 0.25 | 0.66 | 1 | 1.325 | 2 |
|---|---|---|---|---|---|---|
| Default: back aperture O14.4 mm (2 F NA) at the rear vertex is the stop | 1.000 | 1.005 | 1.002 | 0.978 | 0.939 | 0.741 |
| Sensitivity: lens apertures sized for every ray that passes the back aperture (NA 0.6 cone) | 1.000 | 1.005 | 1.007 | 0.990 | 0.956 | 0.838 |
| Sensitivity: back aperture O13.0 mm | 1.000 | 1.007 | 1.010 | 1.012 | 0.998 | 0.782 |
| Sensitivity: back aperture O16.0 mm | 1.000 | 0.996 | 0.962 | 0.932 | 0.895 | 0.722 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 1.000 | 1.005 | 1.002 | 0.978 | 0.939 | 0.741 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 1.000 | 1.005 | 1.007 | 0.990 | 0.956 | 0.838 |
(From `forward_checks_results.json`; `uv run python -m phantom_tools.patent_objective_checks
olympus_uplsapo10x` regenerates it and a test fails if these tables are not the generated ones.
Rows with a different back aperture or cone have their lens apertures re-derived. Each point is
72 azimuths x 200 equal-solid-angle rings, converged to 0.2 %: at 1.325 mm 3.906, 3.900, 3.899 and
3.900 % for 50, 100, 200 and 400 rings. An isotropic emitter in air sends 4.17 % of its light into
an ideal NA 0.4 cone.) RayCrafter's own `compute_collection` agrees with the forward trace to 0.5 %
on axis and 0.1 % at 0.66 and 1.325 mm (4.172, 4.173, 4.073 % against 4.150, 4.172, 4.071 %); the
on-axis difference is the rings' coarseness at the edge of the NA 0.4 cone.

**Where the stop images, and F'.** The stop is the OBA at the rear vertex, so the exit pupil is
there and the entrance pupil 22.0 mm in front of the first vertex, in air. The paraxial back focal
point F' is **virtual, 17.9 mm in front of the rear vertex, 1.8 mm past surface 8, inside the
objective**. The chief ray from the field edge leaves the object at 4.2 degrees (nearly
telecentric on the object side). The widest ray at the rear vertex plane is 7.19 mm from the axis
on axis and 8.50 mm at the field edge, before any aperture, so the hard O14.4 aperture takes a
growing share of the light off axis (7.2 mm is the back aperture's radius).

### The `.zmx` files

Written by Optiland, read by RayCrafter's `load_zmx` and written again by `save_zmx`
(`phantom_tools/patent_objective_user_part.py olympus_uplsapo10x --write`). Three object-height
fields (0, 0.6625, 1.325 mm), one wavelength (520 nm). **No variant with a stop in the objective
is made** (the patent gives none).

- **Glass.** The catalogue file names Ohara S-NBH52, S-FPL51, S-FPL53 and S-FSL5, Sumita K-GFK70
  and Schott N-KZFS2 (`GCAT OHARA SUMITA SCHOTT`). **Not checked in Zemax**; use the
  model-glass file if a name is missing.
- **Object in air**, `SURF 0` with no glass, working distance = the printed 3.8 mm. **No cover
  glass in the file** (see above).
- The output is collimated: set **Afocal image space** in Zemax for wavefront analysis. The image
  surface is a plane 1 mm behind the rear aperture.

### The RayCrafter user part

`user_part/Olympus UPLSAPO10X (US7158310).raycrafter-part` is what RayCrafter's `save_part` writes
for the default `.zmx`'s lenses. **Copy it into your RayCrafter parts folder**
(`~/Library/Application Support/RayCrafter/parts` on macOS) to use it. It holds 6 lenses
("Olympus 10x L1" to "L6") and the back aperture (O14.4 mm), first vertex at z = 0. To use it:
insert it, put a window (0.17 mm, custom n_d 1.521, V_d 56.02) 3.8 mm in front of the first vertex
with the source plane on its front face, in air, make the fields object points of NA 0.4;
`collection.py` finds the objective with no manual marking. (The source must be a hair, say
1e-6 mm, in front of the window for `compute_collection`.)

### Checks in RayCrafter

| Check | Result |
|---|---|
| EFL, model-glass file, d line (stated F 18; paraxial 17.9997) | 17.9997 mm |
| EFL, part with catalogue glass, d line / 520 nm | 17.9996 / 17.9910 mm |
| NA in air: collected share of all light, on axis | 0.04172 = NA 0.3999 (ideal NA 0.4: 0.04174) |
| On-axis RMS wavefront at 520 nm, NA 0.4 pupil, with the cover glass as a window, at the stated WD / best focus | 0.040 / 0.0033 waves (limit 1/14 = 0.071); best focus 0.86 um from the stated WD |
| Inserted part, no manual marking: objective element index / last surface | 7 / 18, all 8 elements in `objective_only` (the window and the 7 of the part) |
| Edge thickness | positive for every glass piece and air gap (smallest 0.13 mm gap, 0.214 mm glass) |

## Licence

US 7,158,310 B2 is granted (2007-01-02) and Google Patents lists its status as Expired - Lifetime
(filed 2005-08-18; the 20-year term from filing would have run out in 2025; adjustments not
checked). A lens prescription is numerical data. We see no obstacle to committing the
transcription or a derived `.zmx` with this source cited. Not legal advice; **Rob has not yet
confirmed publication** (he confirmed the other three on 2026-12-07): confirm before RayCrafter
ships this design.
