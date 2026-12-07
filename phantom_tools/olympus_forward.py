"""The Olympus 20x/0.94W objective in the forward direction, with apertures (issue #21).

The pipeline is the generic one in ``patent_objective_forward``; this module is the Olympus 20x's
view of it (``objectives/olympus_xlumplfln20xw/``), with the same names as before the Nikon 16x and
Olympus 40x (issue #53) were added. See ``patent_objective_forward`` for what the apertures are and
how they are derived. ``python -m phantom_tools.olympus_forward --derive`` rewrites the derived
apertures CSV.
"""

from functools import partial

from phantom_tools import patent_objective_forward as _forward
from phantom_tools.olympus_patent import OBJECTIVE
from phantom_tools.patent_objective_forward import (
    CONE_AZIMUTHS,
    CONE_RINGS,
    OBA_LABEL,
    STOP_LABEL,
    Row,
    clamped_sag_mm,
    edge_thickness_mm,
    launch_rays,
    object_cone,
    passing,
    ray_radii_at_surfaces,
    sag_mm,
)

OBJECTIVE_DIR = OBJECTIVE.directory
APERTURES_FILE = OBJECTIVE.file("apertures")
DERIVED_APERTURES_FILE = OBJECTIVE.file("derived_apertures")
FORWARD_EMBODIMENT = OBJECTIVE.default_design  # apertures are derived for the default embodiment

load_aperture_settings = partial(_forward.load_aperture_settings, OBJECTIVE)
variant_settings = partial(_forward.variant_settings, OBJECTIVE)
load_derived_semi_diameters = partial(_forward.load_derived_semi_diameters, OBJECTIVE)
semi_diameters_for_variant = partial(_forward.semi_diameters_for_variant, OBJECTIVE)
forward_rows = partial(_forward.forward_rows, OBJECTIVE)
surface_labels = partial(_forward.surface_labels, OBJECTIVE)
build_forward_objective = partial(_forward.build_forward_objective, OBJECTIVE)
stop_radius_mm = partial(_forward.stop_radius_mm, OBJECTIVE)
physical_layers = partial(_forward.physical_layers, OBJECTIVE)
layer_edge_thicknesses = partial(_forward.layer_edge_thicknesses, OBJECTIVE)
fit_to_edge_thickness = partial(_forward.fit_to_edge_thickness, OBJECTIVE)
derive_semi_diameters = partial(_forward.derive_semi_diameters, OBJECTIVE)
write_derived_semi_diameters = partial(_forward.write_derived_semi_diameters, OBJECTIVE)
edge_limited_semi_diameters = partial(_forward.edge_limited_semi_diameters, OBJECTIVE)
collected_share_by_field = partial(_forward.collected_share_by_field, OBJECTIVE)
disc_averaged_share = partial(_forward.disc_averaged_share, OBJECTIVE)

__all__ = [
    "CONE_AZIMUTHS",
    "CONE_RINGS",
    "OBA_LABEL",
    "STOP_LABEL",
    "Row",
    "clamped_sag_mm",
    "edge_thickness_mm",
    "launch_rays",
    "object_cone",
    "passing",
    "ray_radii_at_surfaces",
    "sag_mm",
]

if __name__ == "__main__":
    import sys

    if "--derive" in sys.argv:
        for row in write_derived_semi_diameters():
            print(
                row["surface"],
                f"{row['needed_mm']:.3f}",
                f"{row['semi_diameter_mm']:.3f}",
                row["set_by"],
            )
    else:
        print(__doc__)
