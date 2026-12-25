"""Build the Z3 end-to-end scene in OpticStudio's non-sequential editor, entirely by script.

The sample is Z1's (``scatter_scene``: the same helpers, checks and read-backs): the scattering
tissue cube with absorbing sides and bottom, the 0.1 mm N-BK7 coverslip, and water, now up to the
objective's front face (its thickness is the water gap at this depth). Behind it, every lens of
``geometry.json`` is a Standard Lens with a model glass of RayCrafter's index at 520 nm (read back
with ``GetIndex``), and an absorbing Detector Rectangle lies on the image plane. Nothing stops a ray
inside the objective or the collection path: the clear apertures are applied afterwards to each ray's
path (``z3_sequence``), so the scene needs no aperture objects.

The water's sides and top are absorbing (RayCrafter loses light that misses the objective's front
face; in Zemax it would otherwise be totally reflected at the water's top and go back into the
tissue). The objective's front face is coincident with the water's top inside its clear radius;
the later object in the editor (the lens) governs a shared face (Z0's fourth run saw this for the
tissue and the coverslip), so light enters the lens there. If it did not, no light would reach the
OFA and the run fails saying so.

**The round and the square photocathode.** For the round one the detector is one wide plane and the
Ø5 (or Ø21) opening is applied to the ray paths. For the square one (#111, ``--cathode square``)
the detector on the image plane is the 5 x 5 mm square itself (2.5 mm half-widths, sides along x
and y, as RayCrafter's), and the wide plane lies ``BACKSTOP_GAP_MM`` behind it, absorbing, so that
no ray leaves the scene. The opening is applied to the paths too, and the two are compared ray by
ray (``z3_sequence.square_detector_check``). Zemax ran this scene on 2026-12-25
(set ``full_square``: Optimised at 0 and 1000 µm); ``z3_square_from_disc`` applies the square to the
rays of the round scene, at all 24 points.

Objects: 1 tissue, 2 coverslip, 3 water, 4 source, then the lenses from the front, then the
photocathode, then (square only) the plane behind it. ZOSPy is not imported here (duck-typed, as ``scatter_scene``).

**ASSUMPTIONS** (each is read back or shows in the first run): a Standard Lens's parameter headers
are ``Radius 1, Conic 1, Clear 1, Edge 1, Thickness, Radius 2, Conic 2, Clear 2, Edge 2``; a radius
of 0 is a flat face; the radius sign is the sequential one (positive: centre of curvature towards
+z); the lens's reference point is its front vertex.
"""

from __future__ import annotations

from typing import Any

from phantom_tools.zemax import scatter_layout as z1_layout
from phantom_tools.zemax import scatter_scene as scene
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax.zemax_session import Run

TISSUE, COVERSLIP, WATER, SOURCE = 1, 2, 3, 4
FIRST_LENS = 5
WATER_ABSORBING_FACES = (0, 2)  # sides and top (Back Face); face 1 touches the coverslip
COVERSLIP_INDEX_TOLERANCE = 1e-4


def lens_parameters(lens: dict) -> list[tuple[tuple[str, ...], float, int, str]]:
    """A Standard Lens's parameters from a ``geometry.json`` lens (a flat face has radius 0)."""

    def radius(value: float | None) -> float:
        return 0.0 if value is None else float(value)

    return [
        (("radius1",), radius(lens["radius_1_mm"]), 1, "double"),
        (("conic1",), 0.0, 2, "double"),
        (("clear1",), lens["clear_1_mm"], 3, "double"),
        (("edge1",), lens["edge_mm"], 4, "double"),
        (("thickness",), lens["thickness_mm"], 5, "double"),
        (("radius2",), radius(lens["radius_2_mm"]), 6, "double"),
        (("conic2",), 0.0, 7, "double"),
        (("clear2",), lens["clear_2_mm"], 8, "double"),
        (("edge2",), lens["edge_mm"], 9, "double"),
    ]


def has_square_photocathode(configuration: dict) -> bool:
    """Whether the photocathode has a width and a height instead of a diameter."""
    return "width_mm" in configuration["photocathode"]


def photocathode_object(configuration: dict) -> int:
    """The photocathode's object number: after the sample (4) and the lenses."""
    return FIRST_LENS + len(configuration["lenses"])


def object_count(configuration: dict) -> int:
    """Rows in the editor: up to the photocathode, and the plane behind a square one."""
    return photocathode_object(configuration) + has_square_photocathode(configuration)


def zrd_filter_objects(configuration: dict) -> tuple[int, ...]:
    """The objects a ray that enters the objective must hit: its first two pieces of glass (the
    front face may be recorded on the water, the face behind it on either glass)."""
    return tuple(range(FIRST_LENS, FIRST_LENS + min(2, len(configuration["lenses"]))))


def _absorbing_detector(
    zos: Any,
    run: Run,
    number: int,
    z_mm: float,
    half_widths_mm: tuple[float, float],
    comment: str,
) -> dict[str, Any]:
    """An absorbing one-pixel Detector Rectangle on the axis (half-widths along x and y)."""
    detector = scene.make_row(zos, run.oss, number, "DetectorRectangle")
    scene.place(detector, 0.0, 0.0, z_mm, 0, comment)
    detector.Material = "ABSORB"
    if str(detector.Material).upper() != "ABSORB":
        raise RuntimeError(f"the material of {comment!r} reads back {detector.Material!r}")
    return {
        "object": number,
        "z_mm": z_mm,
        "parameters": scene.set_parameters(
            zos,
            run,
            detector,
            [
                (("xhalfwidth",), half_widths_mm[0], 1, "double"),
                (("yhalfwidth",), half_widths_mm[1], 2, "double"),
                (("xpixels", "numberxpixels"), 1, 3, "int"),
                (("ypixels", "numberypixels"), 1, 4, "int"),
            ],
        ),
    }


def build_scene(
    zos: Any,
    run: Run,
    *,
    geometry: dict,
    configuration: dict,
    depth_um: float,
    ray_count: int,
    sampling: str = "Sobol",
    max_segments: int = 100_000,
    top_face: int = 2,
    hg_dll: str | None = None,
    hg_parameter_values: dict[int, float] | None = None,
    hg_index_base: int | None = None,
    absorb_water: bool = True,
) -> dict[str, Any]:
    """Make the whole scene in a new non-sequential system; return what was set and read back.

    ``configuration`` is already moved to this depth (``z3_layout.at_depth``). Raises
    ``RuntimeError`` naming whatever did not take.
    """
    oss = run.oss
    oss.new(saveifneeded=False)
    oss.make_nonsequential()
    description: dict[str, Any] = {
        "system": scene.set_system(zos, run, max_segments, z1_layout.WAVELENGTH_UM),
    }
    lenses = configuration["lenses"]
    scene.clear_to_rows(oss, object_count(configuration))
    half = z1_layout.TISSUE_SIZE_MM / 2.0
    cover = configuration["coverslip_thickness_mm"]
    front_z = lenses[0]["front_z_mm"]
    water_gap = front_z - cover
    if water_gap <= 0:
        raise RuntimeError(f"no water left between the coverslip and the objective ({water_gap})")

    def volume(number: int, length: float, z_front: float, comment: str) -> tuple[Any, dict]:
        row = scene.make_row(zos, oss, number, "RectangularVolume")
        scene.place(row, 0.0, 0.0, z_front, 0, comment)
        return row, scene.set_parameters(
            zos,
            run,
            row,
            [
                (("x1halfwidth",), half, 1, "double"),
                (("y1halfwidth",), half, 2, "double"),
                (("zlength",), length, 3, "double"),
                (("x2halfwidth",), half, 4, "double"),
                (("y2halfwidth",), half, 5, "double"),
            ],
        )

    tissue, tissue_parameters = volume(
        TISSUE, z1_layout.TISSUE_SIZE_MM, -z1_layout.TISSUE_SIZE_MM, "tissue"
    )
    description["tissue"] = {
        "parameters": tissue_parameters,
        "model_glass": scene.set_model_glass(zos, run, tissue, z1_layout.TISSUE_INDEX),
        "scatter": scene.set_hg_scatter(
            zos,
            run,
            tissue,
            layout.SCATTERING_LENGTH_UM / 1000.0,
            z1_layout.ANISOTROPY_G,
            hg_dll,
            hg_parameter_values,
            hg_index_base,
        ),
        "faces": scene.set_tissue_faces(zos, tissue, top_face, oss),
        "top_face": top_face,
    }

    coverslip, coverslip_parameters = volume(COVERSLIP, cover, 0.0, "coverslip")
    coverslip.Material = z1_layout.COVERSLIP_GLASS
    oss.update_status()
    coverslip_index = scene.read_index(oss, COVERSLIP)
    scene.check_index(
        run, "coverslip", coverslip_index, geometry["coverslip_index"], COVERSLIP_INDEX_TOLERANCE
    )
    description["coverslip"] = {
        "parameters": coverslip_parameters,
        "material": str(coverslip.Material),
        "index_at_system_wavelength": coverslip_index,
        "index_expected": geometry["coverslip_index"],
    }

    water, water_parameters = volume(WATER, water_gap, cover, "water (to the objective)")
    description["water"] = {
        "parameters": water_parameters,
        "gap_mm": water_gap,
        "model_glass": scene.set_model_glass(zos, run, water, geometry["water_index"]),
        "absorbing_faces": [],
    }
    if absorb_water:
        for face in WATER_ABSORBING_FACES:
            description["water"]["absorbing_faces"].append(
                scene.set_tissue_faces(zos, water, None, oss, only_face=face)
            )

    source = scene.make_row(zos, oss, SOURCE, "SourceVolumeRectangular")
    source_half = [width / 2.0 for width in z1_layout.SOURCE_FULL_WIDTH_MM]
    depth = depth_um / 1000.0
    scene.place(source, 0.0, 0.0, -(depth + source_half[2]), TISSUE, "isotropic source volume")
    description["source"] = {
        "parameters": scene.set_parameters(
            zos,
            run,
            source,
            [
                (("analysisrays", "numberofanalysisrays"), ray_count, 2, "int"),
                (("layoutrays", "numberoflayoutrays"), 20, 1, "int"),
                (("powerwatts", "power"), z1_layout.SOURCE_POWER_W, 3, "double"),
                (("wavenumber", "wave"), 1, 4, "int"),
                (("xhalfwidth",), source_half[0], 6, "double"),
                (("yhalfwidth",), source_half[1], 7, "double"),
                (("zhalfwidth",), source_half[2], 8, "double"),
            ],
        ),
        "z_centre_mm": -(depth + source_half[2]),
        **scene.set_source(zos, run, source, ray_count, sampling),
    }

    description["lenses"] = []
    for offset, lens in enumerate(lenses):
        number = FIRST_LENS + offset
        row = scene.make_row(zos, oss, number, "StandardLens")
        placed = scene.place(row, 0.0, 0.0, lens["front_z_mm"], 0, lens["label"][:60])
        parameters = scene.set_parameters(zos, run, row, lens_parameters(lens))
        glass = scene.set_model_glass(zos, run, row, lens["index"])
        description["lenses"].append(
            {"object": number, "label": lens["label"], "placed": placed,
             "parameters": parameters, "model_glass": glass}
        )  # fmt: skip

    number = photocathode_object(configuration)
    cathode = configuration["photocathode"]
    wide = (layout.PHOTOCATHODE_HALF_WIDTH_MM, layout.PHOTOCATHODE_HALF_WIDTH_MM)
    square = has_square_photocathode(configuration)
    description["photocathode"] = _absorbing_detector(
        zos,
        run,
        number,
        cathode["z_mm"],
        (cathode["width_mm"] / 2.0, cathode["height_mm"] / 2.0) if square else wide,
        "photocathode (image plane, absorbing)",
    )
    if square:
        description["backstop"] = _absorbing_detector(
            zos,
            run,
            number + 1,
            cathode["z_mm"] + layout.BACKSTOP_GAP_MM,
            wide,
            "plane behind the photocathode (absorbing)",
        )
    oss.update_status()
    return description
