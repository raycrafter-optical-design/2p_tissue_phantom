# Aplanatic virtual objective (prototype)

**Prototype for issue #6.** It moves to RayCrafter (#9) after it has been validated (#7), and is
then deleted here. The issue names `evaluation_tools/`, which is not in this repository; the
prototype lives here as the package `virtual_objective/` (decision in `log.md`, 2026-12-13).
The spec the issue cites (`sine-condition-and-virtual-objective.md` §7 to 8) was not found on this
machine, so the model is built from the texts of #1, #5, #6 and #7; where they leave a choice open
the choice and its reason are in `log.md`.

An objective by what a datasheet gives (focal length, NA, immersion index, back aperture, working
distance), with no lenses. It maps every ray by the Abbe sine condition and gives it the optical
path of a perfect objective, so that OPD, Strehl and PSF of what is built around it are right.

```python
from virtual_objective import AplanaticObjective, FieldFalloff, trace_rays

objective = AplanaticObjective(
    focal_length_mm=9.005, numerical_aperture=0.94, object_index=1.333, working_distance_mm=2.05
)
traced = trace_rays(objective, positions_mm, directions)  # (N, 3) each; focal plane is z = 0
traced.positions_mm, traced.directions, traced.optical_path_mm, traced.accepted
opd_mm = objective.opd_mm(traced)  # against a perfect wavefront
```

Optiland: `virtual_objective.optiland_model.make_optic(objective)` builds object plane, objective
and image plane; `add_aplanatic_surface` puts the surface into a larger system. Both use the same
function as `trace_rays`. Details of the API are in the docstrings.

## Parameters

| Parameter | Meaning | Default |
|---|---|---|
| `focal_length_mm` f | the stated focal length (tube lens / magnification); image side, in air | required |
| `numerical_aperture` | maximum NA = n sin(theta_max) | required |
| `object_index` n | index of the object medium (air 1, water 1.33, oil 1.515) | 1.0 |
| `pupil_diameter_mm` | back aperture | 2 f NA (what the marginal ray needs) |
| `pupil_distance_mm` | back aperture beyond the principal plane | f (back focal plane) |
| `working_distance_mm` | object plane to front of the objective; checked, and the default place of a front aperture | none |
| `magnification` M | finite conjugate (image height / object height); `None` is infinite | `None` |
| `field_limit` | `FrontAperture` or `FieldFalloff` (below) | `None` (off) |
| `field_path` | `"sphere"`: the two-sphere path above; `"plane"` (infinite conjugate): the Debye path n(rho - s.u), a flat wavefront at every field (no second-order aberration, rays normal to the wavefront) | `"sphere"` |

## The equations

Frame: object (focal) plane z = 0, light towards +z, the principal plane at z = rho.

* **Mapping.** A ray of direction (L, M, N) from the object point Y leaves at the transverse
  position `Y + n f (L, M)`: its height from the point's own chief ray is **h = n f sin(theta)**,
  with its azimuth. The marginal ray has n sin(theta) = NA, so the back aperture is **2 f NA** across
  whatever n is (1.33 included; the tangent mapping of an ideal lens would give f tan(theta) = 1.33 f
  at NA 0.8). The chief ray is parallel to the axis (telecentric in object space), the stop is at
  the back focal plane.
* **Output (infinite conjugate).** Collimated, tilted by the paraxial angle: direction
  `(-Y_x/f, -Y_y/f, 1)`, i.e. tan(alpha) = |Y| / f; no distortion is added.
* **Two reference spheres.** Object side: radius rho = n f about the focus (centre z = 0, vertex
  z = rho). Image side: the plane z = rho (a sphere about the image point at infinity). A ray's path
  is n x its length to the object sphere; it is re-launched from the image sphere, at no path.
  *On axis* every ray has n rho before and leaves parallel from the same plane: all paths equal,
  zero OPD, a stigmatic focus at every NA. *Off axis* the terms linear in Y cancel for every ray
  (`n t = n rho - n Y.u + ...` against `-d.P_exit = n Y.u + ...`): no coma linear in field.
  The derivation is in the docstring of `aplanatic.py`.
* **What is left** at second order is an OPD of `(Y.u)^2 / (2 f)`: astigmatism and curvature of
  field of the construction, independent of n. In this construction the wavefront is even in the
  pupil coordinate along the field apart from a tilt, so the coma is zero at all fields (infinite
  conjugate).
* **Finite conjugate.** Spheres of radius rho_o = n f (1 + 1/M) about the object focus and
  rho_i = f (1 + M) about the image point, sharing the vertex plane (thin-lens equation
  n / rho_o + 1 / rho_i = 1 / f, sine condition M = n rho_i / rho_o); rays go to the image point
  -M Y. Stigmatic on axis; coma cubic, not linear, in the field.
* **Acceptance.** A ray is accepted if it reaches the object sphere going forward, n sin(theta) <= NA,
  it is inside the back aperture, and it passes the field limit.

## Field limit (off by default)

A real objective accepts less and less of the NA cone as the object point goes off axis (small
front lens, rear group); a pupil-only model accepts all of it. Two forms, both on `field_limit`:

* `FieldFalloff(heights_mm, shares)`: the accepted share of the NA cone against object height as a
  table (relative to the on-axis value; 0 beyond the last height, the field radius). A ray is
  accepted if its direction component along the point's radial direction is below a cutoff chosen to
  leave exactly the tabulated share of the cone's solid angle (a chord cut; a real aperture cuts with
  an arc). This is the calibration kept as measured and reproduced exactly at its heights.
* `FrontAperture(diameter_mm, distance_mm)`: a circular opening in object space, centred on the
  axis, at a stated distance from the object plane. `calibrate_front_aperture(heights, shares, ...)`
  fits its diameter, and its position too if a range is given; the residual is returned.

`read_collected_share(path, variant)` reads such a list from a `forward_checks_results.json`.

**Worked example: Olympus 20x/0.94W** (US 6,501,603 Emb. 4; PR #44, #21). The numbers of the issue
comment (1.00 at 0, about 0.80 at 0.33, 0.59 at 0.66 and 0.38 at 1.0 mm) are the Gauss-stop variant of
`objectives/olympus_xlumplfln20xw/forward_checks_results.json` (0.801, 0.591, 0.377; also 0.955 at
0.1 and 0.078 at 1.5 mm). The default variant of that file differs by about 0.01 (0.789, 0.582,
0.372). `FieldFalloff` built from the list reproduces it, and the whole objective traced with
`acceptance_share` gives it back to 0.002.

*A finding, not a failure to hide:* one `FrontAperture` at the 2.05 mm working distance cannot follow
that curve (rms residual 0.29 on shares between 0 and 1: the cone is too little cut); the best fit puts
it 0.94 mm from the object, 1.87 mm across (rms 0.018). The real fall-off comes from the front lens
and the rear group together, so a front aperture is an effective, calibrated one ("calibrated, not
independent"); `FieldFalloff` is the faithful form. Zinter and Levene's reciprocity measurement (a
collimated beam into the back aperture at an angle: transmittance against angle) would give such a
list directly.

## Tests (`tests/test_unit/test_virtual_objective*.py`, 36, about 3 s)

On axis: same exit heights and directions as Optiland's ideal lens for small angles, same focal
length (Optiland's paraxial trace), the thin-lens law for a defocused object; sine, not tangent
(NA 0.8: marginal ray at f x 0.8, not 1.33 f; azimuth kept); back aperture 2 f NA for n = 1,
1.33, 1.515; OPD of every ray 0 on axis to 1e-12 mm at NA 0.95, water, oil and finite
conjugates; collimated at the paraxial angle for a field point. **Coma:** the Zernike coma term of
the wavefront for fields up to 0.66 mm, fitted as c1 y + c3 y^3 + c5 y^5 + c7 y^7, has c1 of order
1e-13 waves/mm (infinite conjugate), 4e-11 (finite). The **negative control** is Optiland's own ideal
lens, whose path depends only on where a ray crosses the lens and which breaks the sine condition: the
same fit gives c1 = 368 waves/mm, so the test can fail. The wavefront is not trivially flat: the
second-order astigmatism at 0.66 mm is checked to be large (f = 9 mm, NA 0.8). The field limit:
reproduction of the calibration points, the Olympus list read from the file, the front-aperture
geometry, recovery of a known aperture, and the finding above.

## Limits of the model (for #7)

* **Large field aberration by construction.** The second-order OPD is not designed away. Peak to
  valley / rms (piston and tilt removed) at 520 nm: Olympus 20x (f 9.005, NA 0.94, water): 6.2 / 1.5
  waves at 0.33 mm and 26 / 6.0 at 0.66 mm; f 9 mm, NA 0.8, air: 7.8 / 1.9 and 33 / 7.7. A real plan
  objective has well under 0.1 waves there. Off-axis wavefront figures from this model must say so;
  `field_path="plane"` removes it (review of PR #85); which to use is a decision for #7 (the DLL has the sphere path).
* The wavefront keeps a small tilt, equal to the difference between the tangent and sine image
  mappings (distortion, third order in the field); a reference at the chief ray removes it from OPD.
* At second order the rays are not exactly normal to the wavefront their paths make (Malus's law,
  slope of the OPD above, a few mrad at a high-NA field edge): wavefronts use paths, spots directions.
* Herschel: an aplanat cannot also satisfy the Herschel condition, so through-focus behaviour is
  approximate. No dispersion, transmission, apodisation or polarisation; the image side is air.

## Left for #7

The comparisons (DLL, patents, ideal lens, defocus sweep; none is done here) and the summary pages,
using `trace_rays(objective, positions, directions)` and `AplanaticObjective.opd_mm`. For the DLL,
note its set-up: stop `f` in front of a sphere of radius n f, as the default here (the back focal
plane). Then the move to RayCrafter (#9). Also for #7: the tests check the model against its own derivation and Optiland's ideal lens, not against an independent aplanat; sources far off the focal plane are only paraxially right (a ray's field point is where its line crosses z = 0, which also feeds `FieldFalloff`); the finite conjugate's NA/back-aperture sets differ by 0.1 to 1 % (sag of the image sphere); `make_optic` is a ray container, not a system with a stop for Optiland's aiming. Not done: the spec file could not be checked.

Files: `aplanatic.py` (the objective, the mapping, `trace_rays`, OPD, `acceptance_share`),
`field_limit.py`, `optiland_model.py`.
