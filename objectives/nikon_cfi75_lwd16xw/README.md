# Nikon CFI75 LWD 16X W water objective from JP 2005-189732 A

A water-immersion 16x/0.8 objective prescription transcribed from the Nikon patent below, for
issue #53, in the same form as the Olympus 20x/0.95W (`../olympus_xlumplfln20xw/README.md`). The
build and checks are the generic `phantom_tools/patent_objective*.py`, driven by `objective.json`
here; the tests are `tests/test_unit/test_patent_objectives.py`. Run
`uv run python -m phantom_tools.patent_objective nikon_cfi75_lwd16xw`.

**The match of this patent to the product is not established.** Nikon's CFI75 LWD 16X W (NA 0.8,
WD 3.0 mm, F = 12.5 mm) is the product Rob uses; the patent's three examples all have F = 12.5 mm,
NA 0.8, WD 3.0 mm and beta = -16, but the patent does not name a product, and Nikon does not say
which design the product is.

## Source

- **JP 2005-189732 A**, K. Watanabe, Nikon Corp., "Microscope objective lens" (the printed
  publication; granted as JP 4457666 B2). Priority 2003-12-26, published 2005-07-14.
- Read from Google Patents (`JP2005189732A`): the PDF (a text-layer PDF, not a scan; Tables 1 to 4
  on pages 6 to 10) and Google's machine translation, which has one OCR slip (Example 2, "1.65
  160", read as 1.65160 in the PDF text layer and the render).
- **Checking:** every table was parsed from the PDF text layer by program and checked digit by
  digit against the page renders by eye. The Table 1 to 4 prescriptions also close (below), which
  catches most single-digit typos: the paraxial EFL, WD and every printed condition match.

## Which example

The patent has three examples, all F = 12.5 mm, NA 0.8, WD 3.0 mm, beta = -16, in water
(n_d 1.33306, nu_d 55.8, paragraph 0024). All are transcribed:

| Example | Table | Surfaces | Front |
|---|---|---|---|
| **1 (default)** | 1 | 26 | plane silica L1, 2.0 mm thick, then a 7.5 mm lens: a thick glass nose |
| 2 | 3 | 25 | a thick glass nose as in Example 1 |
| 3 | 4 | 28 | **unlikely**: a 1.0 mm silica window plate, then a 1.0 mm air gap, then the lenses |

**Example 1 is the default** (`default_design` in `objective.json`). Evidence, in order of weight:

- **Rob says the real front is a thick glass nose, not a window**, which argues against Example 3
  and supports Examples 1 and 2.
- **The Thorlabs N16XLWD-PF drawing (TTN035360-E0W)**: nose tip O6.0 mm with a 45 degree cone,
  77.0 mm overall, the rear 11.5 mm past the flange, thread M32x0.75 for 5.0 mm. CFI75 is a 75 mm
  parfocal design, and with the 3.0 mm WD the sample plane is 80.0 mm in front of the rear end.
  The patent's sample-to-last-vertex lengths (spacings plus WD) are **Example 1 79.35 mm (fits)**,
  Example 3 81.65 mm (the rear lens would protrude 1.65 mm) and **Example 2 91.6 mm (protrudes
  11.6 mm)**. That favours Example 1; Example 2 cannot be the same housing.

Rob to confirm; the product-to-patent link is an inference, not a datasheet fact.

## Files

| File | What |
|---|---|
| `jp2005189732_example1_as_printed.csv`, `..._example2_...`, `..._example3_...` | Tables 1, 3 and 4 **exactly as printed**: surface, R, D, n_d, nu_d. Blank n_d/nu_d means air. Plane = `inf`. |
| `jp2005189732_imaging_lens_as_printed.csv` | Table 2, the imaging lens (two cemented doublets). |
| `jp2005189732_stated_values.json` | What the patent states: beta, NA, F, WD, immersion liquid, conditions (1) to (4) with their claimed ranges, group surface ranges. |
| `corrections.csv` | Corrections to the printed tables, one row each with its reason. **Empty: none were needed.** |
| `glass_substitutions.csv` | Catalogue glass for each printed (n_d, nu_d), with the catalogue values and differences. |
| `closure_check_output.txt` | Output of the closure check for all three examples, model and catalogue glass. |
| `apertures.json` | **Inputs** to the aperture derivation (field radius, margin, edge limits, front cap) and the named variants. Edit, then re-derive. |
| `apertures_example1.csv` | **Result** of the derivation, one row per surface. |
| `nikon_cfi75_lwd16xw_jp2005189732_ex1.zmx`, `..._ex1_model_glass.zmx` | The forward `.zmx` (catalogue and model glass). |
| `user_part/Nikon CFI75 LWD 16X W (JP2005189732).raycrafter-part` | The RayCrafter user part. |
| `forward_checks_output.txt`, `forward_checks_results.json` | Output of `phantom_tools/patent_objective_checks.py`: text, and the numbers the tables below are copied from (a test compares them). |

**Units:** mm; n_d and nu_d at the d line. Surfaces are numbered from the object side; D is the
on-axis spacing to the next surface and the glass after a surface is on its row.

## What the patent does not give

- **No semi-diameters, front or rear aperture, or stop position.** All are our assumptions
  (below).
- **No glass names**, only n_d and nu_d.
- **No cover glass**: the examples are water-immersion with the lens in the water. A coverslip
  or tissue would add aberration (the 20x README measures about 0.24 waves RMS for a 0.1 mm plate at
  NA 0.95; not computed here for NA 0.8).
- **The imaging lens** it does print (Table 2, f = **194.2 mm**) is not the 200 mm that
  beta = -16 with F = 12.5 mm implies. With Table 2 the magnification is **-15.54x**, not -16x.
  Closure uses F and NA; the tube lens is not needed for the objective. The patent says the
  objective can be used with any imaging lens.

## Checks (Optiland 0.6.x, model glass)

Built **reversed**: a collimated beam of diameter 2 F NA = 20.00 mm enters the rear lens and
focuses into water at the WD.

| Check | Example 1 | Example 2 | Example 3 |
|---|---|---|---|
| EFL, paraxial (stated 12.5) | 12.4987 mm | 12.4982 mm | 12.4967 mm |
| Condition (1) d0/F (stated 0.24; uses the printed WD, so it cannot fail) | 0.2400 | 0.2400 | 0.2400 |
| Condition (2) f1/F (stated; claimed 1 to 2) | 1.3266 (1.33) | 1.7365 (1.74) | 1.1121 (1.11) |
| Condition (3) r3g/F (stated; claimed 0.7 to 1.0) | 0.8530 (0.85) | 0.8805 (0.88) | 0.7524 (0.75) |
| Condition (4) n3g (stated; claimed 1.6 to 1.75) | 1.6516 | 1.6968 | 1.6935 |
| Paraxial WD (stated 3.0) | 3.0009 mm | 3.0003 mm | 3.0015 mm |
| Real NA in water for O20.00 (stated 0.8) | 0.7988 | 0.7986 | 0.8009 |
| d-line best-focus WD | 3.0004 mm | 2.9996 mm | 3.0008 mm |
| On-axis RMS WFE at best focus, d / 520 nm | 0.009 / 0.008 waves | 0.019 / 0.020 waves | 0.009 / 0.008 waves |
| Strehl at d, 520 nm, F, C | at least 0.99 | at least 0.97 | at least 0.99 |

**All three close with no corrections.** Every printed condition is reproduced to its printed
digits and lies inside its claimed range, with **one exception, which is not corrected**:

- **Example 2's condition (2)** is printed 1.74. That value matches f1 of the surfaces 1 to 11 (as
  the other examples group G1: 1.7365), but the patent's text defines G1 for Example 2 as L1 to
  L5, which gives **2.32, outside the claimed 1 to 2** (listed as condition "2b" in the JSON, and
  shown as OUTSIDE in the output). The prescription itself closes (EFL, WD, NA, Strehl), so this
  is an inconsistency in the patent's text or grouping, not a table typo. Example 2 is not the
  default.

Chromatic results with **model glass are an extrapolation** (`AbbeMaterial`: n_d and nu_d only,
no partial dispersion). With catalogue glasses (`glass_substitutions.csv`) Example 1 is
unchanged (EFL 12.4995 mm, RMS 0.009 / 0.007 waves at d / 520 nm). Example 2 has the EFL 12.513
mm and best focus 38 um further out (the stated WD gives 4.9 waves RMS; at best focus 0.042
waves); Example 3 has EFL 12.462 mm and best focus 14 um out (1.9 waves at the stated WD, 0.016
at best focus). Both are from the glasses whose catalogue match is poor (below); neither is the
default.

## Assumptions

1. **Model glasses** from the printed n_d and nu_d (Optiland `AbbeMaterial`) are the reference
   build.
2. **Catalogue glasses** (`glass_substitutions.csv`): the nearest Ohara, Schott, Hikari or
   Sumita glass in Optiland's database. Example 1 uses LITHOSIL-Q (nu_d -0.02, n_d -0.00006),
   S-LAH65, K-GFK68 and K-GFK70 (Sumita), E-FKH1 (Hikari), S-NBH5, LITHOTEC-CAF2, N-BK7
   (nu_d +0.07), S-NBM51, S-LAL7 and S-BSM10: all within 0.00006 in n_d and 0.07 in nu_d. **Poor
   matches (only in Examples 2 and 3)**: n_d 1.52682 has no near glass (SSL2 is 1.52944, +0.0026)
   and 1.67025 maps to S-LAL52 (n_d -0.00025, nu_d -0.20). Zemax's catalogue names for the Sumita
   and Hikari glasses (K-..., E-...) have **not** been checked in Zemax; if one is missing, use
   the model-glass file.
3. **Water** is the patent's model liquid (n_d 1.33306, nu_d 55.8).
4. **No cover glass**, as in the patent. The model must not be read as corrected for a
   coverslip.
5. **Example choice** is as above: Example 1 on Rob's thick-nose statement and the Thorlabs
   length fit. Not confirmed by Nikon.

## Forward model, apertures and the RayCrafter part

The patent lists surfaces from the object side, so the forward model is the patent's order,
unreversed: the emitter in water 3.0 mm in front of surface 1, leaving the last surface
collimated; 26 lens surfaces and the OBA at the rear vertex. (The reversed build is only for
closure.) Same rules as the Olympus 20x.

### Apertures: every choice and its reason

The inputs are in `apertures.json` and the result is `apertures_example1.csv`;
`uv run python -m phantom_tools.patent_objective_forward nikon_cfi75_lwd16xw --derive` rewrites
the CSV and a test fails if they disagree.

| Choice | Value | Reason |
|---|---|---|
| **Back aperture (OBA)** | **O20.0 mm at the rear vertex** (2 F NA = 2 x 12.5 x 0.8), `is_back_aperture`, and the stop of the model | The 20x's rule (OBA = 2 F NA, unless the design says otherwise; the patent does not). On axis the real marginal ray reaches 10.02 mm, so it sets NA 0.798. |
| **Stop in the lens** | None | The patent gives no stop. |
| **Field radius** | 0.69 mm | FN 22 / 16 / 2 = 0.69 mm, **unverified** (an assumed FN 22 for this objective). It does not set the collection (below). |
| **Needed radius** | Largest ray radius at each surface over the NA 0.81 cone (the design NA) from object points at fields 0, 0.34, 0.55 and 0.69 mm, for rays that pass the OBA | Real ray traces, as for the 20x. |
| **Mechanical margin** | +0.2 mm, rounded up to 0.05 mm | A mount needs something outside the beam. |
| **Edge thickness** | Glass at least 0.1 mm, air gaps at least 0.05 mm at the rim | Keeps every edge positive. |
| **Front face (surface 1) limit** | Semi-diameter **2.9 mm** | The Thorlabs drawing gives the nose tip as O6.0 mm with a 45 degree cone. The front face must fit inside it; **2.9 mm assumes a 0.1 mm wall (a guess)**. It passes the axial NA 0.8 marginal ray (2.25 mm) with room, but the beam from the 0.69 mm field edge needs 2.98 mm, so the tip cuts it slightly. The row "front face not limited by the nose tip" removes this. The cap is applied to surface 1 only: the rim of surface 2 (3.156 mm, set by the edge thickness of L1) is 0.10 mm behind the tip, where the 45 degree cone's outer radius is 3.10 mm, so L1 sticks out of the cone slightly; capping it too changes collection by 0.000 %, so it is cosmetic. |

**What decides the collected light.** Mostly the patent's geometry, with two choices of ours that
show. The derived lens apertures (NA 0.81 cone) cost up to 3.5 % relative at 0.34 mm and about 1 %
at 0.69 mm compared with apertures sized for every ray that passes the O20 back aperture (the
"NA 1.25 cone" row; the "as wide as the edge rule allows" row agrees with it); beyond 1 mm they
are the same. The **nose-tip limit costs 2 % relative at 0.69 mm and 5 % at 1 mm** (the "not
limited by the nose tip" row). The 2.9 mm is a guess, so that row is the bound.

Collected share of all the light an isotropic emitter radiates (%):

| Emitter distance from the axis (mm) | 0 | 0.1 | 0.34 | 0.69 | 1 | 1.5 |
|---|---|---|---|---|---|---|
| Default: back aperture O20.0 mm (2 F NA) at the rear vertex is the stop; front face limited by the O6.0 mm nose tip | 9.95 | 9.95 | 9.68 | 8.94 | 7.88 | 5.83 |
| Sensitivity: front face not limited by the nose tip, back aperture O20.0 mm | 9.95 | 9.95 | 9.68 | 9.09 | 8.27 | 6.42 |
| Sensitivity: lens apertures sized for every ray that passes the back aperture (NA 1.25 cone) | 9.95 | 9.95 | 10.02 | 9.02 | 7.89 | 5.83 |
| Sensitivity: back aperture O18.0 mm | 7.83 | 7.89 | 7.94 | 7.69 | 6.78 | 4.92 |
| Sensitivity: back aperture O22.0 mm | 10.77 | 10.77 | 10.67 | 9.96 | 8.88 | 6.79 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 9.95 | 9.95 | 9.68 | 8.94 | 7.88 | 5.83 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 9.95 | 9.95 | 10.02 | 9.02 | 7.89 | 5.83 |

The same over the row's own on-axis share:

| Emitter distance from the axis (mm) | 0 | 0.1 | 0.34 | 0.69 | 1 | 1.5 |
|---|---|---|---|---|---|---|
| Default: back aperture O20.0 mm (2 F NA) at the rear vertex is the stop; front face limited by the O6.0 mm nose tip | 1.000 | 1.000 | 0.973 | 0.898 | 0.792 | 0.586 |
| Sensitivity: front face not limited by the nose tip, back aperture O20.0 mm | 1.000 | 1.000 | 0.973 | 0.914 | 0.832 | 0.645 |
| Sensitivity: lens apertures sized for every ray that passes the back aperture (NA 1.25 cone) | 1.000 | 1.000 | 1.007 | 0.907 | 0.793 | 0.586 |
| Sensitivity: back aperture O18.0 mm | 1.000 | 1.008 | 1.014 | 0.983 | 0.866 | 0.628 |
| Sensitivity: back aperture O22.0 mm | 1.000 | 1.000 | 0.991 | 0.925 | 0.824 | 0.630 |
| Default OBA, wanted radii with zero edge thickness (the geometric limit) | 1.000 | 1.000 | 0.973 | 0.898 | 0.792 | 0.586 |
| Default OBA, every lens as wide as the 0.1 / 0.05 mm edge rule allows | 1.000 | 1.000 | 1.007 | 0.907 | 0.793 | 0.586 |

(From `forward_checks_results.json`; `uv run python -m phantom_tools.patent_objective_checks
nikon_cfi75_lwd16xw` regenerates it and a test fails if these tables are not the generated ones.
Rows with a different back aperture have their lens apertures re-derived. Each point is 72
azimuths x 200 equal-solid-angle rings, converged to 0.1 % between 200 and 400 rings: at 0.69 mm 9.009, 8.954, 8.936 and 8.943 %
for 50, 100, 200 and 400 rings. An isotropic emitter in water sends 10.00 % of its light into an
ideal NA 0.8 cone.) RayCrafter's own `compute_collection` agrees with the forward trace to 0.1 % for
emitters over discs of radius 0, 0.34 and 0.69 mm (9.95, 9.83, 9.45 % against 9.95, 9.83, 9.45 %).

**Where the stop images, and F'.** The stop is the OBA at the rear vertex, so the exit pupil is
there and the entrance pupil 9.0 mm in front of the first vertex, in the water; the chief ray
from the 0.69 mm field edge leaves the object at 6.5 degrees. The paraxial back focal point F' is
**virtual, 34.5 mm in front of the rear vertex, 2.4 mm past surface 16 inside the objective**; the
OBA cannot sit there, so it is at the rear vertex (as in the 20x). The beam from one object point is about 2 F NA wide but its centre moves across the rear
lens with the object point (widest ray 10.02 mm from the axis at 0 and 11.72 mm at 0.69 mm,
before any aperture), so a hard O20 aperture takes a growing share of the light off axis.

### The `.zmx` files

Written by Optiland, read by RayCrafter's `load_zmx` and written again by `save_zmx`
(`phantom_tools/patent_objective_user_part.py nikon_cfi75_lwd16xw --write`). Three object-height
fields (0, 0.345, 0.69 mm), one wavelength (520 nm).

- **Glass.** The catalogue file names Schott LITHOSIL-Q, LITHOTEC-CAF2 and N-BK7, Ohara S-LAH65,
  S-NBH5, S-NBM51, S-LAL7 and S-BSM10 (Optiland's `S-LAL7` etc.), Sumita K-GFK68 and K-GFK70, and
  Hikari E-FKH1. **Not checked in Zemax** (needs Rob's run); use the model-glass file if a name
  is missing.
- **Water** is the patent's model liquid as `___BLANK 1 0 1.33306 55.8`. RayCrafter's own WATER
  moves best focus 0.9 um and gives 0.006 waves RMS at best focus.
- **Working distance** is the printed 3.0 mm; best focus on axis is within 0.1 um of it.
- **No cover glass.** The output is collimated: set **Afocal image space** in Zemax for
  wavefront analysis. The image surface is a plane 1 mm behind the rear aperture.

### The RayCrafter user part

`user_part/Nikon CFI75 LWD 16X W (JP2005189732).raycrafter-part` is what RayCrafter's `save_part`
writes for the default `.zmx`'s lenses (pinned RayCrafter, part format 12). **Copy it into your
RayCrafter parts folder** (`~/Library/Application Support/RayCrafter/parts` on macOS) to use it;
nothing in this repository writes there. It holds 9 lenses ("Nikon 16x L1" to "L9") and the back
aperture (O20.0 mm), first vertex at z = 0. To use it for collection: insert it, put the source
plane 3.0 mm in front of the first vertex in water (custom n_d 1.33306, nu_d 55.8), make the
fields object points; `collection.py` finds the objective with no manual marking.
`design_with_part` in `phantom_tools/patent_objective_checks.py` shows the recipe.

### Checks in RayCrafter

| Check | Result |
|---|---|
| EFL, model-glass file, d line (stated F 12.5; paraxial 12.4987) | 12.4987 mm |
| EFL, part with catalogue glass, d line / 520 nm | 12.4995 / 12.4952 mm |
| NA in water: collected share of all light, on axis | 0.09947 = NA 0.798 (ideal NA 0.8: 0.10005) |
| On-axis RMS wavefront at 520 nm, NA 0.8 pupil, at the stated WD / best focus | 0.0075 / 0.0073 waves (limit 1/14 = 0.071) |
| Inserted part, no manual marking: objective element index / last surface | 9 / 27, all 10 elements in `objective_only` |
| Edge thickness | positive for every glass piece and air gap (smallest 0.10 mm, the front plate, 0.14 mm for the 21-22 air gap) |

## Licence

Japanese patent publications are public documents; JP 2005-189732 A was published in 2005 and
its 20-year term should have run out. A lens prescription is numerical data. We see no
obstacle to committing the transcription or a derived `.zmx` with this source cited. **This is
not legal advice; Rob to confirm** before a `.zmx` derived from it is published.
