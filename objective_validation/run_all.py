"""Run every validation of the aplanatic objective, then draw the figures.

Run: ``uv run python -m objective_validation.run_all``. The phantom runs
(``phantom_delivery``, about 4 min) are skipped with ``--skip-phantom``; the other scripts take
seconds. Results go to ``results/*.json`` and figures to ``plots/*.png``.
"""

from __future__ import annotations

import argparse

from objective_validation import (
    common,
    cousa,
    dll,
    model_checks,
    paraxial,
    patents,
    phantom_delivery,
    plots,
    plots_objectives,
    through_focus,
)
from reproduction.reproduce_zinter_levene import raycrafter_pin


def main() -> None:
    """Run the scripts in order."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-phantom", action="store_true", help="keep the stored phantom_delivery.json"
    )
    arguments = parser.parse_args()
    for module in (model_checks, patents, cousa, dll, through_focus, paraxial):
        module.main()
    if not arguments.skip_phantom:
        phantom_delivery.main()
        # Which RayCrafter made every result: only written when all of them were run
        common.write_result("run", {"raycrafter_pin": raycrafter_pin()})
    plots.main()
    plots_objectives.main()


if __name__ == "__main__":
    main()
