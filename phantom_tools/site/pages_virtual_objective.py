"""The virtual-objective validation page (#7): one section per comparison, from
``virtual_objective/results/*.json`` (written by ``virtual_objective/validation/``) and the
figures in ``virtual_objective/plots/``. Every verdict is computed in
``virtual_objective/validation/verdicts.py`` from the result files and their stored tolerances."""

from __future__ import annotations

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    callout,
    chip,
    escape,
    figure,
    issue_link,
    more_detail,
    section,
    source_link,
    table,
    tally,
)
from virtual_objective.validation import verdicts as verdict_module
from virtual_objective.validation.verdicts import Verdict, failures_first

RESULTS = "virtual_objective/results/{name}.json"
PLOTS = "virtual_objective/plots/{name}.png"
LOG_TOLERANCES = "Validation of the virtual objective: what is compared"
LOG_FIELD_PATH = "The default field_path is"
LOG_PAGE = "One validation page"


def counted(verdicts: list[Verdict]) -> tuple[int, int]:
    """(failures, passes) among the verdicts that are independent (calibrated ones left out)."""
    independent = [v for v in verdicts if not v.calibrated and v.passed is not None]
    return sum(not v.passed for v in independent), sum(bool(v.passed) for v in independent)


def verdict_chip(verdicts: list[Verdict]) -> str:
    """One chip for a section: FAIL if any independent check fails, else PASS."""
    failures, passes = counted(verdicts)
    word = "FAIL" if failures else "PASS"
    return chip(word) + f" <span class='muted'>{failures} fail, {passes} pass</span>"


def verdict_rows(verdicts: list[Verdict]) -> list[list[str]]:
    """Table rows: failures first; a calibrated check is labelled as such, in no tally."""
    rows = []
    for v in failures_first(verdicts):
        label = chip("INFO") + " calibrated, not independent" if v.calibrated else chip(v.word)
        rows.append([label, escape(v.name), escape(v.detail)])
    return rows


def failure_list(verdicts: list[Verdict]) -> str:
    """The failing checks as a short list (what the reader should see first)."""
    failing = [v for v in verdicts if v.passed is False and not v.calibrated]
    if not failing:
        return "<p>No failures.</p>"
    return (
        "<ul>"
        + "".join(f"<li><b>{escape(v.name)}</b>: {escape(v.detail)}</li>" for v in failing)
        + "</ul>"
    )


def block(
    context: SiteContext, key: str, name: str, verdicts: list[Verdict], text: str, caption: str
) -> str:
    """A section's body: chip, text, failures, figure, the full table collapsed."""
    return (
        f"<p>{verdict_chip(verdicts)}</p>"
        + text
        + failure_list(verdicts)
        + figure(context.copy_figure(PLOTS.format(name=name)), caption, caption)
        + more_detail(
            table(["", "Check", "Result"], verdict_rows(verdicts)),
            "All checks, failures first",
        )
    )


def virtual_objective_page(context: SiteContext) -> Page:
    """The page."""
    entries = context.log_entries
    read = context.read_json
    cousa = read(RESULTS.format(name="cousa"))
    patents = read(RESULTS.format(name="patents"))
    dll = read(RESULTS.format(name="dll"))
    ideal = read(RESULTS.format(name="ideal_lens"))
    defocus = read(RESULTS.format(name="defocus"))
    cousa_v = verdict_module.cousa_verdicts(cousa)
    patent_v_by = verdict_module.patent_verdicts(patents)
    patent_v = [v for vs in patent_v_by.values() for v in vs]
    dll_v = verdict_module.dll_verdicts(dll)
    ideal_v = verdict_module.ideal_lens_verdicts(ideal)
    defocus_v = verdict_module.defocus_verdicts(defocus)
    everything = cousa_v + patent_v + dll_v + ideal_v + defocus_v
    sphere = [v for v in everything if "field_path=sphere" in v.name]
    default = [v for v in everything if "field_path=sphere" not in v.name]
    failures, passes = counted(default)
    sphere_failures, _ = counted(sphere)

    cousa_text = (
        "<p>A virtual objective built from the datasheet alone (f 20 mm, NA 0.5, air) against the "
        "Cousa black box traced through RayCrafter's surrogate, at 920 nm, through its "
        "coverslip and water (the virtual one has neither: the lens is corrected for them). "
        "The box obeys the sine condition and has the 2 f NA back aperture. The plane-path "
        "wavefront passes Marechal to the nominal 3 degree scan, but that margin is the box's "
        "own aberration (0.058 waves, the virtual wavefront being flat by construction) "
        "against 0.071, and would fail the 0.01 of M1. The mapping and wavefront fail at 5 "
        "degrees, where Zemax's file does not reach (it stops at 3), so those rest on the "
        "surrogate. The box shows no vignetting to 6 degrees (also not checked against Zemax); "
        "a front aperture built from the datasheet loses light the box does not, but that "
        "aperture is constructed here, because the model refuses the datasheet's 20 mm working "
        "distance (limit 17.3 mm).</p>"
    )
    patent_text = (
        "<p>Four patent objectives (Olympus 20×, Nikon 16×, Olympus 40×, UPLSAPO 10×), each "
        "with its own f, NA, n, at 520 nm. The sine mapping holds on axis for all four "
        "(under 0.3 % of f NA). Across the field the worst error is 4.2 % for the 20×, 1.4 % "
        "for the Nikon and 1.1 % for the 40× (maximum; their RMS is 0.5 to 2 %, part of it a "
        "rigid shift from the real chief ray not being telecentric). The 20× exit direction "
        "is also off by 2.3 %. At best focus the plane-path wavefront differs from the real "
        "one by 0.12 (20×), 0.46 (Nikon), 0.10 (40×) and 0.27 (UPLSAPO) waves at the field edge: "
        "above 1/14 wave for all four, so the residual design of a real objective is not "
        "given by the first-order model. Acceptance: within the rated field the real share "
        "falls and neither the unlimited nor the datasheet-sized front aperture follows it "
        "(differences 0.06 to 0.43). The <code>FieldFalloff</code> row is the real curve fed "
        "back in, so it is calibrated, not independent, and is in no count.</p>"
    )
    dll_text = (
        "<p>Rays only (the DLL's OPD is its sag), over the rays that both pass. The DLL is the "
        "literal two-sphere rule: the direction of its rays agrees with the virtual objective's "
        "to rounding, its pupil position does not off axis (3.8 to 6.9 % of f NA at the field "
        "edge). The cause is a convention, not an error: the DLL refracts each ray on the sphere "
        "about the on-axis focus, the prototype about the ray's own field point (so every field "
        "point is telecentric with the sine condition about its own chief ray). Every ray of a "
        "field has the same direction in both, so a common plane shifts them together; after the "
        "mean shift per field 2.3 to 4.3 % remain. Two terms explain the whole "
        "difference to rounding: the sphere centre (on-axis focus against the "
        "field point) and where the beam runs on from (the sphere point against a "
        "plane). The real objectives agree with the prototype "
        "better than with the DLL's rule (see the patent section). The wavefront its rays imply "
        "is flat, which only the plane path reproduces; the sphere path leaves 2 to 7 waves. "
        "The DLL passes some rays beyond the virtual NA cone off axis (counted in the results).</p>"
    )
    ideal_text = (
        "<p>The corrected ideal (paraxial) lens at the same f and NA has no coma, as the "
        "virtual objective (the negative control, Optiland's own path, shows coma, so the "
        "check can fail). They differ elsewhere. At the rated NA the ideal lens needs a back "
        "aperture 9 to 41 % wider (the 20×: 1.41 times; at the virtual aperture it reaches an "
        "NA of 0.77, 0.82 of the rated 0.94). It spreads the light with the pupil edge at 0.36 "
        "of the centre for the 20× (0.51, 0.51 and 0.77 for the others) where the virtual "
        "objective has 1.41 (1.25, 1.25, 1.09), and its PSF is narrower and its MTF higher at "
        "the same cone. These are findings, not failures of a tolerance.</p>"
    )
    defocus_text = (
        "<p>The Olympus 20×/0.95W with the source 0 to 1000 µm deep (refocused as in the "
        "reproduction: offsets to 1 mm). On axis the ray mapping stays within 2.7 % of f NA out to 1 mm; "
        "off axis the error is the in-focus one (4 % at the field edge) plus up to 4 more "
        "through focus, 8 % at worst. The "
        "virtual objective's acceptance does not follow the real one through focus: with no "
        "limit it is flat at 1, and the falloff calibrated in focus is wrong in both "
        "directions (too small on one side, too big on the other). The Herschel caveat "
        "matters most for acceptance (up to a factor of 2 in light); the ray positions are "
        "off by up to 8 % of f NA.</p>"
    )
    path_text = (
        "<p>The default is now <code>field_path='plane'</code> for the infinite conjugate. The "
        "sphere path's 2 to 6 waves at the field edge contradicts its own stigmatic rays (the "
        "DLL's are the same), no real objective shows it, and the plane path equals the real "
        "objective's own residual. The 6 waves of #6 are an artefact. "
        f"({issue_link(6)}, {issue_link(7)})</p>"
    )
    body = "\n".join(
        [
            section(
                "summary",
                "Summary",
                tally(
                    [
                        (str(failures), "checks failing (default path)", "bad"),
                        (str(passes), "checks passing", "ok"),
                        (
                            str(sphere_failures),
                            "sphere-path wavefront failures (not the default)",
                            "warn",
                        ),
                    ]
                )
                + callout(
                    "Failures are shown, not softened",
                    "<p>Passing: the sine condition on axis, no coma, the Cousa's pupil mapping "
                    "and back aperture to the nominal scan, the plane path's flat wavefront "
                    "against the DLL's rays. Some passes are weak: the DLL direction and "
                    "plane-wavefront agreements are near identities, and the Cousa wavefront "
                    "pass is the box's own aberration against Marechal. Failing: the 1 % pupil "
                    "mapping across the field (DLL, 20×, Nikon, 40×; Cousa at 5 degrees), the "
                    "20× exit direction, every patent wavefront at best focus against 1/14 "
                    "wave, every no-limit and datasheet-aperture acceptance for the patent "
                    "objectives and the Cousa's datasheet aperture, and all through-focus "
                    "checks. Tolerances and reasons are in the log.</p>",
                    kind="warn",
                )
                + cite(entries, LOG_TOLERANCES, LOG_PAGE),
            ),
            section(
                "cousa",
                "Pacific Optica Cousa (datasheet only against the black box)",
                block(
                    context,
                    "cousa",
                    "cousa",
                    cousa_v,
                    cousa_text,
                    "Cousa: pupil mapping, wavefront and acceptance against field",
                )
                + "<p>"
                + source_link("objectives/pacific_optica_cousa", "objectives/pacific_optica_cousa")
                + "</p>",
            ),
            section(
                "patents",
                "Patent objectives",
                block(
                    context,
                    "patents",
                    "patents",
                    patent_v,
                    patent_text,
                    "Four patent objectives: pupil mapping, wavefront and acceptance",
                ),
            ),
            section(
                "dll",
                "Zemax DLL (#5)",
                block(
                    context,
                    "dll",
                    "dll",
                    dll_v,
                    dll_text,
                    "DLL against the virtual objective: pupil position and wavefront",
                ),
            ),
            section(
                "ideal-lens",
                "Corrected ideal lens",
                block(
                    context,
                    "ideal",
                    "ideal_lens",
                    ideal_v,
                    ideal_text,
                    "Ideal lens against the virtual objective: pupil intensity and MTF",
                ),
            ),
            section(
                "defocus",
                "Through focus (Herschel caveat)",
                block(
                    context,
                    "defocus",
                    "defocus",
                    defocus_v,
                    defocus_text,
                    "Olympus 20x through focus: light collected and ray mapping",
                ),
            ),
            section(
                "field-path",
                "Default field path",
                path_text + cite(entries, LOG_FIELD_PATH),
            ),
        ]
    )
    return Page(
        file_name="virtual_objective.html",
        title="Virtual objective",
        eyebrow="Objectives in RayCrafter",
        heading="The aplanatic virtual objective against the references",
        lede=(
            "A prototype objective from f, NA and n alone (the sine condition), compared with the "
            "Zemax DLL, four patent objectives, the corrected ideal lens, a defocus sweep and the "
            "Pacific Optica Cousa. Failures first."
        ),
        body=body,
    )
