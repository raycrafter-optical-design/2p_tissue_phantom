"""Fig. 5b from Z3's rays (issue #100), on hand-made rays and paths (no Zemax, no Monte Carlo)."""

import json
import math

import numpy as np
import pytest

from phantom_tools.zemax import z3_fig5b, z3_fig5b_report, z3_sequence
from phantom_tools.zemax import z3_fig5b_paths as paths
from phantom_tools.zemax.z3_sequence import Surface

OBA_Z_MM = 10.0
# A flat plate (one element, Ø4) and the OBA's plane (Ø6) 7 mm behind it
SURFACES = [
    {"kind": "face", "z_mm": 1.0, "radius_mm": None, "semi_aperture_mm": 2.0, "element": "plate"},
    {"kind": "face", "z_mm": 3.0, "radius_mm": None, "semi_aperture_mm": 2.0, "element": "plate"},
    {"kind": "plane", "z_mm": OBA_Z_MM, "radius_mm": None, "semi_aperture_mm": 3.0,
     "element": "OBA"},
]  # fmt: skip
PLATE, DETECTOR, NOTHING = 5, 6, 0
TERMINATED, BULK_SCATTERED, TRANSMITTED = 1, 16, 4


def segments_of(rays: dict[int, list[tuple]]) -> dict[str, np.ndarray]:
    """``segments.npz`` columns from each ray's points: (x, y, z, object, flags) per segment end,
    after a first entry that is the ray's start."""
    rows = []
    for number, points in rays.items():
        for before, after in zip(points[:-1], points[1:], strict=True):
            run = np.subtract(after[:3], before[:3])
            rows.append((number, *after, *(run / np.linalg.norm(run)), 2e-6))
    names = ("ray_number", "x", "y", "z", "hit_object", "flags", "L", "M", "N", "intensity")
    columns = {name: np.array(column) for name, column in zip(names, zip(*rows), strict=True)}
    for name in ("ray_number", "hit_object", "flags"):
        columns[name] = columns[name].astype(int)
    return columns


START = (0.0, 0.0, -1.0)
RAYS = {
    # 1: scattered once in the tissue, then straight up the axis through everything
    1: [START, (0, 0, -0.5, NOTHING, BULK_SCATTERED), (0, 0, 1, PLATE, TRANSMITTED),
        (0, 0, 3, PLATE, TRANSMITTED), (0, 0, 20, DETECTOR, TERMINATED)],
    # 2: into the plate, out through its side, and still through the OBA's circle (x = 2.5)
    2: [START, (0, 0, 1, PLATE, TRANSMITTED), (2, 0, 2, PLATE, TRANSMITTED),
        (3, 0, 18, DETECTOR, TERMINATED)],
    # 3: the same way out, but wide: it crosses the OBA's plane at x = 10
    3: [START, (0, 0, 1, PLATE, TRANSMITTED), (2, 0, 2, PLATE, TRANSMITTED),
        (18, 0, 18, DETECTOR, TERMINATED)],
    # 4: leaves the scene upwards from below the plane; its nominal end is short of the plane,
    # which it would cross at x = 2 + 8 * 4 = 34
    4: [START, (0, 0, 1, PLATE, TRANSMITTED), (2, 0, 2, PLATE, TRANSMITTED),
        (6, 0, 3, NOTHING, TERMINATED)],
    # 5: leaves the scene downwards: never crosses
    5: [START, (0, 0, 1, PLATE, TRANSMITTED), (2, 0, 2, PLATE, TRANSMITTED),
        (6, 0, 1, NOTHING, TERMINATED)],
}  # fmt: skip


def test_the_sequential_and_all_rays_split():
    """Only the ray that met both faces in order is sequential; the one that came out of the
    plate's side is in the OBA's circle all the same."""
    segments = segments_of(RAYS)
    crossings = z3_fig5b.plane_crossings(segments, OBA_Z_MM)
    assert crossings.ray_number.tolist() == [1, 2, 3, 4]
    assert crossings.x_mm == pytest.approx([0.0, 2.5, 10.0, 34.0])
    assert crossings.left_scene.tolist() == [False, False, False, True]

    found = z3_sequence.follow_all(
        segments["ray_number"], segments, [Surface.from_dict(surface) for surface in SURFACES]
    )
    assert found.progress.tolist() == [3, 1, 1, 1, 1]
    progress = found.progress[np.searchsorted(found.ray_index, crossings.ray_number)]
    chosen = z3_fig5b.populations(crossings, progress > 2, oba_radius_mm=3.0, lens_radius_mm=12.0)
    rays = {name: crossings.ray_number[rows].tolist() for name, rows in chosen.items()}
    assert rays == {
        z3_fig5b.SEQUENTIAL: [1],
        z3_fig5b.IN_OBA: [1, 2],
        z3_fig5b.IN_LARGEST_LENS: [1, 2, 3],
        z3_fig5b.ANYWHERE: [1, 2, 3, 4],
    }


def test_only_the_first_crossing_of_a_ray_counts():
    up_down_up = {1: [START, (0, 0, 1, PLATE, TRANSMITTED), (0, 0, 12, PLATE, TRANSMITTED),
                      (1, 0, 8, PLATE, TRANSMITTED), (2, 0, 20, DETECTOR, TERMINATED)]}  # fmt: skip
    crossings = z3_fig5b.plane_crossings(segments_of(up_down_up), OBA_Z_MM)
    assert crossings.x_mm == pytest.approx([0.0])


def test_a_ray_that_ends_in_the_tissue_does_not_cross():
    """Down through the plate and scattered upwards in the tissue: only a terminated segment can
    leave the scene, so its upward scatter point is no crossing."""
    back_down = {1: [START, (0, 0, 1, PLATE, TRANSMITTED), (0, 0, -2, NOTHING, BULK_SCATTERED),
                     (0.1, 0, -1.5, NOTHING, BULK_SCATTERED)]}  # fmt: skip
    segments = segments_of(back_down)
    assert segments["N"][-1] > 0
    assert z3_fig5b.plane_crossings(segments, OBA_Z_MM).ray_number.size == 0


# Three flat lenses A, B, C, one element each: clear radius 2, but A's back face only 1, so it has
# a flat annulus from 1 to 2 there (surface 1)
LENSES = [
    {"element": name, "front_z_mm": z, "thickness_mm": 1.0, "radius_1_mm": None,
     "radius_2_mm": None, "clear_1_mm": 2.0, "clear_2_mm": clear, "edge_mm": 2.0}
    for name, z, clear in (("A", 1.0, 1.0), ("B", 3.0, 2.0), ("C", 5.0, 2.0))
]  # fmt: skip
LENS_SURFACES = [
    {"kind": "face", "element": lens["element"], "z_mm": lens["front_z_mm"] + depth}
    for lens in LENSES
    for depth in (0.0, 1.0)
]
A, B, C, END = 5, 6, 7, 8


def _up(x: float, start_z: float = 1.0) -> list[tuple]:
    """Straight up at x through every face from ``start_z`` on, then to the end."""
    faces = [(z, lens) for lens, z0 in ((A, 1), (B, 3), (C, 5)) for z in (z0, z0 + 1)]
    points = [(x, 0, z, lens, TRANSMITTED) for z, lens in faces if z >= start_z]
    return [*points, (x, 0, 20, END, TERMINATED)]


LENS_RAYS = {
    1: [START, *_up(0.5)],  # the imaging path
    2: [START, *_up(1.5)],  # through A's flat annulus
    # reflected at A's cylinder, then through A's clear part and on
    3: [START, (1.0, 0, 1, A, TRANSMITTED), (2, 0, 1.4, A, TRANSMITTED), (0.8, 0, 2, A, TRANSMITTED),
        *_up(0.8, 3)],
    # out through A's cylinder and on beside the others
    4: [START, (1.0, 0, 1, A, TRANSMITTED), (2, 0, 1.4, A, TRANSMITTED), (4, 0, 20, END, TERMINATED)],
    # from A straight to C, past B without touching it
    5: [START, (0.5, 0, 1, A, TRANSMITTED), (0.5, 0, 2, A, TRANSMITTED), *_up(1.9, 5)],
    # reflected down at B's back and up again at B's front: only clear faces
    6: [START, (0.5, 0, 1, A, TRANSMITTED), (0.5, 0, 2, A, TRANSMITTED), (0.5, 0, 3, B, TRANSMITTED),
        (0.5, 0, 4, B, TRANSMITTED), (0.6, 0, 3, B, TRANSMITTED), *_up(0.7, 4)],
    # A's annulus and, later, C's cylinder: the first counts
    7: [START, *_up(1.5)[:5], (2, 0, 5.5, C, TRANSMITTED), (1.8, 0, 6, C, TRANSMITTED),
        (1.8, 0, 20, END, TERMINATED)],
    # past C without touching it
    8: [START, *_up(0.5)[:4], (4, 0, 20, END, TERMINATED)],
}  # fmt: skip


def _lens_events():
    segments = segments_of(LENS_RAYS)
    crossings = z3_fig5b.plane_crossings(segments, OBA_Z_MM)
    assert crossings.ray_number.tolist() == list(LENS_RAYS)
    events = paths.classify(
        segments, crossings.ray_number, crossings.segment_row, LENSES, LENS_SURFACES, A
    )
    return crossings, events


def test_the_first_event_off_the_imaging_path():
    _crossings, events = _lens_events()
    assert events.first.tolist() == [
        "other", "annulus", "edge", "beside", "beside", "other", "annulus", "beside",
    ]  # fmt: skip
    assert events.first_surface.tolist() == [-1, 1, -1, -1, -1, -1, 1, -1]
    assert events.ever_annulus.tolist() == [False, True, False, False, False, False, True, False]
    assert events.ever_cylinder.tolist() == [False, False, True, True, False, False, True, False]
    assert events.ever_beside.tolist() == [False, False, False, True, True, False, False, True]
    assert events.annulus_passed[1].tolist() == events.ever_annulus.tolist()
    assert paths.surface_label(1, LENS_SURFACES) == "A face 2 of 2"


def test_a_hit_on_no_part_of_a_lens_is_refused():
    off_the_glass = {1: [START, (0.5, 0, 1.3, A, TRANSMITTED), (0.5, 0, 20, END, TERMINATED)]}
    segments = segments_of(off_the_glass)
    crossings = z3_fig5b.plane_crossings(segments, OBA_Z_MM)
    with pytest.raises(RuntimeError, match="on no face or rim"):
        paths.classify(
            segments, crossings.ray_number, crossings.segment_row, LENSES, LENS_SURFACES, A
        )


def test_rim_variants_and_shares():
    crossings, events = _lens_events()
    sequential = crossings.ray_number == 1
    everything = np.ones(8, dtype=bool)
    kept = z3_fig5b.rim_variants(events, sequential, everything)
    rays = {name: crossings.ray_number[rows].tolist() for name, rows in kept.items()}
    assert list(rays) == list(z3_fig5b.RIM_VARIANTS)
    assert rays["not_beside"] == [1, 2, 3, 6, 7]
    assert rays["not_l8_rear"] == rays["everything"]  # no such surface here
    assert rays["no_annuli"] == [1, 3, 4, 5, 6, 8]
    assert rays["no_rims"] == [1, 5, 6, 8]
    assert rays["imaging_path"] == [1]

    found = z3_fig5b.first_event_shares(events, ~sequential, crossings.power_w, LENS_SURFACES)
    assert found["share_by_first_event"] == pytest.approx(
        {"annulus": 2 / 7, "edge": 1 / 7, "beside": 3 / 7, "other": 1 / 7}
    )
    assert found["annulus_share_by_face"] == pytest.approx({"A face 2 of 2": 2 / 7})


def test_radial_cumulative_of_hand_made_rays():
    """Four rays, one twice as strong, at known radii one plane further on."""
    slope = 0.1
    direction_z = 1 / math.sqrt(1 + slope**2)
    crossings = z3_fig5b.Crossings(
        ray_number=np.arange(4),
        x_mm=np.array([0.0, 0.0, 3.0, -3.0]),
        y_mm=np.array([0.0, 4.0, 0.0, 0.0]),
        L=np.array([0.0, 0.0, slope * direction_z, slope * direction_z]),
        M=np.zeros(4),
        N=np.array([1.0, 1.0, direction_z, direction_z]),
        power_w=np.array([1.0, 1.0, 2.0, 1.0]),
        left_scene=np.zeros(4, dtype=bool),
        segment_row=np.arange(4),
    )
    radius = crossings.radius_after_mm(20.0)  # the slope adds +2 mm in x
    assert radius == pytest.approx([0.0, 4.0, 5.0, 1.0])
    shares, errors = z3_fig5b.cumulative_shares(
        radius, crossings.power_w, np.array([1.0, 2.0, 8.0, 12.0])
    )
    assert shares == pytest.approx([0.2, 0.4, 0.6, 1.0])  # a ray on the rim is inside
    # by hand for 0.2: sqrt(0.8^2 + 0.2^2 + (2 x 0.2)^2 + 0.2^2) / 5
    assert errors[0] == pytest.approx(math.sqrt(0.64 + 0.04 + 0.16 + 0.04) / 5)
    assert errors[-1] == 0.0


def test_the_error_is_binomial_for_equal_rays():
    radius = np.array([1.0] * 30 + [9.0] * 70)
    shares, errors = z3_fig5b.cumulative_shares(radius, np.full(100, 2e-6), np.array([4.0]))
    assert shares[0] == pytest.approx(0.3)
    assert errors[0] == pytest.approx(math.sqrt(0.3 * 0.7 / 100))


def test_agreement_uses_the_z3_tolerance():
    raycrafter = {"share_of_oba": [0.50, 0.90], "se": [0.001, 0.001], "rays_at_oba": 10**6}
    zemax = {"share_of_oba": [0.504, 0.90], "se": [0.0005, 0.0005]}
    diameters = np.array([17.1, 38.0])
    found = z3_fig5b.agreement(zemax, raycrafter, diameters)
    assert found["verdict"] == "PASS"  # 0.4 points: inside the 0.5 point floor
    assert found["worst_difference_points"] == pytest.approx(-0.4)
    assert found["worst_at_diameter_mm"] == 17.1
    zemax["share_of_oba"][0] = 0.51
    assert z3_fig5b.agreement(zemax, raycrafter, diameters)["verdict"] == "FAIL"


def test_the_two_readings_of_theta_f():
    oba_radius, distance = z3_fig5b.fig_5b_definition()
    assert z3_fig5b.diameter_mm(0.0, oba_radius, distance) == pytest.approx(17.1)
    assert z3_fig5b.diameter_mm(10.14, oba_radius, distance) == pytest.approx(38.0, abs=0.02)
    # from the axis, the Ø38 aperture would be at 18.0 degrees
    assert z3_fig5b.diameter_mm(18.0, 0.0, distance) == pytest.approx(38.0, abs=0.03)
    assert z3_fig5b.gains(0.8, 1.0) == pytest.approx({"points": 20.0, "relative_percent": 25.0})


def test_text_check_finds_the_angle_that_gives_the_text_s_gain():
    reading = {
        "l_s_nominal_um": 100,
        "depth_um": 1000,
        "theta_f_deg": [0.0, 2.0, 10.0, 18.0],
        "paper_digitised": [60.0, 80.0, 90.0, 91.0],
        "raycrafter_23_to_38": z3_fig5b.gains(0.75, 0.90),
        "digitised_23_to_38": z3_fig5b.gains(0.80, 0.90),
    }
    (row,) = z3_fig5b.text_check([reading])
    assert row["text_percent"] == 20.0
    assert row["raycrafter"]["relative_percent"] == pytest.approx(20.0)
    assert row["angle_if_relative_deg"] == pytest.approx(1.5)  # 90 / 1.2 = 75
    assert row["angle_if_points_deg"] == pytest.approx(1.0)  # 90 - 20 = 70
    assert row["oba_diameter_if_relative_mm"] == pytest.approx(
        23.0 - 2 * 58.45 * math.tan(math.radians(1.5))
    )
    reading["paper_digitised"] = [78.0, 80.0, 90.0, 91.0]  # never as low as the text needs
    (row,) = z3_fig5b.text_check([reading])
    assert row["angle_if_relative_deg"] is None and row["angle_if_points_deg"] is None
    # at depth the text has no number for l_s 75
    assert z3_fig5b.text_check([{**reading, "l_s_nominal_um": 75}]) == []


def test_missing_ray_files_stop_with_a_message(tmp_path):
    with pytest.raises(SystemExit, match="segments.npz are not in git"):
        z3_fig5b.main([str(tmp_path), "--output", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()


def test_reference_output_is_never_written_to(tmp_path):
    with pytest.raises(ValueError, match="reference output"):
        z3_fig5b.main([str(tmp_path), "--output", str(tmp_path / "Zemax_reference_output/x")])


def test_the_committed_report_is_that_of_the_committed_results():
    results = json.loads((z3_fig5b.OUTPUT_FOLDER / "fig5b.json").read_text(encoding="utf-8"))
    report = (z3_fig5b.OUTPUT_FOLDER / "fig5b.md").read_text(encoding="utf-8")
    assert report == z3_fig5b_report.markdown(results)
    assert results["t3_text"] == z3_fig5b.text_check(results["t3"])


def test_lengths_table_compares_each_angle_with_the_paper():
    """#111: one row per scattering length, depth, treatment and digitised angle; the criterion
    is met only if every row of a treatment is within tolerance."""
    from phantom_tools.zemax import z3_fig5b_lengths as lengths

    diameters = [17.1, 23.0, 38.0, 55.1]

    def curve(shares):
        return {"share_of_oba": shares, "se": [0.001] * 4, "oba_share_of_emitted": 0.138}

    found = [
        {
            "nominal_l_s_um": 50,
            "l_s_um": 48.95,
            "depth_um": 1000,
            "diameters_mm": diameters,
            "curves": {
                z3_fig5b.IN_OBA: curve([0.40, 0.63, 0.889, 0.931]),
                z3_fig5b.SEQUENTIAL: curve([0.56, 0.73, 0.87, 0.89]),  # the paper's own values
            },
            "paper_digitised": z3_fig5b.paper_curve(1000, 50),
        }
    ]
    rows = lengths.table_rows(found)
    clear = [row for row in rows if row["treatment"] == "clear_rims"]
    assert [row["diameter_mm"] for row in clear] == diameters
    assert clear[2]["paper_percent"] == 87 and clear[2]["difference_points"] == pytest.approx(1.9)
    assert [row["within_tolerance"] for row in clear] == [False, False, True, False]

    summary = lengths.criterion(rows)
    assert not summary["clear_rims"]["meets_criterion"] and summary["clear_rims"]["within"] == 1
    assert summary["imaging_path"]["meets_criterion"]
    assert "digitised" in lengths.markdown(rows)


def test_committed_lengths_table_is_what_the_results_give():
    """The committed lengths.md is built from the committed lengths.json, and no treatment of the
    rims, of the two in the table or of #100's six variants, meets #111's criterion (the file's
    first sentence says so)."""
    from phantom_tools.zemax import z3_fig5b_lengths as lengths

    found = json.loads((lengths.OUTPUT_FOLDER / "lengths.json").read_text(encoding="utf-8"))
    rows = lengths.table_rows(found["lengths"])
    committed = (lengths.OUTPUT_FOLDER / "lengths.md").read_text(encoding="utf-8")
    variants = lengths.variant_counts(found["lengths"])
    assert committed == lengths.markdown(rows, variants)
    # every rim variant of #100, not only the two in the table: none meets the criterion
    assert len(variants) == len(z3_fig5b.RIM_VARIANTS)
    assert all(each["points"] == 18 and each["within"] < 18 for each in variants)
    assert len(rows) == 3 * 2 * 2 * 4
    assert not any(each["meets_criterion"] for each in lengths.criterion(rows).values())
