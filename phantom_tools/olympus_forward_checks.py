"""Checks of the Olympus 20x/0.94W .zmx and RayCrafter user part (issue #21).

The pipeline is the generic one in ``patent_objective_checks``; this module is the Olympus 20x's
view of it (``objectives/olympus_xlumplfln20xw/``), with the same names as before the Nikon 16x and
Olympus 40x (issue #53) were added. ``python -m phantom_tools.olympus_forward_checks`` prints the
report and writes ``forward_checks_output.txt`` and ``forward_checks_results.json``.
"""

import json
import warnings
from functools import partial

from phantom_tools import patent_objective_checks as _checks
from phantom_tools.olympus_patent import OBJECTIVE
from phantom_tools.patent_objective_checks import (
    COLLECTION_FIELD_RADII_MM,
    CONVERGENCE_RINGS,
    D_LINE_NM,
    DIFFRACTION_LIMIT_RMS_WAVES,
    FIRST_VERTEX_Z_MM,
    PAPER_WAVELENGTH_NM,
    collected_share_of_all,
    collection_tables_markdown,
    effective_focal_length_mm,
    numerical_aperture_from_share,
)

OUTPUT_FILE = _checks.output_file(OBJECTIVE)
RESULTS_FILE = _checks.results_file(OBJECTIVE)

design_with_part = partial(_checks.design_with_part, OBJECTIVE)
marked_import = partial(_checks.marked_import, OBJECTIVE)
on_axis_rms_wavefront_waves = partial(_checks.on_axis_rms_wavefront_waves, OBJECTIVE)
best_focus_wavefront = partial(_checks.best_focus_wavefront, OBJECTIVE)
pupils = partial(_checks.pupils, OBJECTIVE)
pupils_stop_at_rear_vertex = partial(_checks.pupils_stop_at_rear_vertex, OBJECTIVE)
rear_beam = partial(_checks.rear_beam, OBJECTIVE)
collection_variants = partial(_checks.collection_variants, OBJECTIVE)
run_checks = partial(_checks.run_checks, OBJECTIVE)
report = partial(_checks.report, OBJECTIVE)

__all__ = [
    "COLLECTION_FIELD_RADII_MM",
    "CONVERGENCE_RINGS",
    "D_LINE_NM",
    "DIFFRACTION_LIMIT_RMS_WAVES",
    "FIRST_VERTEX_Z_MM",
    "PAPER_WAVELENGTH_NM",
    "collected_share_of_all",
    "collection_tables_markdown",
    "effective_focal_length_mm",
    "numerical_aperture_from_share",
]

if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        checked = run_checks()
        text = report(checked)
    print(text)
    OUTPUT_FILE.write_text(text, encoding="utf-8")
    RESULTS_FILE.write_text(json.dumps(checked, indent=1) + "\n", encoding="utf-8")
