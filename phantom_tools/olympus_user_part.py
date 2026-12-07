"""The Olympus 20x/0.94W objective as a .zmx file and a RayCrafter user part (issue #21).

The prescription and apertures are built in Optiland by ``olympus_forward``. This module

1. writes that as Optiland's Zemax text, corrects the glass lines Optiland writes wrongly (see
   ``_optiland_zmx_text``), reads it with RayCrafter's ``load_zmx`` and writes the committed
   ``.zmx`` files with RayCrafter's ``save_zmx``, so that they are in the form RayCrafter's own
   export and Zemax read;
2. makes the RayCrafter user part from the catalogue-glass file and saves it in this repository
   (never in the user's own parts folder: copy it there to use it).

``python -m phantom_tools.olympus_user_part --write`` rewrites the files. The checks are in
``olympus_forward_checks``.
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

from phantom_tools import olympus_forward as forward
from phantom_tools import olympus_patent as patent

OBJECTIVE_DIR = forward.OBJECTIVE_DIR
CATALOGUE_ZMX = OBJECTIVE_DIR / "olympus_xlumplfln20xw_us6501603_emb4.zmx"
MODEL_GLASS_ZMX = OBJECTIVE_DIR / "olympus_xlumplfln20xw_us6501603_emb4_model_glass.zmx"
GAUSS_STOP_ZMX = OBJECTIVE_DIR / "olympus_xlumplfln20xw_us6501603_emb4_gauss_stop.zmx"
USER_PART_FOLDER = OBJECTIVE_DIR / "user_part"
USER_PART_NAME = "Olympus XLUMPLFLN20XW (US6501603)"
LENS_LABEL = "Olympus L{number}"


def field_heights_mm() -> tuple[float, ...]:
    """Object heights of the fields in the .zmx (``zmx_field_heights_mm`` in ``apertures.json``)."""
    return tuple(forward.load_aperture_settings()["zmx_field_heights_mm"])


def _optiland_zmx_text(glasses: str, variant: str | None = None) -> str:
    """Optiland's Zemax text for the forward objective, with its glass lines corrected.

    Optiland writes a model glass (the water, and every glass when ``glasses`` is "model") as
    ``GLAS MODEL`` with the index at the primary wavelength (520 nm), not at the d line the
    patent gives (n_d 1.333 for the water), and Zemax would read the 520 nm index as n_d. Each
    such line is replaced by ``GLAS ___BLANK 1 0 n_d v_d``, Zemax's own form of a model glass,
    with the patent's printed values.
    """
    gauss_stop = forward.variant_settings(variant)["gauss_stop"]
    optic = forward.build_forward_objective(
        glasses=glasses,
        semi_diameters_mm=forward.semi_diameters_for_variant(variant),
        field_heights_mm=field_heights_mm(),
        gauss_stop=gauss_stop,
    )
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder) / "raw.zmx"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            save_zemax_file(optic, str(scratch))
        text = scratch.read_text(encoding="utf-8")

    stated = patent.load_stated_values()["embodiments"][str(forward.FORWARD_EMBODIMENT)]
    model_glasses = [(stated["immersion_n_d"], stated["immersion_abbe_v_d"])]
    if glasses == "model":
        model_glasses += [
            row.material for row in forward.forward_rows(gauss_stop=gauss_stop) if row.material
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


def write_zmx_files() -> dict[str, list[str]]:
    """Write the two committed .zmx files; return RayCrafter's import notes for each.

    Each is Optiland's text read by RayCrafter and written again by RayCrafter's ``save_zmx``. The
    default variant is written with catalogue and with model glass, the Gauss-stop variant with
    catalogue glass.
    """
    notes = {}
    for glasses, variant, destination in (
        ("catalogue", None, CATALOGUE_ZMX),
        ("model", None, MODEL_GLASS_ZMX),
        ("catalogue", "gauss_stop_na_094", GAUSS_STOP_ZMX),
    ):
        with tempfile.TemporaryDirectory() as folder:
            scratch = Path(folder) / "from_optiland.zmx"
            scratch.write_text(_optiland_zmx_text(glasses, variant), encoding="utf-8")
            imported = import_zmx(scratch)
        save_zmx(imported.state, str(destination))
        notes[destination.name] = imported.notes
    return notes


def label_elements(state: OpticalState) -> None:
    """Name the imported elements: "Olympus L1", "Olympus L2", ... for the lenses in path order,
    "Olympus stop (assumed)" for an aperture inside (the Gauss-stop variant), "Olympus back
    aperture" for the last."""
    number = 0
    for element in state.elements:
        if isinstance(element, PlacedLens):
            number += 1
            element.label = LENS_LABEL.format(number=number)
        elif element is state.elements[-1]:
            element.label = "Olympus back aperture"
        else:
            element.label = "Olympus stop (assumed)"


def objective_state(path: Path = CATALOGUE_ZMX) -> OpticalState:
    """The bench RayCrafter makes of the .zmx: object in water, the objective, the OBA marker,
    with the last element (the aperture at the rear vertex) marked as the back aperture, which an
    imported file does not do."""
    state = import_zmx(path).state
    label_elements(state)
    for element in state.elements:
        element.is_back_aperture = False
    state.elements[-1].is_back_aperture = True
    return state


def make_user_part(path: Path = CATALOGUE_ZMX) -> user_parts.UserPart:
    """The user part: the .zmx's lenses and the rear (back) aperture, first front vertex at 0.

    A user part holds elements only, so the object (water, 2.05 mm in front of the first vertex)
    is not in it. The last element, the aperture at the rear vertex, is marked as the back
    aperture, which RayCrafter stores in a part (format 12, raycrafter#308).
    """
    return user_parts.part_from_elements(USER_PART_NAME, objective_state(path).elements)


def write_user_part() -> Path:
    """Save the user part in ``USER_PART_FOLDER`` (made if needed); return the file."""
    return user_parts.save_part(make_user_part(), USER_PART_FOLDER, overwrite=True)


if __name__ == "__main__":
    import sys

    if "--write" in sys.argv:
        for name, import_notes in write_zmx_files().items():
            print(name)
            for note in import_notes:
                print("  -", note)
        print(write_user_part())
    else:
        print(__doc__)
