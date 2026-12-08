# 2p_tissue_phantom

Scattering tissue phantoms for two-photon collection-path design.

This repository rebuilds the Monte Carlo model of
Zinter & Levene (2011), *Maximizing fluorescence collection efficiency in multiphoton
microscopy*, Opt. Express 19(16):15348, and validates it against the paper and against Zemax
OpticStudio (non-sequential mode). The model is then added to
[RayCrafter](https://github.com/raycrafter-optical-design/raycrafter), so that collection
paths can be scored with scattered light rather than ballistic light only.

In deep two-photon imaging most of the collected fluorescence has been scattered. It leaves the
objective's back aperture spread in position and angle, and a collection path that delivers
all of the ballistic light can lose much of the scattered light.

## Layout

| Path | What it holds |
|---|---|
| `phantom_tools/` | Python package: comparison scripts, page builder (added as the work goes) |
| `paper/` | Paper values as JSON (figures digitised by eye, set-up tagged stated/derived/assumed) and a README |
| `phantom_tools/paper.py` | Loaders for `paper/` and geometry helpers (`theta_f_deg()`, `non_scattering_fraction()`, `plano_convex_prescription()`) |
| `phantom_tools/olympus_patent.py` | Loads, builds (Optiland) and checks the Olympus 20×/0.94W prescription from US 6,501,603 B2 |
| `phantom_tools/patent_objective.py`, `patent_objective_forward.py`, `patent_objective_user_part.py`, `patent_objective_checks.py`, `patent_objective_glass.py` | The generic patent-objective pipeline (load, closure checks, apertures, `.zmx` and user part, checks in RayCrafter, nearest catalogue glass), driven by each objective's `objective.json`. The `olympus_*.py` modules are thin wrappers of it for the 20×; run `python -m phantom_tools.patent_objective <folder>` and the same for the others |
| `objectives/nikon_cfi75_lwd16xw/` | Nikon CFI75 LWD 16X W, Examples 1 to 3 of JP 2005-189732 A (Example 1 default), with the same files as the 20× (see its README) |
| `objectives/olympus_lumplfln40xw/` | Olympus LUMPLFLN40XW, Examples 1 and 2 of JP H08-292374 A (Example 1 default), with the same files (see its README) |
| `objectives/olympus_xlumplfln20xw/` | That prescription as printed in the patent, its stated values, corrections and glass substitutions, plus the forward `.zmx` files, the apertures (`apertures.json` inputs and variants, `apertures_embodiment4.csv` result) and the RayCrafter user part in `user_part/` (see its README) |
| `phantom_tools/olympus_forward.py` | The objective sample to back aperture with apertures: derivation of the clear semi-diameters from ray traces, edge thickness, collection by emitter distance |
| `phantom_tools/olympus_user_part.py` | Writes the `.zmx` files (Optiland, then RayCrafter's `load_zmx`/`save_zmx`) and the RayCrafter user part |
| `phantom_tools/olympus_forward_checks.py` | Checks the part in RayCrafter (EFL, NA, wavefront, back aperture helpers, collection); writes `forward_checks_output.txt` and `forward_checks_results.json` |
| `phantom_tools/zemax/` | Zemax scripts, run by a person on the Zemax PC: `z0_capability_check.py` (#31), `z1_sample_monte_carlo.py` (#32), `z2_sequential_trace.py` (#33) and `z3_end_to_end.py` (#34), and what they share: `scatter_layout.py` (scene, grid, paths), `scatter_scene.py` (builds the NSC scene), `scatter_trace.py` (NSC trace, ZRD reader tool), `zrd_reading.py` (reads a ZRD), `ray_csv.py` (the output format `compare_sample.py` reads), `zemax_session.py`. The comparison: `compare_sample.py` (`uv run compare-sample <set folder>`: Z1 output against RayCrafter's Stage A; report in `zemax_runs/z1_sample_only/comparison/<set>/`) `compare_stats.py` (statistics, tolerances), `compare_definitions.py` (metrics, bins, stated limits), `compare_report.py` (Markdown, JSON, plots). Z2 (#33): `z2_make_inputs.py` (Mac: RayCrafter's rays, `.zmx` and per-ray fates), `z2_sequential_trace.py` (Zemax: batch ray trace of every ray), `compare_sequential.py` (`uv run compare-sequential <set>`), `z2_layout.py` (designs, places, paths). Z3: `z3_layout.py` (grid, paths, geometry helpers), `z3_geometry.py` (writes `geometry.json` from the WP5 designs; Mac only), `z3_scene.py` (builds the NSC scene), `z3_zrd.py` (reads a Z3 ZRD), `z3_sequence.py` (which places each ray reaches, by RayCrafter's sequential test) and `compare_z3.py` (`uv run compare-z3 <set folder>`) |
| `phantom_tools/zemax/objective_dll_reference.py`, `objective_dll_plan.py` | Zemax reference for a virtual objective (#5): the MRC-LMB `ImmersionObjective.dll` set up with each objective's f, NA and n, single-ray checks (on-axis consistency, near-axis coma, whether the DLL reads each parameter, focus) and the reference set (`run_zemax.ps1 objective-dll`); the plan, values and checks are in `objective_dll_plan.py` (no Zemax). Output in `zemax_runs/objective_dll/` |
| `phantom_tools/reference_guard.py` | Pre-commit hook: files in `*_reference_output/` are only ever added |
| `RUN_ZEMAX_SCATTERING.md` | Exact commands for running the Zemax scripts |
| `zemax_runs/` | Zemax output: `z0_capability_check/`, `z1_sample_only/` and `objective_dll/` hold an append-only `Zemax_reference_output/` (ZRD files are not kept; Z1's `rays.csv.gz` files are too large for GitHub and are kept in Rob's Dropbox copy only, so `compare-sample` can only be re-run there); `z1_sample_only/comparison/<set>/` holds the comparison reports (JSON, Markdown, plots); `z2_sequential/inputs/<design>/` holds Z2's rays, `.zmx`, RayCrafter's fates and manifest, and `z2_sequential/` Zemax's output and comparison as for Z1; `z3_end_to_end/` holds Z3's inputs (`geometry.json`, `raycrafter_no_fresnel.json`), its append-only `Zemax_reference_output/` (the `.npz` ray files stay in Dropbox only) and `comparison/<set>/` |
| `reproduction/` | WP5 reproduction of the paper in RayCrafter (#28, #29): `zinter_levene_design.py` builds `zinter_levene_2011.raycrafter` (named designs; Lens 1 user part in `parts/`), `reproduce_zinter_levene.py` runs it and writes `results/` (JSON), `plots/` and the acceptance tables in `reproduction/README.md`; `acceptance.py` (the WP5 checks), `objective_transmission.py` (estimated surface transmission, #45), `plots.py` (one small-multiple figure per paper figure with residuals and verdicts, and the checks overview `plots/<mode>_overview.png`, #70) |
| `phantom_tools/site/` | The website builder (#39): `build_site.py` writes every page into `docs/` from the committed outputs; `frame.py` (page frame, HTML helpers), `style.css` (the evaluation pages' look, copied), `decision_log.py` (reads `log.md`), `pages_overview.py` (landing, model, assumptions), `pages_reproduction.py`, `pages_sample.py` (Z0, Z1), `pages_paths.py` (Z2, Z3, objective DLL, patent objectives), `pages_user_designs.py` (WP7, from `user_designs/results.json` once it exists), `evaluation_snapshot.py` (writes `data/evaluation_objectives.json` from a local `evaluation` checkout), `link_check.py` |
| `docs/` | The generated website (GitHub Pages from `main` `/docs`). Do not edit by hand: rebuild (see "Website") |
| `user_designs/` | WP7 (#35, #36): Rob's collection paths under scattering. `designs.py` writes `*_scattering.raycrafter` copies of `Claude_collection_path_challenge/ballistic_collection`'s projects (coverslip, focus, H7422 recess, Ø12 back-aperture variants) with the follow-ups of `follow_ups.py` (grid searches; `probe_l2_range.py` checks beyond the range); `score_designs.py` runs every design at every depth and writes `results/wp7_<mode>.json`; `report.py` writes `report/` (tables, figures) and `results.json` (read by the WP8 site) |
| `tests/test_unit/` | Fast tests on small synthetic data |
| `log.md` | Decisions and why |
| `CLAUDE.md` | Rules for coding agents and humans |

Work is tracked as GitHub issues grouped into milestones (one per work package).

## Website

The pages (model, paper reproduction, every Zemax run, user designs, assumptions and decision
log) are built locally and committed in `docs/`; GitHub Pages serves `main`'s `/docs` folder.

```
env -u VIRTUAL_ENV uv run --extra dev python -m phantom_tools.site.build_site
env -u VIRTUAL_ENV uv run python -m phantom_tools.site.link_check docs
# optional, refreshes the patent objectives' status from a local evaluation checkout:
env -u VIRTUAL_ENV uv run python -m phantom_tools.site.evaluation_snapshot ../evaluation
```

## Set-up

```
export UV_PROJECT_ENVIRONMENT=~/uv_venvs/2p_tissue_phantom_mac   # keep the venv out of Dropbox
uv sync --extra dev
uv run pre-commit install
uv run pytest
```

## Licence

MIT. See `LICENSE`.
