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
| `phantom_tools/` | Python package: comparison scripts, page builder, Zemax scripts (added as the work goes) |
| `paper/` | Paper values as JSON (figures digitised by eye, set-up tagged stated/derived/assumed) and a README |
| `phantom_tools/paper.py` | Loaders for `paper/` and geometry helpers (`theta_f_deg()`, `non_scattering_fraction()`, `plano_convex_prescription()`) |
| `phantom_tools/olympus_patent.py` | Loads, builds (Optiland) and checks the Olympus 20×/0.94W prescription from US 6,501,603 B2 |
| `objectives/olympus_xlumplfln20xw/` | That prescription as printed in the patent, its stated values, corrections and glass substitutions (see its README) |
| `tests/test_unit/` | Fast tests on small synthetic data |
| `log.md` | Decisions and why |
| `CLAUDE.md` | Rules for coding agents and humans |

Work is tracked as GitHub issues grouped into milestones (one per work package). A website with
the models and their validations will be published from this repository.

## Set-up

```
export UV_PROJECT_ENVIRONMENT=~/uv_venvs/2p_tissue_phantom_mac   # keep the venv out of Dropbox
uv sync --extra dev
uv run pre-commit install
uv run pytest
```

## Licence

MIT. See `LICENSE`.
