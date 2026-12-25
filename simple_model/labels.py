"""Labels for the sets and rows of the simple model's comparison (#124).

The results name the WP7 sets by the emitter disc's radius ("WP7, emitter radius 0.25 mm", and
"0.25 mm" in the glow check). A bare "0.25 mm emitter" reads as a diameter, so the page and the plots
give the diameter, worked out here from the name.
"""

from __future__ import annotations

import re


def emitter_radius_mm(name: str) -> float | None:
    """The emitter disc's radius that a set's or a glow check's name ends with, or None if the
    name gives none (the Fig. 6c layouts, whose emitter is a box)."""
    stated = re.fullmatch(r"(?:.*emitter radius )?([\d.]+) mm", name)
    return float(stated.group(1)) if stated else None


def emitter_diameter(name: str) -> str:
    """The emitter's diameter, such as "Ø0.5 mm", from a name that gives its radius."""
    radius_mm = emitter_radius_mm(name)
    if radius_mm is None:
        raise ValueError(f"No emitter radius in {name!r}")
    return f"Ø{2 * radius_mm:g} mm"


def emitter_label(name: str) -> str:
    """The diameter with the radius beside it: "Ø0.5 mm emitter (radius 0.25 mm)"."""
    return f"{emitter_diameter(name)} emitter (radius {emitter_radius_mm(name):g} mm)"


def set_label(name: str) -> str:
    """A WP7 set's name in words, "User designs, Ø0.5 mm emitter (radius 0.25 mm)"; other sets
    keep their name."""
    if emitter_radius_mm(name) is None:
        return name
    return f"User designs, {emitter_label(name)}"


def split_row(name: str) -> tuple[str, str]:
    """The design and the detector of a WP7 row, named "design (detector)"."""
    design, detector = name.rsplit(" (", 1)
    return design, detector.removesuffix(")")
