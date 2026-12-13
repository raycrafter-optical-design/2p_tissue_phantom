"""Pass/fail tolerances of the virtual-objective validation, each with its reason.

The same numbers and reasons are in ``log.md`` (2026-12-13, issue #7). A tolerance is chosen
before the comparison is read and is not adjusted to make a comparison pass.
"""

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
# field (the virtual objective's is about 1e-13, an ideal lens with the wrong path 368).
COMA_WAVES_PER_MM = 1e-3
