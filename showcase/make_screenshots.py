"""Native screenshots of RayCrafter with a tissue phantom, for the site's showcase (#76).

Opens the paper's set-up (``reproduction/zinter_levene_2011.raycrafter``: the Olympus 20x and the
Optimised collection path to the paper's 5 × 5 mm photocathode), gives it the Zinter & Levene l_s 100
phantom with a 25 µm disc emitter 300 µm deep (a small emitter shows the scattering halo; the
default 2 mm disc hides it), shows the Detector and Footprint diagram tabs, and for each
scattering length saves the window and crops of its parts once every background job (live
numbers, scattered-light band, density images) has finished. The design is as saved (focused
at the tissue top); only l_s changes between shots. Writes ``shots.json`` (settings, RayCrafter
commit, the live numbers) and a log beside the images.

RayCrafter's own environment runs it, from a RayCrafter checkout, which it only reads::

    PYTHONPATH=. uv run python <this file> <design.raycrafter> <output folder> 30 100 1000
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

EMITTER_RADIUS_UM = 25.0
EMITTER_DEPTH_UM = 300.0
PRESET = "ZINTER_2011_LS100"
WINDOW_PX = (1440, 900)
SETTLE_SECONDS = 120


def main() -> None:
    """Make the screenshots (see the module's description)."""
    design_path, output = Path(sys.argv[1]), Path(sys.argv[2])
    scattering_lengths_um = [float(value) for value in sys.argv[3:]]
    output.mkdir(parents=True, exist_ok=True)
    with open(output / "make_screenshots.log", "w") as log:
        try:
            shots_file = make_shots(design_path, output, scattering_lengths_um, log)
            log.write(f"wrote {shots_file.name}\n")
        except Exception:  # noqa: BLE001 (logged; the window cannot raise to a terminal)
            log.write(traceback.format_exc())
    os._exit(0)  # Qt's threads would otherwise keep the process alive


def make_shots(design_path: Path, output: Path, scattering_lengths_um: list[float], log) -> Path:
    """Open the window, take the shots, write ``shots.json``; return its path."""
    from PyQt6.QtCore import QSettings
    from PyQt6.QtWidgets import QApplication

    app = QApplication([])
    from raycrafter.gui.style import app_palette

    app.setPalette(app_palette())
    from raycrafter.core import phantom_settings
    from raycrafter.core.model import OpticalModel
    from raycrafter.core.project_file import load_project
    from raycrafter.gui import analysis_modes
    from raycrafter.gui.main_window import MainWindow
    from raycrafter.gui.tool_palette import Tool

    commit = subprocess.run(
        ["git", "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    branch = subprocess.run(
        ["git", "branch", "--show-current"], capture_output=True, text=True, check=True
    ).stdout.strip()

    state = load_project(design_path)
    phantom_settings.set_tissue_phantom(state, PRESET)
    phantom_settings.set_emitter(state, radius_um=EMITTER_RADIUS_UM, depth_um=EMITTER_DEPTH_UM)
    model = OpticalModel(empty=True)
    model.state = state
    model.clear_undo_history()
    # The window keeps its analysis mode in the user's settings: use a file of its own instead
    with tempfile.NamedTemporaryFile(suffix=".ini", delete=False) as settings_file:
        settings = QSettings(settings_file.name, QSettings.Format.IniFormat)
    analysis_modes.window_settings = lambda: settings
    window = MainWindow(model)
    followed = []  # every result behind the live numbers, the last one in the window

    def follow(state, photons, compute=window.phantom_results.compute):
        followed.append(compute(state, photons))
        return followed[-1]

    window.phantom_results.compute = follow
    window.resize(*WINDOW_PX)
    window.show()
    window.tool_palette.tool_actions[Tool.ADD_FIELD].trigger()  # the phantom's panel
    # Summary: one pane each for the rays (left), the field (middle) and the phantom's panel
    window.set_analysis_mode(analysis_modes.Mode.SUMMARY)
    window.show_tab(window.detector_panel)
    window.show_tab(window.footprint_diagram_panel)
    for _ in range(10):
        app.processEvents()

    def busy() -> bool:
        return (
            window.scattered_light.is_busy()
            or window.phantom_results.is_computing
            or window.detector_panel.phantom_job.busy
            or window.footprint_diagram_panel.phantom_job.busy
        )

    shots = []
    for scattering_length_um in scattering_lengths_um:
        window.phantom_editor.refresh()
        window.phantom_editor.phantom_boxes["scattering_length_um"].setValue(scattering_length_um)
        for _ in range(3):  # a finished job can start another (quick pass, then full)
            window.recompute_and_redraw()
            window.update_slow_plots()
            app.processEvents()
            start = time.time()
            while busy() and time.time() - start < SETTLE_SECONDS:
                app.processEvents()
                time.sleep(0.02)
            for _ in range(20):
                app.processEvents()
                time.sleep(0.01)
        tag = f"ls{int(scattering_length_um):04d}"
        parts = {
            "window": window,
            "side_view": window.side_view,
            "detector": window.detector_panel,
            "footprint": window.footprint_diagram_panel,
            "phantom_panel": window.phantom_editor,
        }
        for name, widget in parts.items():
            widget.grab().save(str(output / f"{tag}_{name}.png"))
        phantom = window.model.state.tissue_phantom
        detector = followed[-1].depths[0].places[-1]
        shot = {
            "scattering_length_um": phantom.scattering_length_um,
            "anisotropy_g": phantom.anisotropy_g,
            "still_busy": busy(),
            "band_drawn": window.scattered_light.is_drawn(),
            "light_delivered": window.collection_readout.text(),
            "panel_status": window.phantom_editor.results.status.text(),
            "panel_shares": {
                name.text(): value.text()
                for name, value in zip(
                    window.phantom_editor.results.row_labels, window.phantom_editor.results.values
                )
            },
            "detector_of_emitted_percent": 100 * detector.fraction_of_emitted,
            "detector_of_emitted_se_percent": 100 * detector.standard_error_of_emitted,
            "images": {name: f"{tag}_{name}.png" for name in parts},
        }
        shots.append(shot)
        log.write(json.dumps(shot) + "\n")
        log.flush()
    shots_file = output / "shots.json"
    shots_file.write_text(
        json.dumps(
            {
                "made_by": "showcase/make_screenshots.py",
                "raycrafter_branch": branch,
                "raycrafter_commit": commit,
                "design": design_path.name,
                "phantom_preset": PRESET,
                "emitter": {
                    "shape": "disc",
                    "radius_um": EMITTER_RADIUS_UM,
                    "depth_um": EMITTER_DEPTH_UM,
                },
                "window_px": [window.width(), window.height()],  # the screen may be smaller
                "shots": shots,
            },
            indent=1,
        )
        + "\n"
    )
    return shots_file


if __name__ == "__main__":
    main()
