"""What the Z1 comparison compares: the metrics, bins, statements and exit statuses.

Shared by ``compare_sample.py`` (the comparison) and ``compare_report.py`` (the report), so the
two agree and neither imports the other.
"""

import numpy as np

NA_CONE = 0.95
OFA_DIAMETER_MM = 4.4  # the Olympus front surface's clear diameter (objectives/, surface 1: 2.201)

# Fixed bin edges for the two distributions (see compare_stats). Radii beyond the last edge (the
# box's half diagonal is 7.07 mm) and angles beyond 90 degrees go in the end bins.
RADIUS_EDGES_UM = np.linspace(0.0, 7200.0, 14401)  # 0.5 um bins
ANGLE_EDGES_DEG = np.linspace(0.0, 90.0, 9001)  # 0.01 degree bins
EDGES = {"radius_um": RADIUS_EDGES_UM, "polar_angle_deg": ANGLE_EDGES_DEG}

# (key, label, in the verdict?)
FRACTION_METRICS = (
    ("escape_fraction", "escape fraction", True),
    ("na_cone_fraction", f"inside NA {NA_CONE} cone", True),
    ("ofa_fraction", f"OFA, in focus (O{OFA_DIAMETER_MM} mm at front vertex)", True),
    ("ofa_patent_wd_fraction", "OFA, variant: patent WD behind coverslip", False),
)
DISTRIBUTIONS = (
    ("radius_um", "radius at tissue top (um)"),
    ("polar_angle_deg", "polar angle in water (deg)"),
)
STATUS_ORDER = ("FAIL", "ERROR", "INCOMPLETE", "PASS")
EXIT_STATUS = {"PASS": 0, "FAIL": 1, "ERROR": 2, "INCOMPLETE": 3}

# Zemax-side differences, stated and not copied (RUN_ZEMAX_SCATTERING.md; Rob decides)
ZEMAX_SIDE_DIFFERENCES = (
    "fresnel mode only: OpticStudio also traces the reflection at the coverslip/water face and "
    "repeated reflections inside the coverslip (about 0.4 % each); RayCrafter has one Fresnel at "
    "the tissue top.",
    "fresnel mode only: each Zemax ray has a definite random polarisation, RayCrafter uses the "
    "s/p mean (equal in expectation); N-BK7 absorbs about 2e-4 per mm in OpticStudio, "
    "RayCrafter's Stage A has no coverslip.",
    "OpticStudio cuts a ray at 4000 intersections (a bulk scatter counts as one); the share of "
    "power this affects is in each run's meta.json and shown as a warning when above 1 %.",
    "Edge footprint: RayCrafter counts photons that leave the tissue top near the box edge. In "
    "Zemax those leave through the coverslip's side (0.02 to 0.09 % of emitted) or miss the "
    "10 mm detector (0.03 to 0.13 %; the reviewer's estimate from RayCrafter's rays).",
)
# Statements about what this comparison can and cannot see, for the report
LIMITS = (
    "The floors set every tolerance on the planned grid: the escape fraction is at least about "
    "0.6, so the KS limit D_4sigma is about 0.013 on the quick grid and 0.004 on the full grid "
    "(the floor is 0.02), and 4 x SE of a fraction is about 0.8 points on quick and below the "
    "0.5-point floor on full. Noise alone fails nothing; a real difference has to exceed the "
    "floors. Reviewer's checks of what that detects (RayCrafter against itself, 200 000 "
    "photons): radius scaled by 5 % gives D = 0.018 at depth 400 (passes) and 0.041 at depth 0 "
    "(fails); polar angle shifted by 1 degree gives D = 0.020 (borderline) and by 2 degrees "
    "0.037 (fails); g from 0.9254 to 0.90 moves the escape fraction by 1.8 to 3 points "
    "(caught) but the radius D only to 0.017 to 0.021; l_s changed by 10 % moves the escape "
    "fraction by 0.8 to 1.3 points (caught) and the radius D by less than 0.008.",
    "In this stack (tissue 1.335, water 1.33588, N-BK7 1.52016) nothing is totally internally "
    "reflected, so Z1 does not test RayCrafter's total-internal-reflection branch in either mode "
    "(a point for Z2 and Z3).",
)
