"""The generic patent-objective pipeline, run on the Nikon 16x, Olympus 40x and (dry) Olympus 10x data folders.

Each objective is transcribed from its patent. The tests check the transcriptions against the
values the patents print, the closure of the optics, and that the committed derived files (apertures,
.zmx, user part, results) are what the code gives.
"""

import csv
import json
import math

import pytest
from raycrafter.core import user_parts
from scipy.optimize import minimize_scalar

from phantom_tools import (
    olympus_patent,
    patent_objective,
    patent_objective_checks,
    patent_objective_forward,
    patent_objective_glass,
    patent_objective_user_part,
)

FOLDERS = ("nikon_cfi75_lwd16xw", "olympus_lumplfln40xw", "olympus_uplsapo10x")
EXPECTED = {
    # folder: (rows per design, focal length mm, NA, WD mm, back aperture mm, lens count)
    "nikon_cfi75_lwd16xw": ({1: 26, 2: 25, 3: 28}, 12.5, 0.8, 3.0, 20.0, 9),
    "olympus_lumplfln40xw": ({1: 19, 2: 19}, 4.5, 0.8, 3.3, 7.2, 6),
    "olympus_uplsapo10x": ({4: 15, 5: 15}, 18.0, 0.4, 3.8, 14.4, 6),
}


@pytest.fixture(params=FOLDERS, scope="module")
def objective(request):
    return patent_objective.load_objective(request.param)


def designs(folder):
    return [(folder, design) for design in EXPECTED[folder][0]]


@pytest.fixture(params=[d for folder in FOLDERS for d in designs(folder)], scope="module")
def folder_and_design(request):
    folder, design = request.param
    return patent_objective.load_objective(folder), design


def test_transcriptions_load_object_side_first(folder_and_design):
    objective, design = folder_and_design
    surfaces = patent_objective.load_patent_table(objective, design)

    assert len(surfaces) == EXPECTED[objective.directory.name][0][design]
    assert [s["surface"] for s in surfaces] == list(range(1, len(surfaces) + 1))
    # The Nikon front is a plane in water; the Olympus 40x fronts have R = -50 and 80 mm.
    first_radius = {
        ("nikon_cfi75_lwd16xw", 1): float("inf"),
        ("nikon_cfi75_lwd16xw", 2): float("inf"),
        ("nikon_cfi75_lwd16xw", 3): float("inf"),
        ("olympus_lumplfln40xw", 1): -50.0,
        ("olympus_lumplfln40xw", 2): 80.0,
        ("olympus_uplsapo10x", 4): -10.0179,
        ("olympus_uplsapo10x", 5): -5.9965,
    }
    assert surfaces[0]["radius_mm"] == first_radius[(objective.directory.name, design)]
    assert surfaces[-1]["spacing_mm"] is None


def test_corrections_are_empty_unless_reasoned(objective):
    """Every correction row (none were needed) must state its reason."""
    with objective.file("corrections").open() as file:
        rows = list(csv.DictReader(file))

    assert all(row["reason"].strip() for row in rows)


def test_focal_length_and_working_distance_close(folder_and_design):
    """EFL within 0.05 % of the printed F, and WD within 0.05 % of the printed one."""
    objective, design = folder_and_design
    stated = patent_objective.stated_design(objective, design)
    surfaces = patent_objective.load_patent_table(objective, design)
    n = stated["immersion_n_d"]

    assert patent_objective.paraxial_focal_length_mm(surfaces, n) == pytest.approx(
        stated["focal_length_mm"], rel=5e-4
    )
    assert patent_objective.stated_working_distance_paraxial_mm(surfaces, stated) == pytest.approx(
        stated["working_distance_mm"], rel=5e-4
    )


def test_printed_conditions_match_the_table(folder_and_design):
    """Each printed condition value is reproduced to its tolerance, and each printed range holds,
    except Nikon example 2's group condition (2b), which is the recorded grouping discrepancy."""
    objective, design = folder_and_design
    stated = patent_objective.stated_design(objective, design)
    surfaces = patent_objective.load_patent_table(objective, design)

    for condition in stated["conditions"]:
        value = patent_objective.condition_value(condition, surfaces, stated)
        if "stated" in condition:
            assert value == pytest.approx(condition["stated"], abs=condition["tolerance"]), (
                condition
            )
        if "range" in condition:
            inside = patent_objective.condition_in_range(condition, value, surfaces, stated)
            assert inside == (condition["id"] != "2b"), condition


def test_nikon_example_2_group_condition_is_flagged_not_corrected():
    objective = patent_objective.load_objective("nikon_cfi75_lwd16xw")
    stated = patent_objective.stated_design(objective, 2)
    surfaces = patent_objective.load_patent_table(objective, 2)
    by_id = {c["id"]: c for c in stated["conditions"]}

    printed = patent_objective.condition_value(by_id["2"], surfaces, stated)
    from_text_grouping = patent_objective.condition_value(by_id["2b"], surfaces, stated)

    assert printed == pytest.approx(1.74, abs=0.005)  # surfaces 1-11, as printed
    assert from_text_grouping == pytest.approx(2.32, abs=0.005)  # lenses L1-L5, outside 1-2


def test_imaging_lens_matches_the_printed_tube_lens(objective):
    """Olympus 40x: f = 180 mm exactly; Nikon: f = 194.2 mm, magnification 15.54x not 16x."""
    check = patent_objective.imaging_lens_check(objective)
    expected_f = {
        "nikon_cfi75_lwd16xw": 194.2,
        "olympus_lumplfln40xw": 180.0,
        "olympus_uplsapo10x": 180.0,
    }

    assert check["focal_length_mm"] == pytest.approx(expected_f[objective.directory.name], abs=0.1)


def test_real_marginal_ray_na_matches_the_printed_one(folder_and_design):
    objective, design = folder_and_design
    stated = patent_objective.stated_design(objective, design)
    optic = patent_objective.build_reversed_objective(objective, design, "model")

    na = patent_objective.marginal_ray_numerical_aperture(optic, stated["immersion_n_d"])

    assert na == pytest.approx(stated["numerical_aperture"], abs=3e-3)


@pytest.mark.parametrize("glasses", ["model", "catalogue"])
def test_default_design_is_diffraction_limited_on_axis_at_d_and_520nm(objective, glasses):
    for wavelength in (patent_objective.D_LINE_UM, patent_objective.PAPER_WAVELENGTH_UM):
        _, rms = patent_objective.best_focus(
            objective, objective.default_design, wavelength, glasses
        )
        assert rms < patent_objective.DIFFRACTION_LIMIT_RMS_WAVES


def test_back_aperture_is_two_f_na(objective):
    """Stated in the README: the back aperture is 2 F NA (Nikon 20.0 mm, Olympus 40x 7.2 mm,
    Olympus 10x 14.4 mm)."""
    stated = patent_objective.stated_design(objective)
    expected = EXPECTED[objective.directory.name][4]

    assert 2 * stated["focal_length_mm"] * stated["numerical_aperture"] == pytest.approx(expected)
    settings = patent_objective_forward.load_aperture_settings(objective)
    default = settings["variants"][settings["default_variant"]]
    assert default["oba_diameter_mm"] == pytest.approx(expected)


def test_glass_substitutions_are_close_to_the_printed_glasses(objective):
    """Every substitution is within 0.003 in n_d and 0.4 in nu_d, and every one that is not exact
    (beyond 0.00005 in n_d or 0.055 in nu_d) is marked "no exact match" in the file."""
    with objective.file("glass_substitutions").open() as file:
        rows = list(csv.DictReader(file))

    assert rows
    for row in rows:
        delta_n = float(row["catalogue_n_d"]) - float(row["patent_n_d"])
        delta_v = float(row["catalogue_abbe_v_d"]) - float(row["patent_abbe_v_d"])
        assert abs(delta_n) < 0.003
        assert abs(delta_v) < 0.4
        exact = abs(delta_n) < 5e-5 and abs(delta_v) < 0.055
        assert row["note"].startswith("exact" if exact else "no exact match"), row


def test_nearest_glass_picks_the_closest_and_breaks_ties_to_current_catalogues():
    glass = patent_objective_glass.CatalogueGlass
    glasses = [
        glass("OHARA", "BSL7", 1.51633, 64.14),
        glass("OHARA", "S-BSL7", 1.51633, 64.14),
        glass("SCHOTT", "N-BK7", 1.51680, 64.17),
        glass("HIKARI", "J-X", 1.60000, 40.0),
    ]

    assert patent_objective_glass.nearest_glass(1.5163, 64.1, glasses).name == "S-BSL7"
    assert patent_objective_glass.nearest_glass(1.601, 39.9, glasses).name == "J-X"
    near = patent_objective_glass.scaled_distance(1.51633, 64.14, glasses[0])
    assert near == pytest.approx(0.0)


# ---------------------------------------------------------------------------------------------
# Apertures, .zmx, user part


def test_derived_csv_is_what_the_json_gives(objective):
    """Editing ``apertures.json`` without re-deriving the CSV would be caught here."""
    derived = {
        row["surface"]: row["semi_diameter_mm"]
        for row in patent_objective_forward.derive_semi_diameters(objective)
    }
    committed = patent_objective_forward.load_derived_semi_diameters(objective)

    assert committed.keys() == derived.keys()
    for label, value in derived.items():
        assert committed[label] == pytest.approx(value, abs=1e-4), label


def test_every_glass_piece_and_air_gap_keeps_its_minimum_edge(objective):
    settings = patent_objective_forward.load_aperture_settings(objective)
    semi_diameters = patent_objective_forward.load_derived_semi_diameters(objective)
    caps = settings.get("semi_diameter_caps_mm", {})

    for layer in patent_objective_forward.layer_edge_thicknesses(objective, semi_diameters):
        minimum = (
            settings["min_edge_thickness_mm"] if layer["is_glass"] else settings["min_edge_gap_mm"]
        )
        # A housing cap (Nikon front face) may leave the first glass thinner than the rule.
        if layer["first"] in caps:
            minimum = 0.05
        assert layer["edge_mm"] >= minimum - 1e-3, layer


def test_nikon_front_face_is_inside_the_nose_tip():
    objective = patent_objective.load_objective("nikon_cfi75_lwd16xw")
    semi_diameters = patent_objective_forward.load_derived_semi_diameters(objective)

    assert semi_diameters["1"] <= 3.0  # the O6.0 mm tip of the Thorlabs drawing
    assert semi_diameters["1"] == pytest.approx(2.9)


def test_olympus_air_gap_stop_is_the_on_axis_marginal_ray_there():
    objective = patent_objective.load_objective("olympus_lumplfln40xw")
    stop = patent_objective_forward.semi_diameters_for_variant(objective, "air_gap_stop_na_08")

    assert stop["stop"] == pytest.approx(5.398, abs=2e-3)
    assert stop["stop"] < patent_objective_forward.semi_diameters_for_variant(objective)["5"]


def test_on_axis_collection_is_the_stated_na_cone(objective):
    stated = patent_objective.stated_design(objective)
    semi_diameters = patent_objective_forward.semi_diameters_for_variant(objective)
    na = stated["numerical_aperture"]
    ideal = (1 - math.sqrt(1 - (na / stated["immersion_n_d"]) ** 2)) / 2

    share = patent_objective_forward.collected_share_by_field(objective, semi_diameters, [0.0])

    assert share[0.0] == pytest.approx(ideal, rel=0.01)


def test_collection_falls_with_distance_from_the_axis(objective):
    settings = patent_objective_forward.load_aperture_settings(objective)
    semi_diameters = patent_objective_forward.semi_diameters_for_variant(objective)
    radii = settings["collection_radii_mm"][1:]

    values = list(
        patent_objective_forward.collected_share_by_field(objective, semi_diameters, radii).values()
    )

    assert values[-1] < values[0]
    assert all(later <= earlier + 5e-4 for earlier, later in zip(values, values[1:], strict=False))


def test_collection_is_converged_in_the_number_of_rings(objective):
    settings = patent_objective_forward.load_aperture_settings(objective)
    radius = settings["field_radius_mm"]
    semi_diameters = patent_objective_forward.semi_diameters_for_variant(objective)

    def share(rings):
        return patent_objective_forward.collected_share_by_field(
            objective, semi_diameters, [radius], rings=rings
        )[radius]

    assert share(100) == pytest.approx(share(400), rel=0.01)


def glass_names(path):
    lines = path.read_text().splitlines()
    return {line.split()[1] for line in lines if line.startswith("  GLAS ")}


def test_zmx_files_have_the_expected_glasses(objective):
    catalogue = objective.directory / objective.spec["zmx"]["catalogue"]["file"]
    model = objective.directory / objective.spec["zmx"]["model_glass"]["file"]

    names = glass_names(catalogue)
    model_names = glass_names(model)

    assert model_names == {"___BLANK"}
    if patent_objective.stated_design(objective)["immersion_n_d"] != 1.0:
        assert "___BLANK" in names  # the water
    else:
        assert "___BLANK" not in names  # a dry objective has no model glass in its catalogue file
    assert len(names - {"___BLANK"}) >= 5
    notes = patent_objective_user_part.import_zmx(catalogue).notes
    assert not [n for n in notes if "not found" in n or "unknown" in n.lower()]


def test_the_committed_part_is_what_the_zmx_gives(objective):
    part = user_parts.load_part(
        patent_objective_user_part.user_part_folder(objective)
        / f"{patent_objective_user_part.user_part_name(objective)}.raycrafter-part"
    )
    fresh = patent_objective_user_part.make_user_part(objective)

    from raycrafter.core.project_file import element_to_dict

    def as_saved(elements):
        return [element_to_dict(element, on_bench=False) for element in elements]

    assert as_saved(fresh.elements) == as_saved(part.elements)
    kinds = [type(element).__name__ for element in part.elements]
    assert kinds.count("PlacedLens") == EXPECTED[objective.directory.name][5]
    assert kinds[-1] == "PlacedAperture"
    assert part.elements[-1].diameter_mm == pytest.approx(EXPECTED[objective.directory.name][4])


def test_part_surface_apertures_are_the_derived_ones(objective):
    part = user_parts.load_part(
        patent_objective_user_part.user_part_folder(objective)
        / f"{patent_objective_user_part.user_part_name(objective)}.raycrafter-part"
    )
    semi_diameters = patent_objective_forward.load_derived_semi_diameters(objective)
    labels = [
        label
        for label in patent_objective_forward.surface_labels(objective)[:-1]
        if label.isdigit()
    ]
    in_part = [
        radius
        for element in part.elements
        if hasattr(element, "surface_semi_apertures_mm")
        for radius in element.surface_semi_apertures_mm()
    ]

    assert len(in_part) == len(labels)
    for label, radius in zip(labels, in_part, strict=True):
        assert radius == pytest.approx(semi_diameters[label], abs=1e-6), label


def test_effective_focal_length_of_the_part_is_the_patents(objective):
    state = patent_objective_checks.design_with_part(objective)
    stated = patent_objective.stated_design(objective)

    efl = patent_objective_checks.effective_focal_length_mm(state)

    assert efl == pytest.approx(stated["focal_length_mm"], rel=2e-3)


def test_raycrafter_collects_what_the_forward_trace_does(objective):
    results = json.loads(patent_objective_checks.results_file(objective).read_text())

    for row in results["collection_vs_forward"].values():
        assert row["RayCrafter compute_collection"] == pytest.approx(
            row["forward trace, averaged over the field disc"], rel=0.01
        )


def test_committed_results_are_consistent_with_the_closure_check(objective):
    results = json.loads(patent_objective_checks.results_file(objective).read_text())
    stated = patent_objective.stated_design(objective)

    assert results["efl_mm"]["model-glass .zmx, d line"] == pytest.approx(
        stated["focal_length_mm"], rel=5e-4
    )
    na = stated["numerical_aperture"]
    assert (
        results["wavefront_520nm"][f"NA {na:g} (patent) pupil"]["rms at best focus (waves)"]
        < patent_objective.DIFFRACTION_LIMIT_RMS_WAVES
    )


def test_readme_collection_tables_are_the_generated_ones(objective):
    results = json.loads(patent_objective_checks.results_file(objective).read_text())
    readme = (objective.directory / "README.md").read_text()

    tables = patent_objective_checks.collection_tables_markdown(results)

    for line in tables.splitlines():
        if line.startswith("|"):
            assert line in readme, line


# ---------------------------------------------------------------------------------------------
# The Olympus 20x keeps working through the generic API


def test_the_generic_api_gives_the_20x_values_of_the_facade():
    objective = patent_objective.load_objective("olympus_xlumplfln20xw")

    for embodiment in olympus_patent.EMBODIMENTS:
        generic = patent_objective.load_patent_table(objective, embodiment)
        assert generic == olympus_patent.load_patent_table(embodiment)
        assert patent_objective.patent_conditions(
            objective, embodiment
        ) == olympus_patent.patent_conditions(embodiment)
        assert patent_objective.paraxial_focal_length_mm(
            generic
        ) == olympus_patent.paraxial_focal_length_mm(generic)


def test_the_20x_conditions_list_agrees_with_its_legacy_keys():
    objective = patent_objective.load_objective("olympus_xlumplfln20xw")
    for embodiment in olympus_patent.EMBODIMENTS:
        stated = patent_objective.stated_design(objective, embodiment)
        by_id = {c["id"]: c for c in stated["conditions"]}

        assert by_id["1"]["stated"] == stated["condition_1_total_length_over_focal_length"]
        assert by_id["6"]["stated"] == stated["condition_6_rn_over_rp"]
        assert by_id["7"]["stated"] == stated["condition_7_f_over_f_g2a"]
        assert by_id["8"]["stated"] == stated["condition_8_f_over_f_g2c"]


# ---------------------------------------------------------------------------------------------
# The dry Olympus 10x (US 7,158,310) and its cover glass


@pytest.fixture(scope="module")
def dry_objective():
    return patent_objective.load_objective("olympus_uplsapo10x")


def test_dry_objective_is_in_air_with_the_patents_cover_glass(dry_objective):
    stated = patent_objective.stated_design(dry_objective)

    assert stated["immersion_n_d"] == 1.0
    assert patent_objective.immersion_material(stated) == "air"
    assert patent_objective.cover_glass(stated) == {
        "thickness_mm": 0.17,
        "n_d": 1.521,
        "abbe_v_d": 56.02,
    }
    assert patent_objective.front_medium_name(stated) == "air"
    # A water objective has no cover glass.
    water = patent_objective.stated_design(patent_objective.load_objective("olympus_lumplfln40xw"))
    assert patent_objective.cover_glass(water) is None
    assert patent_objective.front_medium_name(water) == "water"


def test_stated_wd_is_the_air_gap_in_front_of_the_cover_glass_not_to_the_object(dry_objective):
    """Embodiment 4's paraxial object distance in air is 3.9117 mm. The stated WD of 3.8 mm is
    that less the glass's thickness / n (0.1119 mm): the object is at the glass's back face."""
    stated = patent_objective.stated_design(dry_objective)
    surfaces = patent_objective.load_patent_table(dry_objective)

    in_air = patent_objective.paraxial_working_distance_mm(surfaces, 1.0)
    stated_convention = patent_objective.stated_working_distance_paraxial_mm(surfaces, stated)

    assert in_air == pytest.approx(3.9117, abs=1e-4)
    assert in_air - stated_convention == pytest.approx(0.17 / 1.521, abs=1e-9)
    assert stated_convention == pytest.approx(3.8, abs=1e-3)
    assert patent_objective.effective_working_distance_mm(stated) == pytest.approx(in_air, abs=1e-3)


def test_the_cover_glass_is_what_makes_the_design_tight(dry_objective):
    """With the glass the on-axis RMS wavefront error at best focus is 0.003 waves at 520 nm;
    leave it out of the same prescription and the best RMS is ten times worse (and the focus is
    0.11 mm further out)."""
    with_glass = patent_objective.best_focus(dry_objective, 4, 0.52, "model")

    stated = patent_objective.stated_design(dry_objective)
    without_glass = {key: value for key, value in stated.items() if key != "cover_glass"}
    original = patent_objective.stated_design
    patent_objective.stated_design = lambda objective, design=None: without_glass
    try:
        # best_focus searches only 0.05 mm either side of the stated WD: widen it.
        def rms_at(working_distance_mm):
            optic = patent_objective.build_reversed_objective(
                dry_objective, 4, "model", (0.52,), working_distance_mm=working_distance_mm
            )
            return patent_objective.on_axis_rms_wavefront_error_waves(optic, 0.52)

        found = minimize_scalar(
            rms_at, bounds=(3.7, 4.0), method="bounded", options={"xatol": 1e-5}
        )
        bare = (float(found.x), float(found.fun))
    finally:
        patent_objective.stated_design = original

    assert with_glass[0] == pytest.approx(3.8, abs=2e-3)
    assert with_glass[1] < 0.005
    assert bare[0] == pytest.approx(3.909, abs=3e-3)
    assert bare[1] > 5 * with_glass[1]


def test_forward_model_has_the_cover_glass_as_two_plane_rows_and_the_file_does_not(dry_objective):
    with_glass = patent_objective_forward.forward_rows(dry_objective)
    bare = patent_objective_forward.forward_rows(dry_objective, with_cover_glass=False)

    assert [row.label for row in with_glass[:3]] == ["cover_back", "cover_front", "1"]
    assert with_glass[0].thickness_mm == 0.17 and with_glass[0].material == (1.521, 56.02)
    assert with_glass[1].material is None
    assert [row.label for row in bare][:1] == ["1"]
    optic = patent_objective_forward.build_forward_objective(dry_objective)
    thicknesses = [float(surface.thickness) for surface in optic.surfaces.surfaces[:4]]
    assert thicknesses[:3] == pytest.approx([0.0, 0.17, 3.8])  # object touches the glass
    assert float(
        patent_objective_forward.build_forward_objective(dry_objective, with_cover_glass=False)
        .surfaces.surfaces[0]
        .thickness
    ) == pytest.approx(3.8)


def test_the_cover_glass_has_no_aperture_row_of_ours(dry_objective):
    derived = patent_objective_forward.load_derived_semi_diameters(dry_objective)

    assert set(derived) == {str(number) for number in range(1, 16)}


def test_dry_zmx_has_its_object_in_air_at_the_stated_wd_and_no_cover_glass(dry_objective):
    for role in ("catalogue", "model_glass"):
        lines = (dry_objective.directory / dry_objective.spec["zmx"][role]["file"]).read_text()
        surface_zero = lines.split("SURF 1\n")[0].split("SURF 0\n")[1]

        assert "GLAS" not in surface_zero  # air
        assert "DISZ 3.79999999999999" in surface_zero or "DISZ 3.8" in surface_zero


def test_the_part_in_a_design_has_the_cover_glass_as_a_window_in_front(dry_objective):
    state = patent_objective_checks.design_with_part(dry_objective)
    window = state.elements[0]

    assert window.window is not None
    assert window.window.thickness_mm == 0.17
    assert window.window.material == "MODEL nd=1.521 Vd=56.02"
    assert state.elements[1].z - window.back_z == pytest.approx(3.8)
    assert state.source_z == pytest.approx(window.z, abs=1e-5)  # on the glass's front face
    assert state.source_z <= window.z  # RayCrafter's collection needs it in front


def test_new_condition_kinds_abbe_and_absolute_group_ratio(dry_objective):
    stated = patent_objective.stated_design(dry_objective)
    surfaces = patent_objective.load_patent_table(dry_objective)

    by_id = {c["id"]: c for c in stated["conditions"]}

    assert patent_objective.condition_value(by_id["2"], surfaces, stated) == 81.54
    assert patent_objective.condition_value(by_id["5"], surfaces, stated) == pytest.approx(
        2.14, abs=0.005
    )  # the printed f(L2) = -38.52 over f = 18, as an absolute value
