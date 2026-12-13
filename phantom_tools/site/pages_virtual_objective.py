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
    failures, passes = counted(everything)

    cousa_text = (
        "<p>A virtual objective built from the datasheet alone (f 20 mm, NA 0.5, air) against the "
        "Cousa black box traced through RayCrafter's surrogate, at 920 nm, through its "
        "coverslip and water (the virtual one has neither: the lens is corrected for them). "
        "The box obeys the sine condition and has the 2 f NA back aperture; the plane-path "
        "wavefront is within Marechal up to the nominal 3 degree scan. It does not hold to the "
        "usable 5 degrees, and a front aperture from the datasheet loses light the box does "
        "not. The datasheet's 20 mm working distance is beyond what the model accepts "
        "(17.3 mm).</p>"
    )
    patent_text = (
        "<p>Four patent objectives (Olympus 20×, Nikon 16×, Olympus 40×, UPLSAPO 10×), each "
        "with its own f, NA, n, at 520 nm. The sine mapping holds on axis for all four "
        "(under 0.3 % of f NA) but not across the field for the 20×, the Nikon and the 40× (1.1 to 4.2 %); the "
        "plane path leaves the real objective's own residual wavefront (0.15 to 0.5 waves), "
        "which the first-order model cannot give. The real acceptance falls with field and "
        "neither the unlimited nor the datasheet front aperture follows it; the "
        "<code>FieldFalloff</code> row is the real curve fed back in, so it is calibrated, not "
        "independent, and is in no count.</p>"
    )
    dll_text = (
        "<p>Rays only (the DLL's OPD is its sag). The DLL is the literal two-sphere rule: the "
        "direction of its rays agrees with the virtual objective's to rounding, its pupil "
        "position does not off axis (5 to 9 % of f NA at the field edge), because the virtual "
        "objective keeps the ray direction and puts the stop at the focal plane. The wavefront "
        "its rays imply is flat, which only the plane path reproduces; the sphere path leaves "
        "2 to 7 waves.</p>"
    )
    ideal_text = (
        "<p>The corrected ideal (paraxial) lens at the same f and NA has no coma, as the "
        "virtual objective: both pass, and Optiland's own path, the negative control, shows it "
        "(so the check can fail). They differ elsewhere: at the rated NA the ideal lens needs "
        "a 9 to 41 % wider back aperture (or only reaches 0.77 of the 20×'s NA 0.94 at the "
        "virtual aperture), spreads its light with the edge at 0.36 of the centre where the "
        "virtual objective has 1.41, and its PSF is narrower and its MTF higher at the same "
        "cone. These are findings, not failures of a tolerance.</p>"
    )
    defocus_text = (
        "<p>The Olympus 20×/0.95W with the source 0 to 1000 µm deep (refocused as in the "
        "reproduction: offsets to 1 mm). The ray mapping holds to a few percent but the "
        "virtual objective's acceptance does not follow the real one through focus: with no "
        "limit it is flat at 1, and the falloff calibrated in focus is wrong in both "
        "directions (too small on one side, too big on the other). The Herschel caveat "
        "matters for acceptance, not for where the rays go.</p>"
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
                        (str(failures), "checks failing", "bad"),
                        (str(passes), "checks passing", "ok"),
                    ]
                )
                + callout(
                    "Failures are shown, not softened",
                    "<p>The model passes the sine condition on axis, the no-coma checks, and "
                    "the Cousa to its nominal scan. It fails the 1 % pupil mapping across "
                    "the field for three of the four real objectives and for the DLL, the real objectives' "
                    "acceptance with no field limit, the acceptance through focus, and the Cousa "
                    "at 5 degrees. Tolerances and reasons are in the log.</p>",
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
