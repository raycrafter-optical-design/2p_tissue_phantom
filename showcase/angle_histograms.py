"""Angle histograms of the phantom's light for the site's showcase (#76).

For the same set-up as ``make_screenshots.py`` (the paper's Optimised path on the Olympus 20x,
Zinter & Levene l_s 100 phantom, 25 um disc emitter 300 um deep, design as saved) and each
scattering length given, RayCrafter's ``core.scattered_paths.compute_scattered_paths`` gives the
angle to the axis of every photon leaving the tissue top (in the tissue, 1 degree bins) and of
the photons the objective collects, after its last surface (0.25 degree bins), plus the
objective's acceptance angle. Writes ``angle_histograms.json``.

``scattered_paths`` is on RayCrafter ``dev``, not yet at this repository's pinned commit, so
RayCrafter's own environment runs it, from a RayCrafter checkout, which it only reads::

    PYTHONPATH=. uv run python <this file> <design.raycrafter> <output.json> 30 100 1000
"""

import json
import subprocess
import sys
from pathlib import Path

EMITTER_RADIUS_UM = 25.0
EMITTER_DEPTH_UM = 300.0
PRESET = "ZINTER_2011_LS100"


def main() -> None:
    """Compute the histograms (see the module's description) and write the JSON."""
    from raycrafter.core import phantom_settings
    from raycrafter.core.project_file import load_project
    from raycrafter.core.scattered_paths import compute_scattered_paths

    design_path, output = Path(sys.argv[1]), Path(sys.argv[2])
    commit = subprocess.run(
        ["git", "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    runs = []
    for scattering_length_um in [float(value) for value in sys.argv[3:]]:
        state = load_project(design_path)
        phantom_settings.set_tissue_phantom(
            state, PRESET, scattering_length_um=scattering_length_um
        )
        phantom_settings.set_emitter(state, radius_um=EMITTER_RADIUS_UM, depth_um=EMITTER_DEPTH_UM)
        phantom, emitter = phantom_settings.design_phantom(state)
        paths = compute_scattered_paths(state, phantom, emitter)
        if paths.unavailable_reason:
            raise RuntimeError(paths.unavailable_reason)
        runs.append(
            {
                "scattering_length_um": phantom.scattering_length_um,
                "anisotropy_g": phantom.anisotropy_g,
                "photons_emitted": paths.photons,
                "photons_escaped": paths.escaped,
                "photons_collected": paths.collected,
                "acceptance_deg": paths.acceptance_deg,
                **{
                    name: {
                        "edges_deg": histogram.edges_deg.tolist(),
                        "share": histogram.share.tolist(),
                        "count": histogram.count,
                        "angle_holding_90_percent_deg": histogram.angle_holding(0.9),
                    }
                    for name, histogram in (
                        ("leaving_tissue", paths.leaving_tissue),
                        ("leaving_objective", paths.leaving_objective),
                    )
                },
            }
        )
        print(f"l_s {scattering_length_um:g}: {paths.escaped} escaped, {paths.collected} collected")
    output.write_text(
        json.dumps(
            {
                "made_by": "showcase/angle_histograms.py",
                "raycrafter_commit": commit,
                "function": "raycrafter.core.scattered_paths.compute_scattered_paths",
                "design": design_path.name,
                "phantom_preset": PRESET,
                "emitter": {
                    "shape": "disc",
                    "radius_um": EMITTER_RADIUS_UM,
                    "depth_um": EMITTER_DEPTH_UM,
                },
                "runs": runs,
            },
            indent=1,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
