"""Olympus 20x/0.94 water objective transcribed from US 6,501,603 B2: load, build and check.

The pipeline is the generic one in ``patent_objective``; this module is the Olympus 20x's view of
it (the objective of ``objectives/olympus_xlumplfln20xw/``, issue #20), with the same names as
before the Nikon 16x and Olympus 40x (issue #53) were added. The tables live in the objective's
folder exactly as printed; corrections (none so far) are applied from ``corrections.csv``.

Run ``uv run python -m phantom_tools.olympus_patent`` to print the checks.
"""

from functools import partial

from phantom_tools import patent_objective as _pipeline
from phantom_tools.patent_objective import (
    C_LINE_UM,
    CHECK_WAVELENGTHS_UM,
    D_LINE_UM,
    DIFFRACTION_LIMIT_RMS_WAVES,
    F_LINE_UM,
    G_LINE_UM,
    PAPER_WAVELENGTH_UM,
    marginal_ray_numerical_aperture,
    on_axis_rms_wavefront_error_waves,
    paraxial_focal_length_mm,
    paraxial_system_matrix,
    paraxial_working_distance_mm,
    strehl_from_rms,
    total_length_mm,
)

# The functions and constants of the generic pipeline that need no objective, kept under the names
# this module had before the pipeline was generalised.
__all__ = [
    "CHECK_WAVELENGTHS_UM",
    "C_LINE_UM",
    "DIFFRACTION_LIMIT_RMS_WAVES",
    "D_LINE_UM",
    "F_LINE_UM",
    "G_LINE_UM",
    "PAPER_WAVELENGTH_UM",
    "marginal_ray_numerical_aperture",
    "on_axis_rms_wavefront_error_waves",
    "paraxial_focal_length_mm",
    "paraxial_system_matrix",
    "paraxial_working_distance_mm",
    "strehl_from_rms",
    "total_length_mm",
]

OBJECTIVE = _pipeline.load_objective("olympus_xlumplfln20xw")
OBJECTIVE_DIR = OBJECTIVE.directory
STATED_VALUES_FILE = OBJECTIVE.file("stated_values")
CORRECTIONS_FILE = OBJECTIVE.file("corrections")
GLASS_SUBSTITUTIONS_FILE = OBJECTIVE.file("glass_substitutions")

EMBODIMENTS = OBJECTIVE.designs  # the two 20x / NA 0.94 water-immersion designs in the patent
# Embodiment 4 is the suggested default: the element layout in Zinter & Levene's Fig. 2 fits it
# better (see the README). This is a judgement for Rob to confirm, not a fact from the paper.
DEFAULT_EMBODIMENT = OBJECTIVE.default_design

load_stated_values = partial(_pipeline.load_stated_values, OBJECTIVE)
load_patent_table = partial(_pipeline.load_patent_table, OBJECTIVE)
patent_conditions = partial(_pipeline.patent_conditions, OBJECTIVE)
build_reversed_objective = partial(_pipeline.build_reversed_objective, OBJECTIVE)
best_focus = partial(_pipeline.best_focus, OBJECTIVE)
check_embodiment = partial(_pipeline.check_embodiment, OBJECTIVE)
format_check = partial(_pipeline.format_check, OBJECTIVE)
_load_glass_substitutions = partial(_pipeline.load_glass_substitutions, OBJECTIVE)
_make_material = _pipeline.make_material


def main() -> None:
    """Print the closure checks for both embodiments, with model and catalogue glasses."""
    _pipeline.main("olympus_xlumplfln20xw")


if __name__ == "__main__":
    main()
