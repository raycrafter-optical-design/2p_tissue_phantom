"""Comparisons that validate the aplanatic virtual objective (issue #7).

Each module writes one JSON file to ``virtual_objective/results/``; the site page
(``phantom_tools/site/pages_virtual_objective.py``) reads those files and nothing else. Run them
all with ``uv run python -m virtual_objective.validation.run_all``. The tolerances and the reason
for each are in ``tolerances.py`` and ``log.md`` (2026-12-13).
"""
