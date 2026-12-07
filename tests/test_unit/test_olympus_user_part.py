"""The Olympus objective's .zmx files and RayCrafter user part, as RayCrafter reads them."""

import copy
import json
import math

import pytest
from raycrafter.core import collection, user_parts
from raycrafter.core.project_file import element_to_dict

from phantom_tools import olympus_forward as forward
from phantom_tools import olympus_forward_checks as checks
from phantom_tools import olympus_patent as patent
from phantom_tools import olympus_user_part as user_part

CATALOGUE_GLASSES = {
    "LITHOSIL-Q",
    "S-YGH51",
    "S-FPL51Y",
    "SSL2",
    "FPL53",
    "BPM4",
    "S-BSL7",
    "PBM2Y",
}


@pytest.fixture(scope="module")
def part():
    return user_parts.load_part(
        user_part.USER_PART_FOLDER / f"{user_part.USER_PART_NAME}.raycrafter-part"
    )


@pytest.fixture(scope="module")
def design():
    """The part inserted into a design, object in water."""
    return checks.design_with_part()


def test_part_has_nine_lenses_and_the_rear_aperture(part):
    kinds = [type(element).__name__ for element in part.elements]

    assert part.name == "Olympus XLUMPLFLN20XW (US6501603)"
    assert kinds.count("PlacedLens") == 9
    assert kinds[-1] == "PlacedAperture"  # the back aperture at the rear vertex
    assert len(kinds) == 10  # no Gauss stop in the default variant


def test_the_committed_part_is_what_the_zmx_gives(part):
    """Regenerating the part from the committed .zmx gives the same elements."""
    fresh = user_part.make_user_part()

    def as_saved(elements):
        return [element_to_dict(element, on_bench=False) for element in elements]

    assert as_saved(fresh.elements) == as_saved(part.elements)


def test_part_glasses_are_the_catalogue_glasses_without_substitution_notes():
    notes = user_part.import_zmx(user_part.CATALOGUE_ZMX).notes
    text = user_part.CATALOGUE_ZMX.read_text()
    names_in_file = {
        line.split()[1] for line in text.splitlines() if line.startswith("  GLAS ")
    } - {"___BLANK"}

    assert names_in_file == CATALOGUE_GLASSES
    assert not [note for note in notes if "not found" in note or "unknown" in note.lower()]


def test_part_surface_apertures_are_the_derived_ones(part):
    """RayCrafter's clear semi-diameters on each lens surface equal ``apertures_embodiment4.csv``."""
    semi_diameters = forward.load_derived_semi_diameters()
    patent_labels = [label for label in forward.surface_labels()[:-1] if label.isdigit()]
    in_part = [
        radius
        for element in part.elements
        if hasattr(element, "surface_semi_apertures_mm")
        for radius in element.surface_semi_apertures_mm()
    ]

    assert len(in_part) == len(patent_labels)
    for label, radius in zip(patent_labels, in_part, strict=True):
        assert radius == pytest.approx(semi_diameters[label], abs=1e-6), label


def test_back_aperture_element_is_17_1_mm_across(part):
    assert part.elements[-1].diameter_mm == pytest.approx(17.1, abs=1e-6)


def test_gauss_stop_file_has_the_stop_and_the_back_aperture():
    """The labelled variant: the stop in the Gauss air gap sized to NA 0.94."""
    imported = user_part.import_zmx(user_part.GAUSS_STOP_ZMX).state
    apertures = [e for e in imported.elements if type(e).__name__ == "PlacedAperture"]

    assert len(apertures) == 2
    assert apertures[0].diameter_mm / 2 == pytest.approx(
        forward.load_derived_semi_diameters()["stop"], abs=1e-6
    )
    assert apertures[1].diameter_mm == pytest.approx(17.1, abs=1e-6)


def test_effective_focal_length_of_the_model_glass_file_is_the_patents():
    """EFL 9.0055 mm at the d line, a known value (paraxial, from the printed table)."""
    state = user_part.import_zmx(user_part.MODEL_GLASS_ZMX).state
    state.fields[0] = copy.copy(state.fields[0])
    state.fields[0].wavelength_nm = checks.D_LINE_NM

    efl_mm = checks.effective_focal_length_mm(state)

    surfaces = patent.load_patent_table(forward.FORWARD_EMBODIMENT)
    assert efl_mm == pytest.approx(patent.paraxial_focal_length_mm(surfaces), abs=1e-3)
    assert efl_mm == pytest.approx(9.0055, abs=1e-3)


def test_collection_of_an_on_axis_emitter_is_the_na_0948_cone(design):
    """With the O17.1 mm back aperture as the stop RayCrafter collects the NA 0.948 cone, the
    paper's 0.95: (1 - cos(theta)) / 2, theta = asin(NA / 1.333)."""
    ideal = (1 - math.sqrt(1 - (0.9475 / 1.333) ** 2)) / 2

    share = checks.collected_share_of_all(design)

    assert share == pytest.approx(ideal, rel=0.005)


def test_collection_of_the_gauss_stop_file_is_the_na_094_cone():
    ideal = (1 - math.sqrt(1 - (0.94 / 1.333) ** 2)) / 2
    state = checks.marked_import(user_part.GAUSS_STOP_ZMX)

    assert checks.collected_share_of_all(state) == pytest.approx(ideal, rel=0.01)


def test_on_axis_wavefront_is_diffraction_limited_at_best_focus(design):
    shift_mm, rms_waves = checks.best_focus_wavefront(design)

    assert rms_waves < checks.DIFFRACTION_LIMIT_RMS_WAVES
    assert abs(shift_mm) < 0.002  # best focus is within 2 um of the patent's rounded WD


def test_a_user_part_keeps_the_back_aperture_mark(part):
    """RayCrafter stores ``is_back_aperture`` in a part (raycrafter#308, fixed), so the part
    comes back from the file with the rear aperture marked and inserting it needs no manual
    marking: the collection helpers find the objective."""
    assert [element.is_back_aperture for element in part.elements] == [False] * 9 + [True]


def test_collection_helpers_find_the_objective_in_an_inserted_part_without_marking(design):
    assert collection.objective_element_index(design) == len(design.elements) - 1
    assert collection.objective_last_surface(design) == 27
    assert len(collection.objective_only(design).elements) == len(design.elements)


def test_part_file_is_plain_json_with_the_part_name():
    path = user_part.USER_PART_FOLDER / f"{user_part.USER_PART_NAME}.raycrafter-part"

    data = json.loads(path.read_text(encoding="utf-8"))

    assert data["format"] == "raycrafter-part"
    assert data["name"] == user_part.USER_PART_NAME


def test_readme_collection_tables_are_the_generated_ones():
    """The README's collection tables are copied from ``forward_checks_results.json``: re-run
    ``olympus_forward_checks`` and paste them if this fails."""
    results = json.loads(checks.RESULTS_FILE.read_text(encoding="utf-8"))
    readme = (forward.OBJECTIVE_DIR / "README.md").read_text(encoding="utf-8")

    assert checks.collection_tables_markdown(results) in readme


def test_the_committed_results_are_the_ones_the_current_apertures_give():
    """The collection numbers in the committed results follow from the committed apertures."""
    results = json.loads(checks.RESULTS_FILE.read_text(encoding="utf-8"))
    by_variant = dict(checks.collection_variants())
    default_label = forward.variant_settings()["label"]
    diameters, gauss_stop = by_variant[default_label]

    fresh = forward.collected_share_by_field(diameters, [0.0, 0.66], gauss_stop=gauss_stop)

    stored = results["collected_share"][default_label]
    assert stored["0.0"] == pytest.approx(fresh[0.0], rel=1e-9)
    assert stored["0.66"] == pytest.approx(fresh[0.66], rel=1e-9)
