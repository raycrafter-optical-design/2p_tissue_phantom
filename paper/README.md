# paper/

Values from Zinter & Levene (2011), *Maximizing fluorescence collection efficiency in
multiphoton microscopy*, Opt. Express 19(16):15348. Digest: `scattering_plan.md` section 1
(outside this repo).

- `zinter_levene_2011_digitised.json`: Figs 5a, 5b, 6b, 6c and 7b. **All figure values are
  digitised by eye, with an uncertainty of about +-1-2 percentage points** (`"digitised": true`,
  `"uncertainty_points": 2`); label them as digitised wherever shown. Ranges are kept as
  `y_low`/`y_high` (or `x_low`/`x_high`); blank cells in the source tables are omitted.
  Each entry states its normalisation (fraction of all emitted light, or of OBA light).
- `zinter_levene_2011_setup.json`: Monte Carlo set-up, collection path, configurations, phantom
  recipe and Table 1. Each value is tagged `stated` (in the paper), `derived` (computed) or
  `assumed` (our choice).

Load both with `phantom_tools.paper.load_digitised()` and `load_setup()`.
