"""The forward Olympus objective (sample to back aperture) and its derived apertures."""

import csv
import math

import numpy as np
import pytest

from phantom_tools import olympus_forward as forward
from phantom_tools import olympus_patent as patent

EMBODIMENT = forward.FORWARD_EMBODIMENT
IMMERSION_INDEX = 1.333


def ideal_share(numerical_aperture: float) -> float:
    """Share of all light an isotropic emitter in water sends into a cone of this NA."""
    return (1 - math.sqrt(1 - (numerical_aperture / IMMERSION_INDEX) ** 2)) / 2


def shares(variant: str, field_radii, **options):
    chosen = forward.variant_settings(variant)
    return forward.collected_share_by_field(
        forward.semi_diameters_for_variant(variant),
        field_radii,
        gauss_stop=chosen["gauss_stop"],
        **options,
    )


def test_forward_rows_follow_the_patent_order():
    """The radii and spacings are the patent's, object side first, with the OBA added."""
    surfaces = patent.load_patent_table(EMBODIMENT)

    plain = forward.forward_rows(EMBODIMENT)
    with_stop = forward.forward_rows(EMBODIMENT, gauss_stop=True)

    patent_rows = [row for row in plain if row.label.isdigit()]
    assert [row.radius_mm for row in patent_rows] == [s["radius_mm"] for s in surfaces]
    assert [row.label for row in plain][-1] == "oba"
    labels = [row.label for row in with_stop]
    # The Gauss stop is in the air gap between patent surfaces 15 and 16.
    assert labels.index("stop") == labels.index("15") + 1
    # The stop splits the gap without changing the total length.
    total_mm = sum(s["spacing_mm"] or 0.0 for s in surfaces)
    assert sum(row.thickness_mm for row in plain) == pytest.approx(total_mm)
    assert sum(row.thickness_mm for row in with_stop) == pytest.approx(total_mm)


def test_forward_focal_length_is_the_reversed_one():
    """Optiland's EFL of the forward model (model glasses, d line) is the paraxial 9.0055 mm."""
    optic = forward.build_forward_objective(
        glasses="model", wavelengths_um=(patent.D_LINE_UM,), semi_diameters_mm=None
    )
    surfaces = patent.load_patent_table(EMBODIMENT)

    focal_length_mm = float(optic.paraxial.f2())

    assert focal_length_mm == pytest.approx(patent.paraxial_focal_length_mm(surfaces), abs=2e-3)
    assert focal_length_mm == pytest.approx(9.0055, abs=2e-3)


def test_object_cone_is_not_biased_towards_its_edge():
    """Rays sit at the middle of equal-solid-angle bands: the mean cosine is exactly the
    middle of the cone, with 40 rings as with 400 (the first version put each ring at its
    band's outer edge)."""
    optic = forward.build_forward_objective(EMBODIMENT)
    cosine_limit = math.sqrt(1 - (0.94 / IMMERSION_INDEX) ** 2)

    for rings in (40, 400):
        rays = forward.object_cone(optic, 0.0, 0.94, IMMERSION_INDEX, rings)
        assert float(np.mean(np.asarray(rays.N))) == pytest.approx((1 + cosine_limit) / 2, abs=1e-9)


def test_gauss_stop_passes_the_axial_cone_of_na_094_and_no_more():
    """On axis, a ray just inside NA 0.94 passes the Gauss stop, and one just outside does not."""
    stated = patent.load_stated_values()["embodiments"][str(EMBODIMENT)]
    optic = forward.build_forward_objective(EMBODIMENT, gauss_stop=True)
    labels = forward.surface_labels(EMBODIMENT, gauss_stop=True)
    stop_only = {"stop": forward.stop_radius_mm(EMBODIMENT)}
    sine_limit = stated["numerical_aperture"] / stated["immersion_n_d"]

    def passes(factor):
        rays = forward.launch_rays(optic, 0.0, [factor * sine_limit], [0.3], 0.52)
        return forward.passing(forward.ray_radii_at_surfaces(optic, rays), stop_only, labels)[0]

    assert passes(0.999)
    assert not passes(1.002)


def test_derived_csv_is_what_the_json_gives():
    """Editing ``apertures.json`` without re-deriving the CSV would be caught here."""
    derived = {row["surface"]: row["semi_diameter_mm"] for row in forward.derive_semi_diameters()}
    with forward.DERIVED_APERTURES_FILE.open() as file:
        committed = {row["surface"]: float(row["semi_diameter_mm"]) for row in csv.DictReader(file)}

    assert committed.keys() == derived.keys()
    for label, value in derived.items():
        assert committed[label] == pytest.approx(value, abs=1e-4), label


def test_every_glass_piece_and_air_gap_keeps_its_minimum_edge():
    """No lens has less than the minimum edge thickness at its clear semi-diameter."""
    settings = forward.load_aperture_settings()
    semi_diameters = forward.load_derived_semi_diameters()

    for layer in forward.layer_edge_thicknesses(semi_diameters, EMBODIMENT):
        minimum = (
            settings["min_edge_thickness_mm"] if layer["is_glass"] else settings["min_edge_gap_mm"]
        )
        assert layer["edge_mm"] >= minimum - 1e-3, layer


def test_semi_diameters_cover_the_axial_marginal_ray():
    """Each lens surface is at least as wide as the on-axis NA 0.94 ray there."""
    stated = patent.load_stated_values()["embodiments"][str(EMBODIMENT)]
    optic = forward.build_forward_objective(EMBODIMENT)
    semi_diameters = forward.load_derived_semi_diameters()
    marginal_sine = stated["numerical_aperture"] / stated["immersion_n_d"]
    rays = forward.launch_rays(optic, 0.0, [marginal_sine], [0.0], 0.52)

    radii = forward.ray_radii_at_surfaces(optic, rays)[:, 0]

    for label, radius in zip(forward.surface_labels(EMBODIMENT), radii, strict=True):
        if label.isdigit():
            # The front surfaces are the narrowest in the design (edge thickness limit, 0.1 mm of
            # the marginal ray's 2.178 mm): a few micrometres of slack is all they have.
            assert semi_diameters[label] >= radius - 2e-3, label


def test_on_axis_collection_matches_the_cone_of_the_stop():
    """The Gauss-stop variant collects the NA 0.94 cone (a known value); the default variant, whose
    O17.1 mm back aperture sets the NA, collects the NA 0.948 cone the paper calls 0.95."""
    gauss = shares("gauss_stop_na_094", [0.0])[0.0]
    default = shares("oba_17_1", [0.0])[0.0]

    assert gauss == pytest.approx(ideal_share(0.94), rel=0.005)
    assert default == pytest.approx(ideal_share(0.9475), rel=0.005)


def test_a_hard_back_aperture_of_two_f_na_cuts_under_one_per_cent_on_axis():
    """The marginal rays reach 8.47 mm at the rear vertex, a hair past F NA = 8.46 mm: an O16.93 mm
    aperture there loses 0.5 % on axis. (With the first version's biased sampling this looked
    like 4 %.)"""
    share = shares("oba_16_93", [0.0])[0.0]

    assert 0.99 < share / ideal_share(0.94) < 1.0


def test_collection_falls_with_distance_from_the_axis():
    values = list(shares("oba_17_1", [0.0, 0.1, 0.33, 0.66, 1.0]).values())

    assert all(later < earlier for earlier, later in zip(values, values[1:], strict=False))


def test_off_axis_collection_is_the_same_with_or_without_the_gauss_stop():
    """The Gauss stop only caps the on-axis NA; 0.33 mm off axis the two agree."""
    with_stop = shares("gauss_stop_na_094", [0.33, 0.66])
    without = shares("oba_17_1", [0.33, 0.66])

    for radius in with_stop:
        assert with_stop[radius] == pytest.approx(without[radius], rel=0.005)


def test_the_edge_rule_not_the_margin_sets_the_lens_apertures():
    """Making every lens as wide as the edge rule allows changes nothing: the fall-off is the
    patent's geometry, not the field radius or margin chosen."""
    default = forward.semi_diameters_for_variant()
    widest = {**default, **forward.edge_limited_semi_diameters(as_wide_as_allowed=True)}

    for radius in (0.33, 0.66):
        assert forward.collected_share_by_field(widest, [radius])[radius] == pytest.approx(
            forward.collected_share_by_field(default, [radius])[radius], rel=0.005
        )


def test_collection_is_converged_in_the_number_of_rings():
    coarse = shares("oba_17_1", [0.66], rings=100)[0.66]
    fine = shares("oba_17_1", [0.66], rings=400)[0.66]

    assert coarse == pytest.approx(fine, rel=0.003)


def test_sag_of_a_sphere_matches_a_known_value():
    """A sphere of radius 10 mm sags 10 - sqrt(75) = 1.3397 mm at 5 mm; a plane does not sag."""
    assert forward.sag_mm(10.0, 5.0) == pytest.approx(10.0 - math.sqrt(75.0))
    assert forward.sag_mm(-10.0, 5.0) == pytest.approx(-(10.0 - math.sqrt(75.0)))
    assert forward.sag_mm(math.inf, 5.0) == 0.0
    assert np.isnan(forward.sag_mm(2.0, 3.0))
