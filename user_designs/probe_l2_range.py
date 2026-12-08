"""Probe L2 positions beyond the follow-up search range (issue #36).

The searches of F2 (Ø2" condenser) and F3/F4 ended at or near the far edge of their range
(``follow_ups.L2_RANGE_MM``); this checks further out. Output was saved as
``results/l2_beyond_search_range.txt``.

    uv run python -m user_designs.probe_l2_range
"""

from raycrafter.core.project_file import read_project

from user_designs import designs
from user_designs import follow_ups as follow

FRONTS_MM = (314.0, 330.0, 350.0, 380.0, 420.0)


def main() -> None:
    """Print the best detector score for each L2 position."""
    kept = read_project(designs.scattering_path("paraxial")).named_designs
    states = {each.name: each.state for each in kept}
    base = states["S1 DFM2/M, BA Ø20"]
    faster = follow.with_l1(base, "AC508-075-A")
    for label, start, part in (
        ("F2", base, "ACL50832U-A"),
        ("F3", faster, "ACL2520U-A"),
        ("F4", base, "ACL3026U-A"),
    ):
        for front in FRONTS_MM:
            value, detector = follow._best_detector(start, part, front, label == "F4")
            print(label, part, front, round(100 * value, 2), detector, flush=True)


if __name__ == "__main__":
    main()
