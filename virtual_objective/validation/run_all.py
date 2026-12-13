"""Run every comparison, then draw the figures (about 2 minutes).

``uv run python -m virtual_objective.validation.run_all``; then rebuild the site with
``uv run python -m phantom_tools.site.build_site``.
"""

from __future__ import annotations

from virtual_objective.validation import cousa, defocus, dll, ideal_lens, patents, plots


def main() -> None:
    """Write ``results/*.json`` and ``plots/*.png``."""
    for module in (dll, patents, ideal_lens, defocus, cousa):
        module.main()
    plots.main()


if __name__ == "__main__":
    main()
