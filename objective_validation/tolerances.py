"""Pass/fail tolerances of the aplanatic-objective validation, each with its reason.

The same numbers and reasons are in ``log.md`` (2026-12-13 for those carried over from #7, and
2026-12-14 for the new ones of #9). A tolerance is chosen before the comparison is read and is not
adjusted to make a comparison pass.
"""

# The model's own checks (``model_checks.py``): the implementation against its derivation. These
# are identities, so the tolerance is double-precision rounding with room for the sums involved
# (a few hundred rays, paths of tens of mm): 1e-9 mm and 1e-5 waves (1e-9 mm is 2e-6 of a wave
# at 520 nm; the waves tolerance leaves a factor 5).
EXACT_MM = 1e-9
EXACT_WAVES = 1e-5

# Agreement with the prototype it was ported from, rays frozen before the prototype was deleted
# (``prototype_reference.json``): the same formulas in the same order, so double precision again.
# 1e-9 mm is the size the port's own tests (RayCrafter #357) hold it to.
PROTOTYPE_AGREEMENT_MM = 1e-9

# The field limit given a table of (height, share) must give the table back, to the accuracy of
# the quadrature of the NA cone that measures a share (Gauss-Legendre in cos(theta), 160 polar and
# 360 azimuth nodes; the table's own interpolation and the chord cut leave 2e-4 on the Olympus
# table, the prototype's value). 1e-3 of the cone is five times that.
FIELD_LIMIT_TABLE_SHARE = 1e-3

# Two models of the same objective "differ" in a collected solid angle or a back aperture when the
# ratio is further than this from 1: 5 %. A 5 % error in a collected
# light (or in the back aperture a design must provide) is the smallest that changes a design
# decision, and is well above the sampling error of the scattering runs (below 1 % of the light
# delivered, from their replicates). The 1 % and 10 % crossovers are given as well.
PARAXIAL_DIFFERENCE_RELATIVE = 0.05
PARAXIAL_DIFFERENCE_LEVELS = (0.01, 0.05, 0.10)

# The M1 tolerances of issue #7 (Strehl +-0.02, RMS wavefront +-10 % or +-0.01 waves). They apply
# where both sides have a wavefront; the DLL has none (its OPD is its sag, log.md 2026-12-08).
STREHL_ABSOLUTE = 0.02
WAVEFRONT_RELATIVE = 0.10
WAVEFRONT_ABSOLUTE_WAVES = 0.01

# Pupil mapping: where a ray of a given object direction crosses the back focal plane, as a
# fraction of the marginal-ray height f NA. A mapping error of this size moves the edge of the
# collected cone by the same fraction of sin(theta), so it changes the collected solid angle by
# about twice as much (area scales with the square): 1 % of the radius is 2 % of the light, as
# large as the differences between the aperture variants of the patent objectives'
# forward checks (0.01 to 0.06 of the share).
PUPIL_MAPPING_RELATIVE = 0.01

# Ray direction after the objective, as a fraction of the field angle tan(alpha) = Y / f: the
# distortion the model must not add. The virtual objective adds none; a real plan objective is
# specified to a few tenths of a percent, so 1 % is the loosest agreement worth calling "the same".
DIRECTION_RELATIVE = 0.01

# A difference of RMS wavefront between the virtual and a real objective that is not worth
# worrying about: Marechal's criterion (Strehl 0.8 at 1/14 wave RMS). Above it, the two do not
# agree even as to whether the objective is diffraction limited.
MARECHAL_RMS_WAVES = 1.0 / 14.0

# Accepted share of the NA cone against object height (share relative to the on-axis one): the
# virtual objective must follow the real one within this. 0.05 is the size of the largest
# difference the forward checks find between plausible aperture choices (back aperture +-10 %).
ACCEPTED_SHARE_ABSOLUTE = 0.05

# The ideal lens may not show coma; the coma coefficient must be below this many waves per mm of
# field (the virtual objective's is about 1e-13, an ideal lens with the wrong path 24 to 3000 depending on the objective).  # noqa: E501
COMA_WAVES_PER_MM = 1e-3
