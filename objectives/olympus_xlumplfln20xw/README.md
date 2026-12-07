# Olympus 20×/0.95W water objective from US 6,501,603 B2

The prescription Zinter & Levene (2011) used for their objective ("Olympus 20X 0.95NA
(XLUMPLFLN 20XW)", modelled "using the data available in the U.S. Patent 6,501,603 B2"), transcribed
for issue #20. The build, the checks and the test are in `phantom_tools/olympus_patent.py` and
`tests/test_unit/test_olympus_patent.py`. Run `uv run python -m phantom_tools.olympus_patent`.

## Source

- **US 6,501,603 B2**, T. Kasahara, Olympus Optical Co., "Microscope objective lens". Priority
  JP 2000-214076 (2000-07-14), filed 2001-06-20, granted 2002-12-31. Pre-2010 patent.
- Read from Google Patents (`US6501603B2`): the full text, and the PDF
  (`patentimages.storage.googleapis.com/f4/46/e9/67ad0174b44df7/US6501603.pdf`, columns 9–11).
  The tables were parsed from the full text and checked by eye against the PDF scan: they agree.

## Which example

The patent has six embodiments. None is NA 0.95. Two are 20× water-immersion designs with
NA 0.94, and both are transcribed:

| Embodiment | β (with f = 180 mm tube lens) | NA | F | WD | Immersion |
|---|---|---|---|---|---|
| 3 (Table 3, 27 surfaces) | −20× | 0.94 | 9.006 mm | 2.04 mm | n_d 1.333, ν_d 55.79 |
| 4 (Table 4, 26 surfaces) | −20× | 0.94 | 9.005 mm | 2.05 mm | n_d 1.333, ν_d 55.79 |

(Embodiment 1 is 20×/0.8 dry, 2 is 20×/0.9 water, 5 and 6 are 60× and 100× oil.) The paper does
not say which embodiment it used. **Embodiment 4 is the suggested default**, on weak evidence: in
the paper's Fig. 2 rendering the G1B group is a short cemented block followed by a longer one
(Embodiment 4: 8.9 mm doublet, then 12.7 mm triplet; Embodiment 3 has two 8.4 mm doublets and
an extra singlet), and a single flat-topped dome follows it (Embodiment 4's convex-plano element,
r14 = ∞). The figure is 120 px wide, so Rob should confirm.

## Files

| File | What |
|---|---|
| `us6501603_table3_as_printed.csv`, `us6501603_table4_as_printed.csv` | The tables **exactly as printed**: surface, R, D, n_d, ν_d. Blank n_d/ν_d means air. Plane = `inf`. |
| `us6501603_stated_values.json` | What the patent states: β, NA, F, WD, immersion liquid, Condition (1) D/F, tube lens. |
| `corrections.csv` | Corrections to the printed tables, one row each with its reason. **Empty: none were needed.** |
| `glass_substitutions.csv` | Catalogue glass for each printed (n_d, ν_d), with the catalogue values and the difference. |
| `closure_check_output.txt` | Output of the check script. |

**Units:** mm; n_d and ν_d at the d line (587.56 nm). Surfaces are numbered from the object
side; D is the on-axis spacing to the next surface and the glass after a surface is on its row.

## What the patent does not give

- **No semi-diameters, no front or rear aperture, no stop position.** The build leaves the
  semi-diameters to Optiland. Apertures (OBA Ø ≈ 17 mm, front clear aperture) are for #21.
- **No glass names**, only n_d and ν_d.
- **No tube-lens prescription**: only that β assumes an f = 180 mm imaging lens.

## Checks (Optiland 0.6.3)

The objective is built **reversed**: a collimated beam of diameter 2·F·NA = 16.93 mm enters the
rear lens (the stop) and focuses into water. On axis this is equivalent to sample → back aperture.

| Check | Embodiment 3 | Embodiment 4 |
|---|---|---|
| EFL (paraxial; stated F) | 9.0055 mm (9.006) | 9.0055 mm (9.005) |
| Condition (1) D/F (stated) | 8.913 (8.914) | 8.911 (8.911) |
| Real NA in water for Ø 2·F·NA | 0.9401 | 0.9404 |
| d-line best-focus WD (stated) | 2.0446 mm (2.04) | 2.0503 mm (2.05) |
| On-axis RMS WFE at best focus, d / 520 nm | 0.016 / 0.018 waves | 0.015 / 0.015 waves |

Both close with no corrections. The real marginal ray reaching NA 0.94 for a 2·F·NA beam shows
the sine condition holds. Both are diffraction-limited on axis (Strehl ≥ 0.95) at the d, F, C, g
lines and 520 nm, each at its own best focus; the focal shift across d–F–C–g is within 2 µm. With
the catalogue glasses the EFL changes by under 0.001 mm and the RMS by under 0.01 waves.

Embodiment 3 at its printed WD (2.04) has 0.87 waves RMS, because best focus is 4.6 µm further
out (2.0446). That is within the rounding of the printed 2.04, so it is not a transcription error.

## Assumptions

1. **Model glasses** from the printed n_d and ν_d (Optiland `AbbeMaterial`, Buchdahl model)
   are the reference build. The patent defines its glasses only by these two numbers.
2. **Catalogue glasses** (`glass_substitutions.csv`, for #21's `.zmx`): the nearest Ohara or
   Schott glass in Optiland's database, preferring an exact n_d. The listed catalogue n_d and
   ν_d were computed from Optiland's dispersion data. Eight of eleven match exactly; fused silica
   (LITHOSIL-Q, Δn_d −0.00009), ν_d 81.08 (S-FPL51Y, Δν_d +0.06) and ν_d 94.99 (FPL53,
   Δν_d −0.03) do not. Several matches (SSL2, BPM4, PBM2Y, PBM3, PBM8, FPL53) are legacy Ohara
   glasses of the patent's era; Zemax may need its legacy Ohara catalogue for them.
3. **Water** is the patent's model liquid (n_d 1.333, ν_d 55.79) in both builds.
4. **NA 0.94, not 0.95.** The patent's designs are NA 0.94; Zinter & Levene and Olympus quote
   0.95. The model keeps the patent's value.
5. **Product name.** The paper calls the objective "XLUMPLFLN 20XW". Olympus's current
   XLUMPLFLN20XW is NA 1.0; the NA 0.95 product was, as far as we know, the earlier XLUMPlanFl
   20×/0.95W. This folder keeps the issue's name. Flagged for Rob.

## Licence

US patents are public documents. The USPTO's position is that the text and drawings of a patent
are typically not subject to copyright, and this patent carries no copyright notice. A lens
prescription is numerical data. The patent itself expired in 2021 (Google Patents: "Expired –
Lifetime, expires 2021-08-01"; the Japanese counterpart lapsed for unpaid fees), so using the
design is not restricted either. We see no obstacle to committing the transcription or a derived
`.zmx`, with this source cited. **This is not legal advice; Rob to confirm** before a `.zmx`
derived from it is published (plan §5 point 5).
