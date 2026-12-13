"""A patent objective as .zmx files and a RayCrafter user part (issue #21; generalised in #53, #2).

The prescription and apertures are built in Optiland by ``patent_objective_forward``. This module

1. writes that as Optiland's Zemax text, corrects the glass lines Optiland writes wrongly (see
   ``_optiland_zmx_text``), reads it with RayCrafter's ``load_zmx`` and writes the committed
   ``.zmx`` files with RayCrafter's ``save_zmx``, so that they are in the form RayCrafter's own
   export and Zemax read;
2. makes the RayCrafter user part from the catalogue-glass file and saves it in this repository
   (never in the user's own parts folder: copy it there to use it).

``python -m phantom_tools.patent_objective_user_part <folder> --write`` rewrites the files. The
checks are in ``patent_objective_checks``. Which files exist, and the part's name, are in the
objective's ``objective.json`` (``zmx`` and ``user_part``).
"""

import tempfile
import warnings
from pathlib import Path

from optiland.fileio import save_zemax_file
from raycrafter.core import user_parts
from raycrafter.core.state import OpticalState, PlacedLens
from raycrafter.core.zmx_export import save_zmx
from raycrafter.core.zmx_import import ZmxImport, load_zmx
from raycrafter.lenscatalog import vendors

from phantom_tools import patent_objective as patent
from phantom_tools import patent_objective_forward as forward
from phantom_tools.patent_objective import Objective


def zmx_path(objective: Objective, role: str) -> Path:
    """The ``.zmx`` of one role (``catalogue``, ``model_glass`` or ``gauss_stop``)."""
    return objective.directory / objective.spec["zmx"][role]["file"]


def user_part_folder(objective: Objective) -> Path:
    """The folder that holds the committed user part."""
    return objective.directory / objective.spec["user_part"]["folder"]


def user_part_name(objective: Objective) -> str:
    """The user part's name (its file is ``<name>.raycrafter-part``)."""
    return objective.spec["user_part"]["name"]


def field_heights_mm(objective: Objective) -> tuple[float, ...]:
    """Object heights of the fields in the .zmx (``zmx_field_heights_mm`` in ``apertures.json``)."""
    return tuple(forward.load_aperture_settings(objective)["zmx_field_heights_mm"])


def _optiland_zmx_text(objective: Objective, glasses: str, variant: str | None = None) -> str:
    """Optiland's Zemax text for the forward objective, with its glass lines corrected.

    Optiland writes a model glass (the water, and every glass when ``glasses`` is "model") as
    ``GLAS MODEL`` with the index at the primary wavelength (520 nm), not at the d line the
    patent gives (n_d 1.333 for the water), and Zemax would read the 520 nm index as n_d. Each
    such line is replaced by ``GLAS ___BLANK 1 0 n_d v_d``, Zemax's own form of a model glass,
    with the patent's printed values.

    A dry objective's file has its object in air at the working distance and **no cover glass**
    (the cover glass is a plate the user adds in front, as RayCrafter's Window): the objective
    part is the lenses only, as for the water objectives.
    """
    gauss_stop = forward.variant_settings(objective, variant)["gauss_stop"]
    optic = forward.build_forward_objective(
        objective,
        glasses=glasses,
        semi_diameters_mm=forward.semi_diameters_for_variant(objective, variant),
        field_heights_mm=field_heights_mm(objective),
        gauss_stop=gauss_stop,
        with_cover_glass=False,
    )
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder) / "raw.zmx"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            save_zemax_file(optic, str(scratch))
        text = scratch.read_text(encoding="utf-8")

    stated = patent.stated_design(objective)
    # The object's medium comes first (nothing for a dry objective: it is air).
    model_glasses = (
        []
        if stated["immersion_n_d"] == 1.0
        else [(stated["immersion_n_d"], stated["immersion_abbe_v_d"])]
    )
    if glasses == "model":
        model_glasses += [
            row.material
            for row in forward.forward_rows(
                objective, gauss_stop=gauss_stop, with_cover_glass=False
            )
            if row.material
        ]
    lines = text.split("\n")
    next_model = iter(model_glasses)
    for number, line in enumerate(lines):
        if line.startswith("  GLAS MODEL "):
            index, abbe = next(next_model)
            lines[number] = f"  GLAS ___BLANK 1 0 {index} {abbe} 0 0 0 0 0 0"
    if next(next_model, None) is not None:
        raise ValueError("Fewer model glass lines than model glasses")
    return "\n".join(lines)


def import_zmx(path: Path) -> ZmxImport:
    """Read a .zmx with RayCrafter's ``load_zmx`` and the packaged lens catalogue."""
    return load_zmx(str(path), vendors.load_catalog())


def write_zmx_files(objective: Objective) -> dict[str, list[str]]:
    """Write the committed .zmx files; return RayCrafter's import notes for each.

    Each is Optiland's text read by RayCrafter and written again by RayCrafter's ``save_zmx``.
    ``zmx`` in ``objective.json`` lists them: glass set and aperture variant of each.
    """
    notes = {}
    for entry in objective.spec["zmx"].values():
        destination = objective.directory / entry["file"]
        with tempfile.TemporaryDirectory() as folder:
            scratch = Path(folder) / "from_optiland.zmx"
            scratch.write_text(
                _optiland_zmx_text(objective, entry["glasses"], entry["variant"]), encoding="utf-8"
            )
            imported = import_zmx(scratch)
        save_zmx(imported.state, str(destination))
        notes[destination.name] = imported.notes
    return notes


def label_elements(objective: Objective, state: OpticalState) -> None:
    """Name the imported elements: "<prefix> L1", "<prefix> L2", ... for the lenses in path order,
    "<prefix> stop (assumed)" for an aperture inside (the Olympus 20x Gauss-stop variant),
    "<prefix> back aperture" for the last. The prefix is ``label_prefix`` in ``objective.json``."""
    prefix = objective.spec["user_part"]["label_prefix"]
    number = 0
    for element in state.elements:
        if isinstance(element, PlacedLens):
            number += 1
            element.label = f"{prefix} L{number}"
        elif element is state.elements[-1]:
            element.label = f"{prefix} back aperture"
        else:
            element.label = f"{prefix} stop (assumed)"


def objective_state(objective: Objective, path: Path | None = None) -> OpticalState:
    """The bench RayCrafter makes of the .zmx: object in water, the objective, the OBA marker,
    with the last element (the aperture at the rear vertex) marked as the back aperture, which an
    imported file does not do."""
    state = import_zmx(path or zmx_path(objective, "catalogue")).state
    label_elements(objective, state)
    for element in state.elements:
        element.is_back_aperture = False
    state.elements[-1].is_back_aperture = True
    return state


def make_user_part(objective: Objective, path: Path | None = None) -> user_parts.UserPart:
    """The user part: the .zmx's lenses and the rear (back) aperture, first front vertex at 0.

    A user part holds elements only, so the object (water, the working distance in front of the
    first vertex) is not in it. The last element, the aperture at the rear vertex, is marked as
    the back aperture, which RayCrafter stores in a part (format 12, raycrafter#308).
    """
    return user_parts.part_from_elements(
        user_part_name(objective), objective_state(objective, path).elements
    )


def write_user_part(objective: Objective) -> Path:
    """Save the user part in its folder (made if needed); return the file."""
    return user_parts.save_part(
        make_user_part(objective), user_part_folder(objective), overwrite=True
    )


if __name__ == "__main__":
    import sys

    if "--write" in sys.argv:
        target = patent.load_objective(sys.argv[1])
        for name, import_notes in write_zmx_files(target).items():
            print(name)
            for note in import_notes:
                print("  -", note)
        print(write_user_part(target))
    else:
        print(__doc__)
