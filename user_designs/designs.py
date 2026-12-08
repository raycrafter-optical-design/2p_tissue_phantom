"""Build Rob's collection-path designs for the tissue phantom (WP7, issue #35).

The originals are ``paraxial_collection.raycrafter`` and ``cousa_collection.raycrafter`` in
``Claude_collection_path_challenge/ballistic_collection`` (Dropbox, not a git repository). They are
never written: each is copied to ``*_scattering.raycrafter`` (once; an existing copy is never
overwritten unless ``--replace``), and the scattering designs are added to the copy as new named
designs, next to the originals, which the copy keeps unchanged.

What each scattering design adds to its original (the choices are logged in ``log.md``):

- a 0.17 mm N-BK7 coverslip on the tissue (Rob, 2026-12-08), Ø25, its front COVERSLIP_GAP_MM behind
  the source plane, which is the tissue top; the source medium is the tissue (model glass n 1.335 at
  520 nm, as WP5). Both objectives are air objectives, so air stays between coverslip and objective;
- the objective in focus on the tissue top at 520 nm: the direct light from an on-axis point there
  leaves the back aperture collimated (WP5's ``oba_vergence_per_m``). The objective and everything
  behind it move together; the runs refocus it on the emitter at each depth (``focused_on``);
- the Cousa marked as the back aperture (the objective), as issue #25 found it must be;
- the Hamamatsu H7422 (Rob, 2026-12-08: the bore geometry, 22 degrees half-angle at the cathode
  centre, as WP5 and Z3): the fused-silica window and the two Ø7.2 bore stops at WP5's distances
  from the photocathode, and the H7422's Ø5 round photocathode as the detector (``h7422_cathode``).
  Rob's bare 3.5 x 3.5 mm detector is the comparison (``without_h7422``);
- for the paraxial objective, a Ø20 (as supplied) and a Ø12 back-aperture variant (plan WP4.3):
  Ø12 is NA 0.3 by the sine condition, NA 0.287 under the paraxial lens's tangent mapping, and
  Ø20 is NA 0.447 under it.
"""

from __future__ import annotations

import argparse
import json
import shutil
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from raycrafter import Bench
from raycrafter.core.detector import changed_detector
from raycrafter.core.named_designs import NamedDesign, kept_copy
from raycrafter.core.project_file import read_project, save_project
from raycrafter.core.state import OpticalState

from reproduction import zinter_levene_design as wp5

CHALLENGE_FOLDER = Path(
    "/Users/rob/UCL Dropbox/Rob Campbell/work/Projects/2026_RayCrafter/"
    "Claude_collection_path_challenge/ballistic_collection"
)
SEARCH_FILE = Path(__file__).resolve().parent / "results" / "follow_up_search.json"
ORIGINALS = {
    "paraxial": "paraxial_collection.raycrafter",
    "cousa": "cousa_collection.raycrafter",
}

WAVELENGTH_NM = 520.0  # the phantom presets' (Zinter & Levene); Rob's fields are at 555 nm
COVERSLIP_THICKNESS_MM = 0.17
COVERSLIP_DIAMETER_MM = 25.0  # wide enough that its rim stops nothing in practice
COVERSLIP_MATERIAL = "N-BK7"
COVERSLIP_GAP_MM = wp5.COVERSLIP_GAP_MM  # source plane to coverslip front
COVERSLIP_LABEL = "Coverslip (0.17 mm N-BK7)"
# RayCrafter keeps elements at z >= 1 mm: the paraxial design's coverslip goes there, and the
# objective is then moved to focus
PARAXIAL_COVERSLIP_FRONT_MM = 1.0
# The Cousa vendor file: 20.006 mm of air from the coverslip's back face to the box (issue #25)
COUSA_VENDOR_AIR_MM = 20.006
FOCUS_ITERATIONS = 6
FOCUS_TOLERANCE_PER_M = wp5.FOCUS_TOLERANCE_PER_M


@dataclass(frozen=True)
class ScatteringDesign:
    """A named design added to a ``*_scattering.raycrafter`` copy."""

    name: str
    project: str  # "paraxial" or "cousa"
    original: str  # the original named design it is made from
    cube_entrance: str  # the label of the cube's entrance port (for the Fig. 5b-style curves)
    back_aperture_mm: float | None = None  # the paraxial back aperture, if not as supplied
    note: str = ""


PARAXIAL_DESIGNS = (
    ScatteringDesign(
        "S1 DFM2/M, BA Ø20", "paraxial", "1 DFM2/M + AC508-100-A + ACL2520U-A",
        "DFM2/M entrance port (Ø48.3)",
    ),
    ScatteringDesign(
        "S2 DFM32R1/M, BA Ø20", "paraxial", "2 Check: DFM32R1/M instead (clips)",
        "DFM32R1/M entrance port (Ø29.2)",
    ),
    ScatteringDesign(
        "S3 DFM1, BA Ø20", "paraxial", "3 Check: DFM1 instead (clips)",
        "DFM1 entrance port (Ø22.9)",
    ),
    ScatteringDesign(
        "S1 DFM2/M, BA Ø12", "paraxial", "1 DFM2/M + AC508-100-A + ACL2520U-A",
        "DFM2/M entrance port (Ø48.3)", 12.0,
    ),
    ScatteringDesign(
        "S2 DFM32R1/M, BA Ø12", "paraxial", "2 Check: DFM32R1/M instead (clips)",
        "DFM32R1/M entrance port (Ø29.2)", 12.0,
    ),
    ScatteringDesign(
        "S3 DFM1, BA Ø12", "paraxial", "3 Check: DFM1 instead (clips)",
        "DFM1 entrance port (Ø22.9)", 12.0,
    ),
)  # fmt: skip

COUSA_DESIGNS = (
    ScatteringDesign(
        "C1 Cousa, DFM2/M", "cousa", "1 Cousa + DFM2/M + AC508-100-A + ACL2520U-A",
        "DFM2/M entrance port (Ø48.3)",
    ),
    ScatteringDesign(
        "C2 Cousa, DFM32R1/M", "cousa", "2 Cousa check: DFM32R1/M instead (clips)",
        "DFM32R1/M entrance port (Ø29.2)",
    ),
    ScatteringDesign(
        "C3 Cousa, DFM1", "cousa", "3 Cousa check: DFM1 instead (clips)",
        "DFM1 entrance port (Ø22.9)",
    ),
    ScatteringDesign(
        "C4 Cousa, DFM32R1/M + AC508-075-A", "cousa",
        "4 Cousa alt: DFM32R1/M + AC508-075-A (tight)", "DFM32R1/M entrance port (Ø29.2)",
    ),
)  # fmt: skip

DESIGNS = PARAXIAL_DESIGNS + COUSA_DESIGNS
H7422_LABELS = (wp5.WINDOW_LABEL, wp5.BORE_FRONT_LABEL, wp5.BORE_BACK_LABEL)
H7422_CATHODE_MM = 5.0  # the H7422-40's photocathode, round (WP5, Z3)
ROB_DETECTOR_MM = 3.5  # Rob's square detector (task.md)
# NA of each back aperture under the paraxial objective's tangent mapping
# (Ø12 would be NA 0.3 by the sine condition).
BACK_APERTURE_NA = {20.0: "0.447", 12.0: "0.287"}


def original_path(project: str, folder: Path = CHALLENGE_FOLDER) -> Path:
    """The original project file (never written)."""
    return folder / ORIGINALS[project]


def scattering_path(project: str, folder: Path = CHALLENGE_FOLDER) -> Path:
    """The copy the scattering designs are added to."""
    return folder / ORIGINALS[project].replace(".raycrafter", "_scattering.raycrafter")


# ---------------------------------------------------------------- moving and focusing


def element_index(state: OpticalState, label: str) -> int:
    """The index of the one element with this label (or, failing that, part number)."""
    found = [
        index
        for index, element in enumerate(state.elements)
        if label in (element.label, getattr(element, "part_number", None))
    ]
    if len(found) != 1:
        raise ValueError(f"expected one element labelled {label!r}, found {len(found)}")
    return found[0]


def objective_moved(state: OpticalState, towards_sample_mm: float) -> OpticalState:
    """The design with the objective and everything behind it (the image plane too) moved
    towards the sample by ``towards_sample_mm`` (negative: away); the coverslip and the source
    plane stay on the tissue."""
    coverslip = element_index(state, COVERSLIP_LABEL)
    gap_mm = state.elements[coverslip + 1].z - state.elements[coverslip].back_z
    if towards_sample_mm >= gap_mm:
        raise ValueError(
            f"moving the objective {towards_sample_mm:g} mm needs more than {gap_mm:g}"
        )
    elements = [
        element if index <= coverslip else replace(element, z=element.z - towards_sample_mm)
        for index, element in enumerate(state.elements)
    ]
    evaluation_z = None if state.evaluation_z is None else state.evaluation_z - towards_sample_mm
    return replace(
        state,
        elements=elements,
        image_z=state.image_z - towards_sample_mm,
        evaluation_z=evaluation_z,
    )


def in_focus_shift_mm(state: OpticalState) -> float:
    """How far to move the objective towards the sample for the light from an on-axis point on
    the tissue top to leave the back aperture collimated (WP5's ``oba_vergence_per_m`` zero), by
    the secant method."""
    shifts = [0.0, wp5.FOCUS_FIRST_STEP_MM]
    vergences = [wp5.oba_vergence_per_m(objective_moved(state, shift)) for shift in shifts]
    for _ in range(FOCUS_ITERATIONS):
        if abs(vergences[-1]) <= FOCUS_TOLERANCE_PER_M:
            break
        slope = (vergences[-1] - vergences[-2]) / (shifts[-1] - shifts[-2])
        shifts.append(shifts[-1] - vergences[-1] / slope)
        vergences.append(wp5.oba_vergence_per_m(objective_moved(state, shifts[-1])))
    if abs(vergences[-1]) > FOCUS_TOLERANCE_PER_M:
        raise RuntimeError(f"no collimated focus found: vergence {vergences[-1]:g} /m")
    return shifts[-1]


def refocus_mm(depth_um: float, tissue_index: float, above_index: float = 1.0) -> float:
    """How far an objective in a medium of ``above_index`` (air for both of Rob's objectives)
    moves towards the sample to refocus ``depth_um`` deeper: depth x n_above / n_tissue
    (paraxial)."""
    return depth_um / 1000.0 * above_index / tissue_index


def focused_on(state: OpticalState, depth_um: float, tissue_index: float) -> OpticalState:
    """The design (in focus on the tissue top) refocused on an emitter ``depth_um`` deep."""
    return objective_moved(state, refocus_mm(depth_um, tissue_index))


def h7422_cathode(state: OpticalState) -> OpticalState:
    """The design with the H7422's Ø5 round photocathode as its detector (as WP5 and Z3)."""
    return replace(
        state,
        detector=changed_detector(state.detector, "round", diameter_mm=H7422_CATHODE_MM),
    )


def rob_detector(state: OpticalState) -> OpticalState:
    """The design with Rob's bare 3.5 x 3.5 mm square detector."""
    return replace(
        state,
        detector=changed_detector(
            state.detector, "rectangle", width_mm=ROB_DETECTOR_MM, height_mm=ROB_DETECTOR_MM
        ),
    )


def without_h7422(state: OpticalState) -> OpticalState:
    """The design with the H7422 window and bore stops taken out and Rob's bare 3.5 x 3.5 mm
    detector in place of the Ø5 cathode: Rob's design as he drew it (a comparison; with L2 11 mm
    from the detector an H7422 module could not be fitted)."""
    elements = [element for element in state.elements if element.label not in H7422_LABELS]
    if len(elements) != len(state.elements) - len(H7422_LABELS):
        raise ValueError("the design does not hold the H7422 recess")
    return rob_detector(replace(state, elements=elements))


# ---------------------------------------------------------------- building


def _check_z(bench: Bench, index: int, wanted_mm: float, what: str) -> None:
    got = bench.elements[index].front_z_mm
    if abs(got - wanted_mm) > 1e-6:
        raise RuntimeError(f"{what} went to z = {got:.6f} mm, not {wanted_mm:.6f} mm")


def _coverslip_front_mm(bench: Bench, project: str) -> float:
    if project == "paraxial":
        return PARAXIAL_COVERSLIP_FRONT_MM
    box_face = bench.elements[0].front_z_mm
    return box_face - COUSA_VENDOR_AIR_MM - COVERSLIP_THICKNESS_MM


def _add_sample(bench: Bench, project: str) -> None:
    """Coverslip on the tissue, the source plane on the tissue top, the tissue as source medium."""
    front_mm = _coverslip_front_mm(bench, project)
    bench.lock_source_gap(locked=False)
    window = bench.add_window(
        front_z_mm=front_mm,
        diameter_mm=COVERSLIP_DIAMETER_MM,
        thickness_mm=COVERSLIP_THICKNESS_MM,
        material=COVERSLIP_MATERIAL,
    )
    _check_z(bench, window.index, front_mm, "The coverslip")
    bench.set_label(window.index, COVERSLIP_LABEL)
    bench.set_source_z(front_mm - COVERSLIP_GAP_MM)
    bench.set_source_medium(refractive_index=wp5.TISSUE_INDEX_D, abbe_number=wp5.TISSUE_ABBE_D)


def _add_h7422(bench: Bench) -> None:
    """The H7422 window and bore stops in front of the detector, at WP5's distances."""
    cathode_mm = bench.image_z_mm
    recess = wp5.recess_positions(cathode_mm)
    window = bench.add_window(
        front_z_mm=recess["window_front"],
        diameter_mm=wp5.H7422_RECESS["window_diameter_mm"],
        thickness_mm=wp5.H7422_RECESS["window_thickness_mm"],
        material=wp5.H7422_RECESS["window_material"],
    )
    _check_z(bench, window.index, recess["window_front"], wp5.WINDOW_LABEL)
    bench.set_label(window.index, wp5.WINDOW_LABEL)
    for key, label in (("bore_front", wp5.BORE_FRONT_LABEL), ("bore_back", wp5.BORE_BACK_LABEL)):
        stop = bench.add_aperture(
            front_z_mm=recess[key], diameter_mm=wp5.H7422_RECESS["bore_diameter_mm"]
        )
        _check_z(bench, stop.index, recess[key], label)
        bench.set_label(stop.index, label)
    if abs(bench.image_z_mm - cathode_mm) > 1e-9:
        raise RuntimeError("adding the H7422 recess moved the image plane")


def built_state(bench: Bench, design: ScatteringDesign) -> OpticalState:
    """One scattering design, in focus on the tissue top (``bench`` holds its project)."""
    bench.choose_design(design.original)
    _add_sample(bench, design.project)
    if design.project == "cousa":
        bench.set_back_aperture(element_index(bench.state(), "Pacific Optica Cousa"))
    if design.back_aperture_mm is not None:
        marked = [each.index for each in bench.elements if each.is_back_aperture]
        bench.set_aperture(marked[0], design.back_aperture_mm)
    _add_h7422(bench)
    state = bench.state()
    if state.detector is None:
        raise RuntimeError(f"{design.name}: no detector")
    return h7422_cathode(objective_moved(state, in_focus_shift_mm(state)))


def design_note(design: ScatteringDesign, state: OpticalState) -> str:
    """The note kept with a scattering design."""
    coverslip = element_index(state, COVERSLIP_LABEL)
    air_mm = state.elements[coverslip + 1].z - state.elements[coverslip].back_z
    back = (
        f" Back aperture Ø{design.back_aperture_mm:g}"
        f" (NA {BACK_APERTURE_NA[design.back_aperture_mm]} under the paraxial lens's tangent mapping)."
        if design.back_aperture_mm is not None
        else ""
    )
    return (
        f"WP7 scattering version of '{design.original}': 0.17 mm N-BK7 coverslip on the tissue "
        f"(source medium: tissue, n 1.335 at 520 nm), objective in focus on the tissue top at "
        f"520 nm ({air_mm:.3f} mm of air from coverslip to objective), H7422 window and Ø7.2 bore "
        f"stops in front of the H7422's Ø5 round photocathode, which is the detector (22 degrees "
        f"half-angle at the cathode centre; Rob's bare 3.5 x 3.5 mm detector is the comparison).{back} "
        f"{design.note}"
    ).strip()


def write_project(
    project: str,
    designs: tuple[ScatteringDesign, ...],
    folder: Path = CHALLENGE_FOLDER,
    replace_copy: bool = False,
    with_follow_ups: bool = True,
    earlier_searches: dict | None = None,
) -> tuple[Path, dict]:
    """Copy the original once and add the scattering designs (and the follow-ups of
    ``follow_ups``) to the copy; return the copy and the follow-ups' search records."""
    from user_designs import follow_ups  # it builds on this module

    original, copy = original_path(project, folder), scattering_path(project, folder)
    if copy.exists() and not replace_copy:
        raise FileExistsError(f"{copy} exists (use --replace to rebuild it)")
    kept = read_project(original)
    bench = Bench.from_project(str(original))  # read only: the bench is saved to the copy
    named = list(kept.named_designs)
    states = {}
    for design in designs:
        state = built_state(bench, design)
        states[design.name] = state
        named.append(NamedDesign(design.name, design_note(design, state), kept_copy(state)))
    searches = {}
    if with_follow_ups:
        earlier = earlier_searches or {}
        wanted = [each for each in follow_ups.FOLLOW_UPS if each.project == project]
        searched = [each for each in wanted if each.name not in earlier]
        with ProcessPoolExecutor(max_workers=max(len(searched), 1)) as pool:
            new = dict(
                zip(
                    [each.name for each in searched],
                    pool.map(follow_ups.built_follow_up, searched, [states] * len(searched)),
                )
            )
        built = [
            new[each.name]
            if each.name in new
            else follow_ups.built_from_record(each, states, earlier[each.name])
            for each in wanted
        ]
        for follow_up, (state, search) in zip(wanted, built):
            searches[follow_up.name] = search
            note = follow_ups.design_note(follow_up, search)
            named.append(NamedDesign(follow_up.name, note, kept_copy(state)))
    shutil.copyfile(original, copy)
    save_project(kept_copy(named[len(kept.named_designs)].state), copy, named)
    return copy, searches


def cube_entrance(name: str) -> str:
    """The label of a scattering or follow-up design's cube entrance port."""
    from user_designs import follow_ups

    base = next((each.base for each in follow_ups.FOLLOW_UPS if each.name == name), name)
    return next(each.cube_entrance for each in DESIGNS if each.name == base)


def has_h7422(state: OpticalState) -> bool:
    """Whether the design holds the H7422 recess."""
    return any(element.label == wp5.WINDOW_LABEL for element in state.elements)


def scattering_states(project: str, folder: Path = CHALLENGE_FOLDER) -> dict[str, OpticalState]:
    """The scattering designs of a ``*_scattering.raycrafter`` copy, by name."""
    originals = {each.name for each in read_project(original_path(project, folder)).named_designs}
    kept = read_project(scattering_path(project, folder))
    return {each.name: each.state for each in kept.named_designs if each.name not in originals}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--replace", action="store_true", help="rebuild an existing copy")
    parser.add_argument("--folder", type=Path, default=CHALLENGE_FOLDER, help="where the files are")
    parser.add_argument(
        "--search",
        default="all",
        help="semicolon-separated follow-ups to search again ('all'); the others reuse SEARCH_FILE",
    )
    options = parser.parse_args(argv)
    earlier = {}
    if options.search != "all":
        recorded = json.loads(SEARCH_FILE.read_text(encoding="utf-8"))
        again = set(options.search.split(";"))
        earlier = {name: record for name, record in recorded.items() if name not in again}
    searches = {}
    for project, designs in (("paraxial", PARAXIAL_DESIGNS), ("cousa", COUSA_DESIGNS)):
        path, found = write_project(
            project, designs, options.folder, options.replace, earlier_searches=earlier
        )
        searches.update(found)
        print(path)
    SEARCH_FILE.parent.mkdir(exist_ok=True)
    SEARCH_FILE.write_text(json.dumps(searches, indent=1) + "\n", encoding="utf-8")
    print(SEARCH_FILE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
