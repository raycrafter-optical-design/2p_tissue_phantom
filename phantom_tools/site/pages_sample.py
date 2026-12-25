"""Pages for the Zemax runs of the sample alone: Z0 (capability check) and Z1 (Stage A against
Zemax NSC)."""

from __future__ import annotations

import json

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    callout,
    chip,
    drilldown,
    escape,
    figure,
    issue_link,
    more_detail,
    points,
    section,
    source_link,
    table,
)

Z0_FOLDER = "zemax_runs/z0_capability_check/Zemax_reference_output"
Z1_COMPARISON = "zemax_runs/z1_sample_only/comparison"
Z1_REFERENCE = "zemax_runs/z1_sample_only/Zemax_reference_output"
Z1_REFERENCE_SET = "rays100000"


# ---------------------------------------------------------------- Z0


def z0_runs(context: SiteContext) -> list[dict]:
    """Every Z0 run in time order: its folder name, failed steps and warnings (from run.json)."""
    runs = []
    for run_file in sorted(context.path(Z0_FOLDER).glob("*/run.json")):
        run = json.loads(run_file.read_text(encoding="utf-8"))
        runs.append(
            {
                "name": run_file.parent.name,
                "failed_steps": run.get("failed_steps", []),
                "warnings": run.get("warnings", []),
                "versions": run.get("versions", {}),
            }
        )
    return runs


def z0_page(context: SiteContext) -> Page:
    """Z0: can OpticStudio do what Z1 needs, and how do its rays map onto RayCrafter's modes?"""
    runs = z0_runs(context)
    last = runs[-1]
    probe = context.read_json(f"{Z0_FOLDER}/{last['name']}/probe.json")["summary"]
    verdict = "PASS" if not last["failed_steps"] and not probe["failed_probes"] else "FAIL"
    failed_runs = [run for run in runs if run["failed_steps"]]
    entries = context.log_entries

    failure_rows = [
        [
            f"<code>{escape(run['name'])}</code>",
            chip("FAIL"),
            escape("; ".join(run["failed_steps"])),
        ]
        for run in failed_runs
    ]
    failures = callout(
        f"{len(failed_runs)} of {len(runs)} runs failed before the one that passed",
        "<p>Each failure was in the script or in how OpticStudio's output was read, not in OpticStudio's "
        "physics: face numbering, the ZRD's 0-based parent index, a too-strict placement check. "
        "Each fix is in the decision log; the failed runs are kept.</p>"
        + table(["Run", "Verdict", "Failed steps"], failure_rows),
    )
    mapping = probe["mode_mapping_confirmed"]
    problems = probe["mapping_problems"].get("fresnel", [])
    caveat = callout(
        "Caveat: the probe's strict fresnel check is not met",
        f"<p>The probe confirms the <code>no_fresnel</code> mapping "
        f"({'yes' if mapping['no_fresnel'] else 'no'}) but not <code>fresnel</code> "
        f"({'yes' if mapping['fresnel'] else 'no'}): {len(problems)} interfaces lose up to "
        "3.6e-5 of a ray's power. The loss is in rays through the N-BK7 coverslip and matches its "
        "absorption (about 2e-4 per mm), which RayCrafter's Stage A does not model; Z0 was passed "
        "on that reading.</p>"
        + more_detail("<ul>" + "".join(f"<li>{escape(p)}</li>" for p in problems) + "</ul>"),
        kind="warn",
    )
    facts = [
        [
            "OpticStudio / ZOSPy",
            escape(f"{last['versions'].get('opticstudio')} / {last['versions'].get('zospy')}"),
        ],
        ["Henyey-Greenstein bulk scatter DLL", escape(", ".join(probe["henyey_greenstein_dlls"]))],
        ["HG parameters set and read back", escape(probe["hg_set_and_read_back"])],
        ["Intersections per ray (cap)", escape(probe["trace_cap"])],
        [
            "Rays truncated at the cap (deepest point, 2000 rays)",
            escape(probe["truncated_fraction_deepest_shortest"]),
        ],
        ["Tissue top face (Rectangular Volume)", escape(probe["tissue_top_face"])],
        [
            "Model glass index read back (target 1.335)",
            escape(f"{probe['model_glass_index_read_back']:.7f}"),
        ],
        [
            "Energy budget not accounted for",
            escape({k: f"{v:.1e}" for k, v in probe["scene_trial_budget_unaccounted"].items()}),
        ],
    ]
    body = "\n".join(
        [
            section(
                "verdict",
                "Verdict",
                f"<p>{chip(verdict)} Run <code>{escape(last['name'])}</code>: no failed step. "
                "Z0 is a capability check, not a comparison: it shows OpticStudio can build the "
                "phantom scene, scatter with Henyey-Greenstein, trace and read back the rays, and "
                "which Zemax settings match RayCrafter's two Fresnel modes.</p>"
                + failures
                + caveat
                + cite(entries, "Z0 passed", "Z0 results: OpticStudio caps"),
            ),
            section(
                "facts",
                "What the passing run found",
                table(["Probe", "Result"], facts)
                + more_detail(
                    "<p>All probes of the passing run: "
                    + escape(
                        ", ".join(
                            context.read_json(f"{Z0_FOLDER}/{last['name']}/probe.json")["probes"]
                        )
                    )
                    + ". Output: "
                    + source_link(f"{Z0_FOLDER}/{last['name']}")
                    + ".</p>"
                )
                + cite(
                    entries,
                    "Z0 second run",
                    "Z0 third run",
                    "Z0 fourth run",
                    "Z1 modes mirror",
                ),
            ),
        ]
    )
    return Page(
        file_name="z0.html",
        title="Z0: Zemax capability check",
        eyebrow="Zemax run Z0",
        heading="Z0: can OpticStudio run the phantom?",
        lede=f"Issue {issue_link(31)}. Five runs on 2026-12-07; the fifth passed.",
        body=body,
    )


# ---------------------------------------------------------------- Z1

QUANTITY_LABELS = {
    "escape_fraction": "escape fraction",
    "na_cone_fraction": "inside NA 0.95 cone",
    "ofa_fraction": "through Ø4.4 mm OFA (in focus)",
    "radius_um": "radius at tissue top (KS)",
    "polar_angle_deg": "angle in water (KS)",
}


def worst_ratio(point: dict) -> tuple[float, str]:
    """The largest |difference| / tolerance of a Z1 point's verdict quantities, and which one.

    Fractions use ``|difference| / tolerance``; distributions their ``ratio_to_tolerance``.
    The labelled variant ``ofa_patent_wd_fraction`` is not in the verdict and is skipped.
    """
    ratios = []
    for name, fraction in point["fractions"].items():
        if name.endswith("patent_wd_fraction"):
            continue
        ratios.append((abs(fraction["difference"]) / fraction["tolerance"], name))
    for name, distribution in point["distributions"].items():
        ratios.append((distribution["ratio_to_tolerance"], name))
    return max(ratios)


def z1_grid_rows(points_list: list[dict]) -> tuple[list[float], list[list]]:
    """Rows of (mode, l_s) and one cell per depth: the point's worst ratio and verdict."""
    depths = sorted({point["depth_um"] for point in points_list})
    keys = sorted({(point["mode"], point["scattering_length_um"]) for point in points_list})
    by_key = {(p["mode"], p["scattering_length_um"], p["depth_um"]): p for p in points_list}
    rows = []
    for mode, scattering_length in keys:
        row = [f"<code>{escape(mode)}</code>", f"{scattering_length:g}"]
        for depth in depths:
            point = by_key.get((mode, scattering_length, depth))
            if point is None:
                row.append(("not run", "cell-none"))
                continue
            ratio, quantity = worst_ratio(point)
            css = "cell-ok" if point["verdict"] == "PASS" else "cell-bad"
            label = QUANTITY_LABELS.get(quantity, quantity)
            row.append((f'<span title="worst: {escape(label)}">{ratio:.2f}</span>', css))
        rows.append(row)
    return depths, rows


def z1_largest_truncation(context: SiteContext, set_name: str) -> tuple[float, int]:
    """The largest share of emitted power cut off at the 4000-intersection cap, over every
    point of a set (from each meta.json), and the number of points read."""
    largest, count = 0.0, 0
    for meta_file in context.path(f"{Z1_REFERENCE}/{set_name}").glob("*/*/*/meta.json"):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        largest = max(largest, meta.get("truncation", {}).get("power_fraction_of_emitted", 0.0))
        count += 1
    return largest, count


def _z1_point_table(points_list: list[dict]) -> str:
    rows = []
    for point in points_list:
        for name, fraction in point["fractions"].items():
            variant = name.endswith("patent_wd_fraction")
            rows.append(
                [
                    escape(
                        f"{point['mode']}, l_s {point['scattering_length_um']:g}, "
                        f"{point['depth_um']} µm"
                    ),
                    escape(QUANTITY_LABELS.get(name, "OFA, variant: patent WD (not in verdict)")),
                    points(fraction["zemax"]),
                    points(fraction["raycrafter"]),
                    points(fraction["difference"], signed=True),
                    f"{fraction['sigmas']:.1f}",
                    f"{points(fraction['tolerance'])} ({escape(fraction['tolerance_set_by'])})",
                    chip("variant" if variant else fraction["verdict"]),
                ]
            )
    return table(
        ["Point", "Quantity", "Zemax %", "RayCrafter %", "Δ points", "σ", "Tolerance", "Verdict"],
        rows,
        numeric={2, 3, 4, 5, 6},
    )


def z1_page(context: SiteContext) -> Page:
    """Z1: RayCrafter's Stage A against Zemax NSC, on the full grid."""
    comparison = context.read_json(f"{Z1_COMPARISON}/{Z1_REFERENCE_SET}/comparison.json")
    quick = context.read_json(f"{Z1_COMPARISON}/quick/comparison.json")
    settings = comparison["settings"]
    entries = context.log_entries
    failed = [p for p in comparison["points"] if p["verdict"] != "PASS"]
    depths, grid_rows = z1_grid_rows(comparison["points"])
    truncation, metas = z1_largest_truncation(context, Z1_REFERENCE_SET)
    worst = max(comparison["points"], key=lambda point: worst_ratio(point)[0])
    worst_value, worst_quantity = worst_ratio(worst)

    if failed or comparison["errors"] or comparison["not_done"]:
        failures = callout(
            f"{len(failed)} points fail",
            "<ul>"
            + "".join(
                f"<li>{escape(p['relative_folder'])}: {escape(p['failing'])}</li>" for p in failed
            )
            + "</ul>",
        )
    else:
        failures = callout(
            "No failures",
            f"<p>All {comparison['points_compared']} of {comparison['points_expected']} grid points "
            f"pass. The closest to its tolerance is {escape(worst['relative_folder'])}, "
            f"{escape(QUANTITY_LABELS.get(worst_quantity, worst_quantity))}, at "
            f"{worst_value:.2f} of the tolerance.</p>",
            kind="ok",
        )
    differences = callout(
        "Zemax-side differences (stated, not copied into RayCrafter)",
        "<ul>"
        + "".join(f"<li>{escape(d)}</li>" for d in comparison["zemax_side_differences"])
        + "</ul>"
        + f"<p>Largest power share cut off at the 4000-intersection cap, over {metas} points: "
        f"{truncation:.2%}.</p>",
        kind="warn",
    )
    limits = callout(
        "What this comparison cannot see",
        "<p>Z1 has no total internal reflection in its stack, so it does not test RayCrafter's TIR "
        "branch (Z2 and Z3 do).</p>"
        + more_detail(
            "<ul>" + "".join(f"<li>{escape(x)}</li>" for x in comparison["limits"]) + "</ul>"
        ),
        kind="info",
    )
    tolerance_text = (
        f"<p>Each fraction of the emitted light passes if |RayCrafter − Zemax| ≤ "
        f"max({settings['sigma']:g} × combined SE, {100 * settings['fraction_floor']:g} points); "
        f"each distribution if its Kolmogorov-Smirnov distance D ≤ max(D at "
        f"{settings['sigma']:g} σ, {settings['cdf_floor']:g}). The floors stop tiny real "
        "differences (Zemax's polarisation sampling and coverslip absorption, rays at the box "
        "edge) from failing a comparison made very precise by many rays.</p>"
        f"<p>RayCrafter: {settings['replicates']} replicates of the Zemax photon count, commit "
        f"<code>{escape(settings['raycrafter_commit'][:10])}</code>. OFA disc Ø"
        f"{settings['ofa_diameter_mm']:g} mm (a stand-in for the front surface's clear diameter) "
        f"at the in-focus water gap ({settings['in_focus_water_gap_at_depth_0_mm']:.4f} mm at "
        "depth 0).</p>"
        + cite(entries, "Z1 comparison tolerances", "Z1 scene follows", "Zemax output in git")
    )
    grid = table(
        ["Mode", "l_s (µm)"] + [f"{d} µm" for d in depths],
        grid_rows,
        numeric=set(range(1, 2 + len(depths))),
    )
    example = "fresnel_ls_048.95um_depth_1000um.png"
    body = "\n".join(
        [
            section(
                "verdict",
                "Verdict",
                f"<p>{chip(comparison['verdict'])} Set <code>{escape(comparison['set'])}</code>: "
                f"{comparison['points_compared']} grid points (2 Fresnel modes × 3 l_s × 7 depths), "
                f"{comparison['points'][0]['zemax_rays_launched']:,} Zemax rays each. Compared: the "
                "escape fraction, the share inside the NA 0.95 cone and through the objective's "
                "front aperture, and the radius and angle distributions of the escaping light.</p>"
                + failures
                + differences
                + limits,
            ),
            section(
                "grid",
                "Every point: worst difference over tolerance",
                "<p>Each cell is the point's largest |difference| / tolerance over its five "
                "statistical tests (1 or more fails; hover for which test).</p>"
                + grid
                + figure(
                    context.copy_figure(f"{Z1_COMPARISON}/{Z1_REFERENCE_SET}/{example}"),
                    "One point in full (fresnel, l_s 48.95 µm, 1000 µm, the deepest and most "
                    "scattered): CDFs and fractions. Every point's plot is in "
                    + source_link(f"{Z1_COMPARISON}/{Z1_REFERENCE_SET}")
                    + ".",
                    "Z1 comparison plot for one grid point",
                ),
            ),
            section("tolerances", "Tolerances and why", tolerance_text),
            section(
                "numbers",
                "The numbers",
                drilldown(_z1_point_table(comparison["points"]), "Every fraction, every point")
                + f"<p>Earlier set <code>quick</code> ({quick['points_compared']} points, l_s 97.9 "
                f"µm, depths 0 and 400 µm): {chip(quick['verdict'])}. Reports: "
                + source_link(Z1_COMPARISON)
                + ".</p>",
            ),
        ]
    )
    return Page(
        file_name="z1.html",
        raycrafter_commits=(settings["raycrafter_commit"],),
        title="Z1: Stage A against Zemax NSC",
        eyebrow="Zemax run Z1",
        heading="Z1: the scattering sample against Zemax",
        lede=(
            f"Issue {issue_link(32)}. RayCrafter's Monte Carlo (Stage A: the tissue, coverslip "
            "and water only) against OpticStudio's non-sequential Henyey-Greenstein scatter, the "
            "same photons counted on both sides."
        ),
        body=body,
    )
