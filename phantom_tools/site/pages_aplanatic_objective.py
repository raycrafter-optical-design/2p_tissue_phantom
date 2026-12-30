"""The aplanatic-objective validation page (#9): RayCrafter's datasheet-only objective against
the paraxial ideal lens, the four patent objectives, the Cousa and the MRC-LMB Zemax DLL.

Every number is read from ``objective_validation/results/*.json`` (written by the scripts in
``objective_validation/``, which run RayCrafter's own ``AplanaticObjective``) and every verdict is
computed in ``objective_validation/verdicts.py`` from those files and their stored tolerances.
"""

from __future__ import annotations

import re

from objective_validation import verdicts as vd
from objective_validation.verdicts import Verdict, failures_first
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
    table,
    tally,
)

RESULTS = "objective_validation/results/{name}.json"
PLOTS = "objective_validation/plots/{name}.png"
LOG_PAGE = "Aplanatic-objective validation page: structure"
LOG_PIN = "Aplanatic-objective validation: the RayCrafter pin"
LOG_STAND_IN = "Aplanatic-objective validation: the stand-in"
FILE_NAME = "aplanatic_objective.html"
RAYCRAFTER = "https://github.com/raycrafter-optical-design/RayCrafter"
EVALUATION = "https://raycrafter.org/evaluation/designs/from_raycrafter"


def percent(value: float, digits: int = 0) -> str:
    """A fraction as a percentage."""
    return f"{100 * value:.{digits}f} %"


def verdict_rows(verdicts: list[Verdict]) -> list[list[str]]:
    """Rows of the summary table: check, tolerance and why, result, chip; failures first."""
    rows = []
    for v in failures_first(verdicts):
        against = f"<br><span class='muted'>{escape(v.against)}</span>" if v.against else ""
        rows.append(
            [
                escape(v.name) + against,
                escape(v.tolerance),
                escape(v.detail),
                escape(v.source),
                chip(v.word),
            ]
        )
    return rows


def verdict_table(verdicts: list[Verdict]) -> str:
    """The table of checks."""
    return table(
        [
            "Check (compared against)",
            "Tolerance and why",
            "Result",
            "Where a difference comes from",
            "Verdict",
        ],
        verdict_rows(verdicts),
    )  # noqa: E501


def figure_block(context: SiteContext, name: str, caption: str) -> str:
    """A figure from the plots folder."""
    plain = re.sub(r"<[^>]+>", "", caption)
    return figure(context.copy_figure(PLOTS.format(name=name)), caption, plain)


def delivered_range(result: dict, kind: str, place: str) -> tuple[float, float]:
    """Smallest and largest difference of a stand-in's light from the patent model's, over the
    depths (a fraction of the patent model's)."""

    def share(entry: dict) -> float:
        return next(
            p["fraction_of_emitted"]
            for p in entry["places"]
            if p["place"].lower().startswith(place)
        )

    patent = result["kinds"]["patent"]["depths"]
    differences = [
        share(entry) / share(reference) - 1.0
        for entry, reference in zip(result["kinds"][kind]["depths"], patent, strict=True)
    ]
    return min(differences), max(differences)


def span(low_high: tuple[float, float]) -> str:
    """A range of fractions as '+14 % to +46 %'."""
    low, high = low_high
    return f"{100 * low:+.0f} % to {100 * high:+.0f} %"


def above_or_below(low_high: tuple[float, float]) -> str:
    """A range of fractions in words: "13 to 47 % above", or "from 24 % below to 8 % above"."""
    low, high = low_high
    if low >= 0 or high <= 0:
        near, far = sorted((abs(low), abs(high)))
        return f"{100 * near:.0f} to {100 * far:.0f} % {'above' if low >= 0 else 'below'}"
    return f"from {-100 * low:.0f} % below to {100 * high:.0f} % above"


def aplanatic_objective_page(context: SiteContext) -> Page:
    """The page."""
    entries = context.log_entries
    read = context.read_json
    model = read(RESULTS.format(name="model_checks"))
    patents = read(RESULTS.format(name="patents"))
    paraxial = read(RESULTS.format(name="paraxial"))
    delivery = read(RESULTS.format(name="phantom_delivery"))
    dll = read(RESULTS.format(name="dll"))
    cousa = read(RESULTS.format(name="cousa"))
    through = read(RESULTS.format(name="through_focus"))

    model_v = vd.model_verdicts(model)
    patent_by = vd.patent_verdicts(patents)
    patent_v = vd.patent_summary(patent_by)
    delivered_v = vd.delivered_verdicts(delivery)
    paraxial_v = vd.paraxial_verdicts(paraxial)
    dll_v = vd.dll_summary(vd.dll_verdicts(dll))
    through_v = vd.through_focus_verdicts(through)
    cousa_v = vd.cousa_verdicts(cousa)
    everything = patent_v + delivered_v + paraxial_v + dll_v + through_v + cousa_v
    failures, passes = vd.count(everything)
    pending = sum(v.word == "PENDING" for v in everything)
    differences = sum(v.word in ("DIFFERS", "SAME") for v in everything)

    crossover = paraxial["crossover"]
    dry, water = crossover["dry"], crossover["water"]
    datasheet = delivery["datasheet"]

    detector = {
        kind: span(delivered_range(delivery, kind, "detector"))
        for kind in (
            "aplanatic",
            "aplanatic_automatic_limit",
            "aplanatic_datasheet_front_aperture",
            "aplanatic_calibrated_falloff",
            "ideal_same_aperture",
            "ideal_same_cone",
        )
    }
    no_limit = delivered_range(delivery, "aplanatic", "detector")
    same_aperture = delivered_range(delivery, "ideal_same_aperture", "detector")
    if not (
        no_limit[0] > 0
        and delivered_range(delivery, "aplanatic_calibrated_falloff", "detector")[1] < 0
    ):
        raise ValueError("the vignetting no longer more than accounts for the excess: rewrite it")
    back = {
        kind: span(delivered_range(delivery, kind, "objective back"))
        for kind in (
            "aplanatic",
            "aplanatic_automatic_limit",
            "aplanatic_datasheet_front_aperture",
            "aplanatic_calibrated_falloff",
            "ideal_same_aperture",
        )
    }
    dll_example = dll["convention_example"]
    through_tolerance = through["tolerances"]["pupil_mapping_relative"]

    # ------------------------------------------------------------------ section 1 and 2
    idea = (
        "<p>An objective takes light from a point in the sample and turns it into a parallel beam "
        "that fills the back aperture. How the ray angle in the sample "
        "(<i>&theta;</i>, in a medium of index <i>n</i>) turns into a height <i>h</i> in the "
        "back aperture is the whole question. A paraxial ideal lens of focal length "
        "<i>f</i> gives the <b>tangent</b> law, <i>h</i> = <i>n f</i> tan <i>&theta;</i>. A real microscope objective is designed to obey the "  # noqa: E501
        "<b>Abbe sine condition</b>, <i>h</i> = <i>n f</i> sin <i>&theta;</i>, because that is what "
        "keeps a small off-axis patch of the image free of coma. The sine law caps the height at "
        "<i>n f</i> sin <i>&theta;</i><sub>max</sub> = <i>f</i> NA, whatever the medium, so the back "
        "aperture is 2 <i>f</i> NA. The tangent law needs a wider aperture "
        "and spreads the light differently across it.</p>"
        "<p>RayCrafter's <code>AplanaticObjective</code> uses the sine law. It is built from the "
        "datasheet alone: focal length (or magnification), NA, the immersion index and, "
        "optionally, a working distance, a pupil size and a field limit. It needs no lens "
        "prescription, so it can stand for an objective whose design is not public, and "
        "the question this page answers is how far that gets you.</p>"
    ) + figure_block(
        context,
        "idea",
        f"<b>The two mappings.</b> (a) Rays leaving a point focus in water (f {datasheet['focal_length_mm']} mm, "
        "NA 0.94) at several angles: the aplanatic objective (solid) sends "
        "each to the height n f sin(theta), the ideal lens (dashed) to n f tan(theta). "
        "(b) The height at the back aperture, in units of n f, against the ray angle. The "
        "curves part company as the angle grows, so at a high NA the ideal lens needs a "
        "wider back aperture for the same cone.",
    )
    how = (
        "<p>For a ray starting at an object point, the model sets the ray's exit direction and "
        "position and its optical path. In the frame used here the object focal plane is "
        "<i>z</i> = 0 and the principal plane is <i>z</i> = <i>n f</i>. A ray from a point with "
        "direction cosines sin <i>&theta;</i> meets the principal sphere "
        "of radius <i>n f</i> and leaves parallel to the axis at the height <i>n f</i> sin "
        "<i>&theta;</i> (the same in the "
        "pupil's coordinates for every point of the field, shifted by the point's own position). "
        "The pupil sits at the back focal plane by default, <i>f</i> behind the principal plane.</p>"
        "<p><b>The path.</b> There are two candidates for the optical path of an off-axis ray. "
        "The <i>plane</i> path measures to a plane wave behind the objective. The "
        "<i>sphere</i> path measures only to the reference sphere about the object point and "
        "continues from there. The sphere path leaves a term (<i>Y</i>&middot;<i>u</i>)&sup2;/(2 <i>f</i>) "
        "that is not a property of any real objective: it would show up to about 15 waves of "
        "defocus-like (field-curvature) wavefront error at 1 mm of field (panel b of the figure below). The plane path is RayCrafter's choice. Panel b of the figure "  # noqa: E501
        "in the next section shows the sphere path's wavefront next to it.</p>"
        "<p><b>The field limit.</b> A datasheet gives a field of view, not how the light is cut off "
        "towards its edge. An objective added in RayCrafter's window or with <code>add_objective</code> "
        "has an automatic limit, a front aperture worked out from f, NA, index and working distance "
        "for a field number of 22 mm behind a 180 mm "
        "tube lens; it can be turned off. The class <code>AplanaticObjective</code> on its own "
        "has none. Two other forms exist. "
        "<code>FrontAperture</code> is a circular stop at the objective's front "
        "(built from the working distance, a number a datasheet does give). <code>FieldFalloff</code> "
        "takes a table of accepted share against object height, which a user can measure or "
        "take from a design. The tables here are <b>calibrated</b>, not independent evidence, and "
        "are labelled as such wherever they appear.</p>"
        + callout(
            "Limits",
            "<p>Through focus the model is correct only paraxially (the Herschel caveat): an "
            "objective's sine condition holds in its design focus, and the objective's real "
            "vignetting with the sample moved is not in a datasheet. Section 6 measures how "
            "wrong this gets over the 0 to 1000 &micro;m the phantom uses. The model has no "
            "aberrations beyond the sine condition (no spherical aberration, no chromatic "
            "error, no cover-glass or tissue correction): it is the baseline against which "
            "a real design's residuals are measured, which is how the page uses it.</p>",
            kind="warn",
        )
        + more_detail(
            "<ul>"
            "<li><b>Aplanatic</b>: obeys the Abbe sine condition, so it is free of coma for a small field.</li>"
            "<li><b>Chief ray, telecentric</b>: the model treats every field point as if its own central ray "
            "left parallel to the axis tilted by tan <i>&alpha;</i> = <i>Y</i>/<i>f</i> (<i>Y</i> the "
            "object height), with the sine law applied about that ray. This is the assumption of the model.</li>"
            "<li><b>Pupil position error</b>: how far, at the back focal plane, a ray of the model lands from "
            "where the real design's ray lands, as a fraction of the marginal-ray height <i>f</i> NA; the worst "
            "over the rays of the NA cone.</li>"
            "<li><b>Accepted share of the NA cone</b>: of the rays leaving an object point inside the NA cone, "
            "the fraction that gets through the objective; the <b>rated field radius</b> is the datasheet's "
            "field of view.</li>"
            "<li><b>Herschel condition</b>: the condition for a point on the axis to stay free of spherical "
            "aberration when the object moves along the axis; it is incompatible with the sine condition, so "
            "an aplanat cannot be right at every focus.</li>"
            "<li><b>Marechal, Strehl</b>: an RMS wavefront error of 1/14 wave gives a Strehl ratio of 0.8, "
            "the usual limit of diffraction-limited imaging.</li>"
            "<li><b>FrontAperture, FieldFalloff</b>: the two other forms of field limit above. "
            "<b>Stand-in</b>: the datasheet model put in the place of the patent objective in the "
            "phantom. <b>Black box</b>: a vendor's compiled Zemax model without the prescription.</li></ul>",
            "Terms used on this page",
        )
        + more_detail(
            "<p>Take the object point at <b>Y</b> and a ray with unit direction <b>u</b> = (sin "
            "<i>&theta;</i> cos <i>&phi;</i>, sin <i>&theta;</i> sin <i>&phi;</i>, cos <i>&theta;</i>). Its "
            "height at the back aperture is <i>n f</i> sin <i>&theta;</i> from the axis of the "
            "pupil whatever the field point, and the exit direction is the axial one plus the "
            "field's own tilt. The path to the plane wave is <i>n</i> (the distance along the ray to the "
            "principal sphere) plus the distance from the sphere to the plane. "
            "For the on-axis point this is constant, which is the statement that the objective is "
            "stigmatic. Off axis, the plane path gives a wavefront that is a flat plane "
            "(piston and tilt only), checked in section 4 to rounding. The sphere path, "
            "measuring to a sphere about the object point and ending there, leaves "
            "(<b>Y</b>&middot;<b>u</b>)&sup2;/(2 <i>f</i>) beyond tilt: it comes from "
            "expanding the path to a plane about the sphere's own centre, a term that "
            "belongs to the choice of reference, not to the objective.</p>",
            "The derivation, in outline",
        )
    )

    # ------------------------------------------------------------------ section 3
    verdict_text = (
        "<p>One table, failures first. Each row says what the tolerance is and why. A check "
        "marked <b>DIFFERS</b> compares two models that are meant to differ (the paraxial lens), so "
        "it is a measurement and not a pass or fail. <b>PENDING</b> rows wait for a Zemax run. "
        "Rows that use a table fed from the answer (a calibrated check) are marked INFO and "
        "are in no count. The eight code checks of section 4 (identities of the implementation) "
        "are not in the table or the tally. The tally counts rows, and a row that covers four "
        "objectives fails if any one does. A FAIL against a real design usually means the "
        "datasheet model cannot carry that design's own residual (see the last column), not "
        "that the model is coded wrongly. The reference in each case is a patent prescription "
        "or a surrogate fitted to Zemax rays, not a measurement. Several passes compare the model with "
        "itself or with the surrogate (the DLL's directions and flat wavefront, the Cousa box against "
        "Zemax's own trace, the Cousa acceptance without a field limit, which cannot fail); the passes "
        "against outside data are the on-axis sine condition and the Cousa mapping, wavefront and stop to 3&deg;.</p>"
        + tally(
            [
                (str(failures), "checks failing", "bad"),
                (str(passes), "checks passing", "ok"),
                (str(differences), "measured differences to the paraxial lens", "warn"),
                (str(pending), "pending a Zemax run", "warn"),
            ]
        )
        + verdict_table(everything)
        + cite(entries, LOG_PAGE)
    )
    choose = callout(
        "When to use which model",
        "<ul>"
        "<li><b>Aplanatic (this model)</b>, when you have a datasheet and not a design, for the "
        "<i>pupil geometry</i>: on axis it matches the real objectives' pupil mapping to under "
        "0.3 % of f NA and, for the 20x, the back aperture to 0.13 %, and the paraxial lens does not "
        "(section 5). It is also only a first-order model of the field: off axis, through focus and in absolute light it is weaker: without a field "  # noqa: E501
        "limit it passes light the real objective cuts off, a datasheet front aperture does not "
        "follow the real vignetting, and the light delivered from the phantom is "
        f"{above_or_below(no_limit)} the patent model's at the detector with no limit and "
        f"{above_or_below(delivered_range(delivery, 'aplanatic_automatic_limit', 'detector'))} "
        "with the automatic one (section 6). Use it with a field limit measured or taken from a design.</li>"
        "<li><b>Paraxial ideal lens</b>, at a low NA or when the ideal lens is the question. "
        f"Below an NA of {dry['back_aperture']['0.05']:.2f} in air "
        f"({water['back_aperture']['0.05']:.2f} in water) its back aperture is within 5 % of "
        "the aplanat's. Above that its pupil is too wide and the light is spread unlike a real "
        "objective. At the objective's own back aperture the light it delivered to the "
        f"detector was {above_or_below(same_aperture)} the patent model's here, but by a "
        "cancellation (section 5), tested for one objective only.</li>"
        "<li><b>Patent design or black box</b>, when the design exists: it carries the real "
        "residuals (wavefront, vignetting, distortion) that the aplanat lacks. Section 6 says how "
        "large those are.</li></ul>",
        kind="info",
    )

    # ------------------------------------------------------------------ section 4
    checks = (
        "<p>Before comparing with anything, the model is checked against what it is "
        "defined to do. Every check is inside its tolerance (panel a), and the tolerances "
        "are rounding for identities. These are code checks, not validation against anything real, so they are in no tally. The coma test measures the optical path: an ideal lens with the correct path also has none, so it does not separate the sine from the tangent law (that shows in the pupil mapping and the back aperture, section 5); it shows that the path is right, which the control, with Optiland's own path, is not. The coma test has a control: an ideal lens traced "  # noqa: E501
        "with Optiland's own optical path, which does show coma, so the test can fail.</p>"
    )
    checks += figure_block(
        context,
        "model_checks",
        "<b>Checks of the model itself.</b> (a) The worst result of each check as a "
        "fraction of its tolerance (right of the red line fails). (b) The plane path's wavefront "
        "(RayCrafter) against the two-reference-sphere path (rejected) for an off-axis point of the "
        "Olympus 20x at 520 nm, with Marechal's 1/14 wave. (c) Linear coma per mm of "
        "field for seven objectives, against the control. (d) A FieldFalloff fed the Olympus "
        "20x table returns it (calibrated, not independent).",
    ) + verdict_table(model_v)

    # ------------------------------------------------------------------ section 5
    paraxial_text = (
        "<p>A paraxial ideal lens (tangent mapping, the same focal length, NA and index) is the "
        "obvious alternative when only a datasheet is at hand. Both models are traced by the "
        "same code (RayCrafter's <code>trace_rays</code>), and the ideal lens is checked "
        "against Optiland's own <code>Paraxial</code> lens (direction and position agree to "
        f"{paraxial['ideal_lens_checked_against_optiland']['max_position_difference_mm']:.0e} mm). "
        "The comparisons are like for like only in what they say they hold equal: the same f, NA and n, "
        "and then either the same back aperture or the same cone.</p>"
        "<p><b>Where the models part.</b> The differences grow with NA (panel a and b). "
        f"In air the ideal lens needs a back aperture 1 % wider than 2 f NA at an NA of "
        f"{dry['back_aperture']['0.01']:.2f}, 5 % at {dry['back_aperture']['0.05']:.2f} and 10 % at "
        f"{dry['back_aperture']['0.1']:.2f}; in water at {water['back_aperture']['0.01']:.2f}, "
        f"{water['back_aperture']['0.05']:.2f} and {water['back_aperture']['0.1']:.2f}. "
        "Given the aplanat's aperture instead, the ideal lens collects a cone of smaller NA, and "
        f"the solid angle falls 5 % short at an NA of {dry['collected_solid_angle_at_same_aperture']['0.05']:.2f} "
        f"(air) and {water['collected_solid_angle_at_same_aperture']['0.05']:.2f} (water). The pupil "
        "irradiance of an isotropic emitter is tilted the other way: it rises "
        "towards the edge for the aplanat and falls for the ideal lens, the edge being 141 % of the "
        "centre in the 20x for the aplanat against 36 % for the ideal lens (panel c). "
        f"The edge-to-centre ratio is 5 % off at an NA of {dry['pupil_edge_over_centre']['0.05']:.2f} (air) "
        f"and {water['pupil_edge_over_centre']['0.05']:.2f} (water).</p>"
    )
    paraxial_text += figure_block(
        context,
        "paraxial",
        "<b>The aplanat against the paraxial ideal lens, NA 0.1 to 1.0 (dry and water).</b> "
        "(a) The back aperture the ideal lens needs, over the aplanat's 2 f NA. (b) The light "
        "collected from a point at the same back aperture, over the aplanat's. (c) The spread "
        "of an isotropic emitter's light across the pupil, traced rays against the exact "
        "per-bin model. (d) The MTF in the object space for the Olympus 20x: the ideal lens at "
        "the same cone (dotted) claims frequencies beyond the physical cutoff, 2 NA / wavelength, "
        "because the tangent law stretches the pupil; it is non-physical and is shown only to "
        "say why that comparison is not made.",
    )
    paraxial_text += (
        "<p><b>PSF and MTF.</b> The point-spread function follows from the pupil weighting "
        "and the cone. At the same back aperture the two models give MTFs of nearly the same "
        "cutoff (panel d, solid and dashed). Widening the ideal lens until it passes the same cone "
        "gives the dotted curve, which claims frequencies beyond the physical limit "
        "2 NA / wavelength because the tangent law stretches the pupil. So the resolution "
        "of an objective is not a reason to prefer the ideal lens, and the same-cone MTF "
        "is not a meaningful comparison.</p>"
    )
    paraxial_text += (
        "<p><b>Light from the phantom.</b> The point comparison above is for a lone point. For the "
        "phantom's scattered light (an emitter at 0 to 1000 &micro;m, refocused, the "
        f"phantom of the paper's Fig. 6 at {delivery['phantom']['scattering_length_um']} &micro;m "
        "scattering length) the back-aperture share and the detector share differ "
        "between the two models, as the next figure shows. The paraxial lens with the "
        f"objective's back aperture delivers {detector['ideal_same_aperture']} of the patent model's "
        "light to the detector, close to the patent model's only by a cancellation: it takes in "
        f"{back['ideal_same_aperture']} of the patent model's light at the back aperture, so its "
        "detector number is not evidence that the pupil is right. The aplanat "
        f"without a field limit takes in {back['aplanatic']} and delivers {detector['aplanatic']}.</p>"
    )
    paraxial_text += figure_block(
        context,
        "paraxial_phantom",
        "<b>Light from emitters in the phantom, 0 to 1000 µm, objective refocused.</b> The "
        "share of all light emitted that (a) reaches the back aperture and (b) reaches the "
        "detector, for the patent model (grey), the aplanat and the ideal lens at the "
        "objective's aperture and at the aperture needed for the same cone. Error bars are the "
        "spread of 4 replicates of 131 072 photons.",
    )
    paraxial_text += more_detail(
        verdict_table(paraxial_v),
        "The five reference objectives, the crossover NA at each level",
    ) + cite(entries, LOG_PAGE)

    # ------------------------------------------------------------------ section 6
    patent_text = (
        "<p>Four patent objectives (Olympus 20x, Nikon 16x, Olympus 40x, UPLSAPO 10x) and the "
        "Cousa. The comparison asks, for a design whose rays are known, how far a model "
        "built from its f, NA and n alone is from the design. <b>The aplanat is the baseline; "
        "what it cannot do is the real design's residual</b>, and the page says which is which.</p>"
        "<p><b>Pupil mapping.</b> On axis the real rays obey the sine condition to under 0.3 % of "
        "f NA for all four (panel a). Across the field the worst error is "
        f"{percent(patents['objectives']['olympus_xlumplfln20xw']['fields'][-1]['pupil_mapping']['max_error_over_f_na'], 1)} "  # noqa: E501
        "(20x), 1.4 % (Nikon), 1.1 % (40x) and 0.8 % (UPLSAPO) at the rated field radius against a 1 % "
        "tolerance (panel b): three fail and the UPLSAPO passes. This is the real design's "
        "residual (its chief ray is not telecentric), not a flaw of the model's mapping. "
        "<b>Back aperture.</b> The ideal lens needs 9 to 41 % more than the aplanat's 2 f NA "
        "(panel d). Only the 20x has an independent figure for its own: its real marginal ray gives "
        "a back aperture 0.13 % above 2 f NA (the other three designs' aperture is set equal to 2 f NA, "
        "so it is not a test). <b>Wavefront.</b> At best focus the "
        "real objective's RMS wavefront is 0.10 to 0.46 waves at the field edge, above the 1/14 wave of "
        "Marechal (panel c); the aplanat's is 0 by construction. This is the real design's "
        "aberration, which a datasheet model cannot carry.</p>"
    ) + figure_block(
        context,
        "patents",
        "<b>The four patent objectives against the aplanat.</b> (a) On axis, the real height "
        "minus n f sin(theta), in % of f NA (shaded: the 1 % tolerance). (b) The worst "
        "pupil position error across the field (solid), and with the DLL's two-sphere "
        "rule (x). (c) The real objective's RMS wavefront at best focus, which the aplanat "
        "does not have. (d) The back aperture of the aplanat (2 f NA), of the design, and of "
        "the ideal lens.",
    )
    patent_text += (
        "<p><b>Field acceptance.</b> The real objectives cut off light towards the field edge, "
        "which the unlimited aplanat does not, and a front aperture built from the datasheet "
        "does not follow it either (the next figure). A <code>FieldFalloff</code> fed the "
        "real curve returns it (calibrated, so no evidence). The automatic limit is not in this comparison. "
        "A user with a datasheet only "
        "therefore has no independent way of getting this vignetting right: it has to be "
        "measured or taken from a design.</p>"
    ) + figure_block(
        context,
        "acceptance",
        "<b>Share of the NA cone accepted against object height.</b> The real objective "
        "(black), the aplanat with no field limit (blue), with a front aperture from the "
        "datasheet (dashed), and a FieldFalloff fed the real curve (dotted, calibrated: "
        "not independent). Grey line: the rated field radius.",
    )
    patent_text += (
        "<p><b>Through focus, 0 to 1000 &micro;m in water.</b> The phantom moves the sample, "
        "not the objective's design focus, and the model is only paraxially right there "
        f"(Herschel). For the Olympus 20x the ray mapping goes from the in-focus error to up to "
        f"{percent(max(s['position_error_max_over_f_na_no_limit'] for s in through['sources']), 0)} "
        f"of f NA, against {percent(through_tolerance, 0)}, and the accepted light follows the real "
        "objective's neither with no limit (flat at 1) nor with the falloff calibrated in "
        "focus. Over 0 to 1000 &micro;m the error is the real design's, the datasheet cannot "
        "give it.</p>"
    ) + figure_block(
        context,
        "through_focus",
        "<b>The Olympus 20x through focus.</b> (a) The worst pupil position error against the "
        "source's displacement towards the objective, at three object heights (shaded: the "
        "phantom's 0 to 1000 µm). (b) The light accepted relative to the real objective's "
        "on axis, in focus: the real objective (o), the FieldFalloff calibrated in focus (x) "
        "and the unlimited aplanat (dashed).",
    )
    delivered_text = (
        "<p><b>Delivered light, the stand-in against the patent model.</b> The reproduction of "
        "the paper's Fig. 6 uses the Olympus patent objective. Here the patent objective of that "
        f"model is replaced by a stand-in built from datasheet-style values (f and working distance taken from the patent: f {datasheet['focal_length_mm']} mm, "  # noqa: E501
        f"NA {datasheet['numerical_aperture']}, water, working distance {datasheet['working_distance_mm']} mm) with everything "  # noqa: E501
        "behind the objective unchanged (the back focal plane put where the patent "
        "objective's is, the sample moved to match), and the light that gets to the "
        "detector from the emitters at 0 to 1000 &micro;m is compared (depth 0 is included here, so the ranges include an emitter with no tissue above it; the paraxial lens at the same cone is also clipped by the unchanged stops behind the objective). Over the "  # noqa: E501
        f"five depths the stand-in with no field limit delivers {detector['aplanatic']} of the patent model's "
        f"light to the detector ({back['aplanatic']} at the back aperture); with the automatic "
        f"field limit {detector['aplanatic_automatic_limit']} "
        f"({back['aplanatic_automatic_limit']}); with the datasheet front aperture (the NA cone's "
        f"footprint at the working distance) {detector['aplanatic_datasheet_front_aperture']} "
        f"({back['aplanatic_datasheet_front_aperture']}); with a FieldFalloff built from the patent "
        f"model, {detector['aplanatic_calibrated_falloff']} ({back['aplanatic_calibrated_falloff']}), which "
        "is calibrated on it and not an independent check. In the model's own terms, the "
        "<b>aplanatic baseline</b> is a datasheet model with no vignetting and no aberration; the "
        "<b>real design's residual</b> is what the patent model has beyond that (its vignetting "
        "and distortion). The two are not separated numerically here: the FieldFalloff row removes "
        "the vignetting and leaves "
        f"{detector['aplanatic_calibrated_falloff']} at the detector, so the vignetting more than "
        "accounts for the excess there. The uncalibrated variants fail "
        f"the {percent(vd.DELIVERED_LIGHT_RELATIVE)} tolerance. The patent model's light falls "
        "with depth faster than any uncalibrated stand-in's, and the datasheet model has no "
        "means to reproduce that. This is one objective (the Olympus 20x) in one phantom.</p>"
    ) + figure_block(
        context,
        "delivered",
        "<b>Light delivered from the phantom with each stand-in against the patent model.</b> "
        "(a) At the objective's back aperture, (b) at the detector: the share of all light emitted, "
        "against the depth of the emitter (objective refocused on it). The falloff is "
        "calibrated on the patent model, not independent.",
    )
    cousa_text = (
        "<p><b>The Cousa 10x/0.5 (dry), a black box.</b> The surrogate fitted to Zemax's rays is "
        "compared with the datasheet-only aplanat in the figure below. The back aperture "
        "is the box's 20 mm stop (2 f NA = 20 mm). To the datasheet's nominal 3&deg; scan "
        "the pupil mapping agrees to 0.51 % of f NA, the wavefront difference is the box's own "
        "aberration (0.060 waves against the 1/14 of Marechal), and the box's wavefront as "
        "traced here agrees with Zemax's own to 0.0004 waves over Zemax's four fields. The front aperture used "
        "here is not from the datasheet's 20 mm working distance, which the model refuses (limit 17.3 mm): it is "
        "a 19.98 mm stop at 17.3 mm. It loses light that the box does not (0.056 of the cone, over the 0.05 "
        "tolerance), so on the surrogate the Cousa needs no field limit to 6&deg; (pending Zemax beyond 3&deg;). Beyond 3&deg; "  # noqa: E501
        "Zemax's file does not reach, so those numbers are marked pending (section 8).</p>"
    ) + figure_block(
        context,
        "cousa",
        "<b>The datasheet-only aplanat against the Cousa black box.</b> (a) The worst pupil "
        "position error, (b) the box's RMS wavefront at its own focus (the aplanat's is 0), (c) the accepted share of the NA cone. "  # noqa: E501
        "The shaded region, beyond Zemax's file (3 deg), is the surrogate alone and is pending "
        "a Zemax run.",
    )
    patents_section = (
        patent_text
        + delivered_text
        + cousa_text
        + more_detail(
            verdict_table(patent_v + delivered_v + through_v), "All the checks of this section"
        )
        + cite(entries, LOG_STAND_IN)
    )

    # ------------------------------------------------------------------ section 7
    dll_text = (
        '<p>The MRC-LMB Zemax DLL (<a href="objective_dll.html">Objective DLL</a>) implements the aplanatic '
        "mapping for the ray positions as a literal two-sphere rule (not for the optical path: the wavefront its rays imply is flat, as the plane path's). The rays are compared (its optical path is its "  # noqa: E501
        "sag, not compared). The <b>directions agree</b> to rounding at every field, and the "
        "wavefront its rays imply is flat, which only the plane path reproduces. The "
        "<b>pupil positions differ</b> by 3.8 to 6.9 % of f NA at the field edge, over the 1 % "
        "tolerance. The difference is a convention, not an error in either, and two terms "
        "explain it to rounding:</p>"
        "<ol><li>the DLL refracts each ray on a sphere about the <i>on-axis</i> focus, "
        "RayCrafter on the sphere about the ray's <i>own object point</i>, and</li>"
        "<li>the DLL's beam runs on from the sphere point, RayCrafter's from the principal plane "
        "at the same height.</li></ol>"
        "<p>After both terms the difference is zero (the crosses in panel b). The figure draws one "
        f"ray with the field exaggerated to {dll_example['field_mm']:g} mm so the difference "
        f"({dll_example['difference_mm']:.2f} mm at the back aperture) can be seen.</p>"
    ) + figure_block(
        context,
        "dll",
        "<b>The DLL against RayCrafter.</b> (a) One ray, with the field exaggerated (schematic): the "
        "DLL's rule (orange) and RayCrafter's (blue) leave the same direction and meet the pupil "
        "plane at different heights. (b) The worst pupil position difference against object height "
        "for the objectives, and (x) what is left after the two terms. (c) The error of each "
        "convention against the real objectives at the field edge.",
    )
    dll_text += (
        "<p><b>Why RayCrafter keeps its convention.</b> It is the one the real objectives follow "
        "more closely: against the four patent designs, RayCrafter's mapping is nearer the real rays than the "
        "DLL's rule at the field edge for each (panel c), and it makes every field point "
        "telecentric about its own chief ray. "
        "The rule the DLL implements is not wrong for the DLL's purpose "
        "(directions), but its pupil positions inherit a reference sphere that is not "
        "the objective's.</p>" + more_detail(verdict_table(dll_v), "The DLL checks")
    )

    # ------------------------------------------------------------------ section 8
    pending_text = (
        "<p>Zemax's file for the Cousa reaches 3&deg;. The datasheet's field is wider, and on the "
        "surrogate the pupil mapping error exceeds the 1 % tolerance at 4 to 5&deg; "
        f"(1.7 % of f NA) and, at 5&deg;, the box's wavefront ({cousa['fields'][-1]['rms_difference_from_box_waves']:.2f} waves) "  # noqa: E501
        "is above Marechal (the mapping is also just over at 4&deg;: 1.02 %; the wavefront 0.09 waves). Three of the four pending rows would be FAIL on the surrogate. They are marked <b>pending Zemax</b>, not a verdict, because the surrogate is "  # noqa: E501
        "validated only to 3&deg; and an extrapolation beyond. The wavefront here is at the box's fixed focus; at best focus the box's own aberration is 0.01 to 0.016 waves to 3&deg;, so the 0.06 of the nominal scan is mostly defocus and a stricter wavefront tolerance (the 0.01 of the original issue) would fail it. The evaluation <code>designs/blackbox/Cousa_wide_field</code> is "  # noqa: E501
        f'prepared (<a href="{EVALUATION.replace("/designs/from_raycrafter", "")}">evaluation</a> PR #186) and '
        "awaits a Zemax run by Rob; the verdict at 4 to 5&deg; is added then.</p>"
    )

    # ------------------------------------------------------------------ section 9
    case = (
        "<p>This is the case for an upstream feature in Optiland, in short.</p><ul>"
        "<li>A datasheet-only objective is what a user has. Optiland's paraxial lens gives the "
        "tangent mapping, which at a high NA needs a back aperture up to 41 % wider than the "
        "real objective's and has the wrong pupil irradiance "
        '(<a href="#paraxial">section 5</a>).</li>'
        "<li>The sine mapping is a few lines and is checked against four real designs, a black box "
        'and a Zemax DLL (<a href="#patents">section 6</a>, <a href="#dll">section 7</a>), '
        'with the plane path chosen on a stated physical ground (<a href="#how">section 2</a>).</li>'
        "<li>Its limits are known and measured: no residual aberration, no vignetting without "
        'a field limit, paraxial through focus (<a href="#verdicts">section 3</a>).</li>'
        "<li>It is a refractive surface in a normal Optiland system "
        '(<a href="#model">section 4</a>).</li></ul>'
        f"<p>The implementation is in RayCrafter ({issue_link(9)}, "
        f'<a href="{RAYCRAFTER}/pull/357">RayCrafter #357</a>); the draft for Optiland is in the '
        "evaluation repository (issue #183).</p>"
    )

    body = "\n".join(
        [
            section("idea", "1. What it is and why", idea),
            section("how", "2. How the model works", how),
            section("verdicts", "3. Verdict summary", verdict_text + choose),
            section("model", "4. Checks of the model itself", checks),
            section("paraxial", "5. Against the paraxial ideal lens", paraxial_text),
            section(
                "patents", "6. Against the four patent objectives and the Cousa", patents_section
            ),
            section("dll", "7. Against the Zemax DLL", dll_text),
            section("pending", "8. Pending: the Cousa at 4 to 5 degrees", pending_text),
            section("optiland", "9. The case for Optiland", case),
        ]
    )
    return Page(
        file_name=FILE_NAME,
        raycrafter_commits=(context.read_json(RESULTS.format(name="run"))["raycrafter_pin"],),
        title="Aplanatic objective",
        eyebrow="Objectives in RayCrafter",
        heading="The aplanatic objective, validated",
        lede=(
            "RayCrafter's datasheet-only objective (the Abbe sine condition) checked against "
            "itself, a paraxial ideal lens, four patent objectives, the Cousa and the Zemax DLL. "
            "Failures first."
        ),
        body=body,
    )
