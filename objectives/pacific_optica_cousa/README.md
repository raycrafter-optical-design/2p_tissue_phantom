# Pacific Optica Cousa, a black-box objective (no prescription)

The Cousa is a 10x/0.5 air objective for two-photon microscopy (Nature Methods 2023,
<https://doi.org/10.1038/s41592-023-02098-1>; vendor page <https://pacificoptica.com/cousa/>). It
is the **black-box tier** of the reference objectives (#2): unlike the four patent objectives
beside it, there is **no lens prescription here**, and none exists to transcribe. The vendor
publishes a Zemax black box (`Cousa_BlackBox.zmx`, <https://pacificoptica.com/Cousa_BlackBox.zip>),
which traces rays through the lens but does not reveal its surfaces. This folder holds only what is
public or measured on the box.

## What exists and where

| What | Where |
| --- | --- |
| Datasheet values (f, NA, working distance, immersion) | `datasheet.json` here |
| Zemax's numbers for the box (RMS wavefront, Strehl, RMS spot against field; chief ray) | `zemax_reference_values.json` here, copied from the `evaluation` repository's reference output (commit `057a246c`, `designs/blackbox/Cousa/Zemax_reference_output/own_fields/`, OpticStudio 24.1.3, 2026-12-06) |
| The vendor's black box and the evaluation of RayCrafter's surrogate against it | `evaluation/designs/blackbox/Cousa/` (`design.json`, `zemax_analyses.md`) |
| The RayCrafter part: a polynomial surrogate fitted to rays Zemax traced through the box | `raycrafter.lenscatalog.whitebox`, part name "Pacific Optica Cousa" (read with `whitebox.surrogate("Pacific Optica Cousa")`) |
| Comparison with a datasheet-only virtual objective | `virtual_objective/validation/cousa.py`, result `virtual_objective/results/cousa.json`, page `docs/virtual_objective.html` |

The vendor's file is not copied here (its licence is the vendor's); fetch it from the link above.

## Datasheet values

Effective focal length 20 mm, NA 0.5 (so a 2 f NA = 20 mm back aperture; the file's stop is 10 mm
in radius), working distance 20 mm in air, **air immersion** (n = 1), 10x, entrance pupil 20 mm,
scan angle +-3 degrees nominal (+-5 usable), wavelengths 910 to 930 nm (800 to 1300 nm full),
correction collar for 0 to 1 mm of cover glass.

These are what a virtual objective is built from (`AplanaticObjective(20, 0.5, 1.0)`). The
datasheet's 20 mm working distance is longer than the principal sphere's rim distance of an
aplanatic objective of this f and NA (17.3 mm), so the model refuses it as a working distance (see
the page).

## What the box is traced with

In the file the box looks into a 0.17 mm BK7 coverslip and then water (tissue); RayCrafter uses its
N-BK7 and water. The virtual objective models the lens in air and does not include them: the real
lens is corrected for that glass and water, and the comparison states it.

## Status

Black-box tier: no lens-by-lens Zemax check of a prescription is possible, and none is claimed.
