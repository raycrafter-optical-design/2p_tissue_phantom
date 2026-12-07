# Olympus LUMPLFLN40XW water objective from JP H08-292374 A

A water-immersion 40x/0.8 objective prescription transcribed from the Olympus patent below, for
issue #53, in the same form as the Olympus 20x/0.95W (`../olympus_xlumplfln20xw/README.md`). The
build and checks are the generic `phantom_tools/patent_objective*.py`, driven by `objective.json`
here; the tests are `tests/test_unit/test_patent_objectives.py`. Run
`uv run python -m phantom_tools.patent_objective olympus_lumplfln40xw`.

**The match of this patent to the product is not confirmed.** Rob's objective is the Olympus
**LUMPLFLN40XW** (Edmund stock 34-557). The patent is a **1995 application** (the LUMPlanFl-era
water 40x/0.8, F = 4.5 mm, WD 3.3 mm); the patent does not name a product and we have not
confirmed that today's LUMPLFLN40XW has this design.

## Source

- **JP H08-292374 A**, K. Abe, Olympus Optical Co., "Immersion system microscope objective lens",
  filed 1995-04-25, published 1996-11-05, never granted (no JP patent number).
- Read from Google Patents (`JPH08292374A`): the English text and the Japanese text. **No PDF or
  scan was available** (Google does not offer one for this publication; Espacenet refused the
  automated request), so unlike the Nikon, **the tables could not be checked against page images**.
  They were checked English text against Japanese text digit by digit (the two agree), and
  the prescriptions close (below): paraxial EFL, WD, NA and every printed condition match.
  The patent prints r, d, n_d and nu_d as separate lists, which were put in surface order.
- Examples 1 (default) and 2, which are both F = 4.5 mm, NA 0.8, WD 3.3 mm, 40x, are transcribed.
  The patent's Examples 3 (F 3, 60x, NA 0.95) and 4 (F 4.5, d0 3.7) are **not** transcribed.
  The imaging lens (paragraph 0033, f = 180.000 mm) is transcribed.

## Which example

| Example | Surfaces | beta | NA | F | WD | Front lens |
|---|---|---|---|---|---|---|
| **1 (default)** | 19 | -40 | 0.8 | 4.5 mm | 3.3 mm | R1 = -50 mm |
| 2 | 19 | -40 | 0.8 | 4.5 mm | 3.3 mm | R1 = +80 mm |

Which example matches the product is not established (Rob has not chosen); **Example 1 is the
default** (`default_design` in `objective.json`) as the first example the patent gives. Example 2
is transcribed and checked, with the same closure. Rob to confirm.

## The parfocal length

Edmund lists the LUMPLFLN40XW as 45 mm parfocal (cited here as "Edmund page, unverified
extract"). The patent's sample-to-last-vertex length (spacings plus WD) is **49.12 mm** for both
examples, 4.1 mm more than 45 mm. That is consistent only if the rear vertex of the last lens is
about 4.1 mm behind the shoulder, inside the thread region (an RMS objective's thread is a few
mm long). Nothing shows this either way, so the patent's length neither supports nor excludes
the product; it is **not confirmed**.

## Files

| File | What |
|---|---|
| `jph08292374_example1_as_printed.csv`, `..._example2_...` | The tables **exactly as printed**: surface, R, D, n_d, nu_d. Blank n_d/nu_d means air. Plane = `inf`. |
| `jph08292374_imaging_lens_as_printed.csv` | The imaging lens (two cemented doublets). |
| `jph08292374_stated_values.json` | What the patent states: beta, NA, F, WD, immersion liquid, conditions (1) to (5), with ranges. |
| `corrections.csv` | Corrections to the printed tables, one row each with its reason. **Empty: none were needed.** |
| `glass_substitutions.csv` | Catalogue glass for each printed (n_d, nu_d), with the catalogue values and differences. |
| `closure_check_output.txt` | Output of the closure check for both examples, model and catalogue glass. |
| `apertures.json` | **Inputs** to the aperture derivation and the named variants. Edit, then re-derive. |
| `apertures_example1.csv` | **Result** of the derivation, one row per surface. |
| `olympus_lumplfln40xw_jph08292374_ex1.zmx`, `..._ex1_model_glass.zmx`, `..._ex1_air_gap_stop.zmx` | The forward `.zmx` (catalogue and model glass), and the variant with the assumed air-gap stop (catalogue glass). |
| `user_part/Olympus LUMPLFLN40XW (JPH08292374).raycrafter-part` | The RayCrafter user part. |
| `forward_checks_output.txt`, `forward_checks_results.json` | Output of `phantom_tools/patent_objective_checks.py`: text, and the numbers the tables below are copied from (a test compares them). |

**Units:** mm; n_d and nu_d at the d line. Surfaces are numbered from the object side; D is the
spacing to the next surface and the glass after a surface is on its row.

## What the patent does not give

- **No semi-diameters, front or rear aperture, stop position or nose dimensions.**
- **No glass names**, only n_d and nu_d. The immersion is water (n_d 1.33304, nu_d 55.79).
- **No cover glass**: the lens is in the water. A coverslip or tissue would add aberration (the
  20x README measures 0.24 waves RMS for a 0.1 mm plate at NA 0.95; not computed here).

## Checks (Optiland 0.6.x, model glass)

Built **reversed**: a collimated beam of diameter 2 F NA = 7.20 mm enters the rear lens and
focuses into water at the WD.

| Check | Example 1 | Example 2 |
|---|---|---|
| EFL, paraxial (stated 4.5) | 4.4999 mm | 4.5000 mm |
| Condition (1) d2 < abs(r2) < 4.5 F | 14.98 inside | 8.88 inside |
| Condition (2) abs(r1/F) (stated; claimed over 7) | 11.11 | 17.78 |
| Condition (3) d0/d1 (stated; claimed 0.8 to 5) | 1.9251 (1.93) | 1.9513 (1.95) |
| Condition (4) n2 - n1 (stated; claimed over 0.1) | 0.2702 (0.27) | 0.2702 (0.27) |
| Condition (5) nu1P - nu1N (stated; claimed over 20) | 31.61 | 31.61 |
| Paraxial WD (stated 3.3) | 3.2999 mm | 3.2999 mm |
| Real NA in water for O7.20 (stated 0.8) | 0.7988 | 0.7983 |
| d-line best-focus WD | 3.2999 mm | 3.3000 mm |
| On-axis RMS WFE at best focus, d / 520 nm | 0.006 / 0.010 waves | 0.013 / 0.004 waves |
| Strehl at d, 520 nm, F, C, g | at least 0.96 | at least 0.92 |

**Both close with no corrections**, and every printed condition lies inside its claimed range. (Condition (3) d0/d1 uses the printed WD as its numerator, so it is a check of d1 only; the paraxial WD row is the real closure check of the WD.)
With catalogue glasses (`glass_substitutions.csv`) the EFL and WD are unchanged (4.4999 mm,
3.2997 mm best focus at 520 nm) and the Strehl is at least 0.91 (Example 2, g line); the
catalogue match is within 0.00000 in n_d and 0.06 in nu_d for every glass.

The chromatic results with **model glass are an extrapolation** (n_d and nu_d only). This
objective uses FPL51 and FPL53 type glasses, so g-line numbers depend on partial dispersion.
The catalogue build is the more meaningful chromatic check.

## Assumptions

1. **Model glasses** (Optiland `AbbeMaterial`) from the printed n_d and nu_d are the reference.
2. **Catalogue glasses**: the nearest Ohara/Schott/Hikari/Sumita glass in Optiland's database,
   in `glass_substitutions.csv`: S-BSL7, S-YGH52, S-FPL51 (nu_d -0.06), S-FPL53, S-TIM8, S-TIL25
   and the legacy Ohara glasses **SSL2 and BSL21**, which Zemax may need its legacy Ohara
   catalogue for (not checked in Zemax; use the model-glass file if a name is missing).
3. **Water** is the patent's liquid (n_d 1.33304, nu_d 55.79).
4. **No cover glass.**
5. **The product** is the LUMPLFLN40XW but the patent is the 1995 design (above).

## Forward model, apertures and the RayCrafter part

The patent lists surfaces from the object side, so the forward model is the patent's order,
unreversed: the emitter in water 3.3 mm in front of surface 1, 19 lens surfaces and the OBA at
the rear vertex. Same rules as the Olympus 20x.

### Apertures: every choice and its reason

The inputs are in `apertures.json` and the result is `apertures_example1.csv`;
`uv run python -m phantom_tools.patent_objective_forward olympus_lumplfln40xw --derive` rewrites
the CSV and a test fails if they disagree.

| Choice | Value | Reason |
|---|---|---|
| **Back aperture (OBA)** | **O7.2 mm at the rear vertex** (2 F NA = 2 x 4.5 x 0.8), `is_back_aperture`, and the stop | The 20x's rule (OBA = 2 F NA). **The Edmund page lists the same value as the entrance pupil, O7.20 mm** ("Edmund page, unverified extract"). On axis the real marginal ray reaches 3.60 mm, so it sets NA 0.798. |
| **Stop in the lens** | None by default | The patent gives no stop. Variant (the `.zmx` `..._ex1_air_gap_stop.zmx` and a table row): a stop in the 0.2 mm air gap after surface 9, 0.1 mm from each side, radius 5.398 mm (the on-axis NA 0.8 marginal ray), with the O7.2 back aperture still at the rear vertex. It is placed about 3.4 mm in front of the virtual F' as a guess; it makes the object side near-telecentric (chief ray 0.09 degrees at the field edge, entrance pupil 210 mm in front of the first vertex). |
| **Field radius** | 0.33 mm | FN 26.5 / 40 / 2 = 0.33 mm, from the Edmund page (unverified extract). |
| **Needed radius** | Largest ray radius at each surface over the NA 0.81 cone (the design NA) from object points at 0, 0.17, 0.27 and 0.33 mm, for rays that pass the OBA | Real ray traces, as for the 20x. |
| **Mechanical margin** | +0.2 mm, rounded up to 0.05 mm | A mount needs something outside the beam. |
| **Edge thickness** | Glass at least 0.1 mm, air gaps at least 0.05 mm at the rim | Keeps every edge positive. |
| **Nose limit** | None | The nose dimensions are unknown (the Nikon has a drawing; this one does not). |

**What decides the collected light, and how this differs from the 20x.** The off-axis fall-off here
**depends on where the limiting apertures are**, which the patent does not give, so the table
brackets nothing: the default is **not** a lower bound and the wide row is **not** an upper bound.

- **Default** (lens apertures from the NA 0.81 cone, hard O7.2 at the rear vertex): 6.92 % at
  0.33 mm (70 % of on axis). The design is far from telecentric here, the chief ray from the field
  edge leaving the object at 17.8 degrees.
- **Wide-cone row** (apertures sized for every ray the O7.2 back aperture passes): 9.34 % (94 %).
  **It needs a front lens of 13.4 mm diameter** (surface 1 semi-diameter 6.7 mm against 3.0 mm in
  the default; surfaces 2 and 3 grow to 6.0 mm, surface 4 to 7.2 mm), which is implausible for a
  40x dipping nose. It shows that the default's fall-off comes from the narrow front lenses
  clipping the tilted beam, not that 9.34 % is reachable.
- **Air-gap stop row**: with a stop in the air gap after surface 9 the beam is near-telecentric,
  yet collection is **6.71 %** at 0.33 mm (8.21 % at 0.17 mm), slightly **below** the default. So
  the non-telecentric cone is not the only cause: the limit is set by where the limiting
  apertures sit (the stop, and whether a hard 7.2 mm aperture really sits at the rear vertex;
  the Edmund "entrance pupil 7.20 mm" is probably just their 2 F NA, not a measured rear
  aperture).

The real value at 0.33 mm is therefore about 7 % with the front lenses as in the default, and
**unknown** otherwise. The default follows the 20x's rule (design-NA cone). The Nikon (below) does
not have this problem to the same degree.

Collected share of all the light an isotropic emitter radiates (%):

| Emitter distance from the axis (mm) | 0 | 0.05 | 0.17 | 0.33 | 0.5 | 0.75 |
|---|---|---|---|---|---|---|
| Default: back aperture O7.2 mm (2 F NA, the Edmund page's entrance pupil) at the rear vertex is the stop | 9.95 | 9.79 | 8.51 | 6.92 | 5.13 | 2.30 |
| Sensitivity: assumed stop in the 0.2 mm air gap after surface 9 sized to NA 0.8, back aperture O7.2 mm at the rear vertex (near-telecentric in object space) | 9.95 | 9.46 | 8.21 | 6.71 | 5.08 | 2.30 |
| Sensitivity: lens apertures sized for every ray that passes the back aperture (NA 1.25 cone) | 9.95 | 9.96 | 9.87 | 9.34 | 8.09 | 5.46 |
| Sensitivity: back aperture O6.5 mm | 7.99 | 7.97 | 7.44 | 6.04 | 4.40 | 1.79 |
| Sensitivity: back aperture O8.0 mm | 10.93 | 10.89 | 9.62 | 7.89 | 6.01 | 2.98 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 9.95 | 9.79 | 8.51 | 6.92 | 5.13 | 2.30 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 9.95 | 9.96 | 9.87 | 9.34 | 8.09 | 5.52 |

The same over the row's own on-axis share:

| Emitter distance from the axis (mm) | 0 | 0.05 | 0.17 | 0.33 | 0.5 | 0.75 |
|---|---|---|---|---|---|---|
| Default: back aperture O7.2 mm (2 F NA, the Edmund page's entrance pupil) at the rear vertex is the stop | 1.000 | 0.984 | 0.855 | 0.695 | 0.515 | 0.231 |
| Sensitivity: assumed stop in the 0.2 mm air gap after surface 9 sized to NA 0.8, back aperture O7.2 mm at the rear vertex (near-telecentric in object space) | 1.000 | 0.950 | 0.825 | 0.674 | 0.510 | 0.231 |
| Sensitivity: lens apertures sized for every ray that passes the back aperture (NA 1.25 cone) | 1.000 | 1.001 | 0.991 | 0.938 | 0.813 | 0.549 |
| Sensitivity: back aperture O6.5 mm | 1.000 | 0.997 | 0.931 | 0.756 | 0.550 | 0.224 |
| Sensitivity: back aperture O8.0 mm | 1.000 | 0.996 | 0.880 | 0.721 | 0.550 | 0.273 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 1.000 | 0.984 | 0.855 | 0.695 | 0.515 | 0.231 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 1.000 | 1.001 | 0.991 | 0.938 | 0.813 | 0.555 |

(From `forward_checks_results.json`; `uv run python -m phantom_tools.patent_objective_checks
olympus_lumplfln40xw` regenerates it and a test fails if these tables are not the generated ones.
Rows with a different back aperture or cone have their lens apertures re-derived. Each point is
72 azimuths x 200 equal-solid-angle rings, converged to 0.3 %: at 0.33 mm 6.925, 6.915, 6.920 and
6.902 % for 50, 100, 200 and 400 rings. An isotropic emitter in water sends 10.00 % of its light
into an ideal NA 0.8 cone.) RayCrafter's own `compute_collection` agrees with the forward trace to
0.3 % for emitters over discs of radius 0, 0.17 and 0.33 mm (9.96, 9.13, 8.03 % against 9.95,
9.11, 8.02 %).

**Where the stop images, and F'.** In the default the stop is the OBA at the rear vertex, so the exit pupil is
there and the entrance pupil 4.3 mm in front of the first vertex, in the water. The paraxial back
focal point F' is **virtual, 26.3 mm in front of the rear vertex, 2.5 mm past surface 11, inside
the objective**; the OBA is therefore at the rear vertex, as in the 20x. The widest ray at the
rear vertex plane is 3.60 mm from the axis on axis and 5.55 mm at 0.33 mm, before any aperture,
so the hard O7.2 aperture takes a growing share of the light off axis (the 7.2 / 2 = 3.6 mm
back aperture is nearly filled on axis). With the air-gap stop the exit pupil is 26.1 mm inside
the objective.

### The `.zmx` files

Written by Optiland, read by RayCrafter's `load_zmx` and written again by `save_zmx`
(`phantom_tools/patent_objective_user_part.py olympus_lumplfln40xw --write`). Three object-height
fields (0, 0.165, 0.33 mm), one wavelength (520 nm). The air-gap stop file has the stop as its own aperture surface, 0.1 mm from each side of the air gap after surface 9.

- **Glass.** The catalogue file names Ohara S-BSL7, S-YGH52, S-FPL51, S-FPL53, S-TIM8, S-TIL25
  and the legacy SSL2 and BSL21. **Not checked in Zemax**; use the model-glass file if a name is
  missing.
- **Water** is the patent's liquid as `___BLANK 1 0 1.33304 55.79`. RayCrafter's own WATER moves
  best focus 0.7 um and gives 0.005 waves RMS at best focus.
- **Working distance** is the printed 3.3 mm. At the printed WD the on-axis RMS at 520 nm is
  0.048 waves; at best focus (0.3 um away) 0.012 waves: check quality after refocusing.
- **No cover glass.** The output is collimated: set **Afocal image space** in Zemax for
  wavefront analysis. The image surface is a plane 1 mm behind the rear aperture.

### The RayCrafter user part

`user_part/Olympus LUMPLFLN40XW (JPH08292374).raycrafter-part` is what RayCrafter's `save_part`
writes for the default `.zmx`'s lenses (pinned RayCrafter, part format 12). **Copy it into your
RayCrafter parts folder** (`~/Library/Application Support/RayCrafter/parts` on macOS) to use it;
nothing in this repository writes there. It holds 6 lenses ("Olympus 40x L1" to "L6") and the back
aperture (O7.2 mm), first vertex at z = 0. To use it for collection: insert it, put the source
plane 3.3 mm in front of the first vertex in water (custom n_d 1.33304, nu_d 55.79), make the
fields object points; `collection.py` finds the objective with no manual marking.

### Checks in RayCrafter

| Check | Result |
|---|---|
| EFL, model-glass file, d line (stated F 4.5; paraxial 4.4999) | 4.4999 mm |
| EFL, part with catalogue glass, d line / 520 nm | 4.4999 / 4.4969 mm |
| NA in water: collected share of all light, on axis | 0.09958 = NA 0.798 (ideal NA 0.8: 0.10005) |
| On-axis RMS wavefront at 520 nm, NA 0.8 pupil, at the stated WD / best focus | 0.048 / 0.012 waves (limit 1/14 = 0.071) |
| Inserted part, no manual marking: objective element index / last surface | 6 / 20, all 7 elements in `objective_only` |
| Edge thickness | positive for every glass piece and air gap (smallest 0.10 mm) |

## Licence

JP H08-292374 A is a public patent publication from 1996, never granted, so no patent right
subsists in it. A lens prescription is numerical data. We see no obstacle to committing the
transcription or a derived `.zmx` with this source cited. **This is not legal advice; Rob to
confirm** before a `.zmx` derived from it is published.
