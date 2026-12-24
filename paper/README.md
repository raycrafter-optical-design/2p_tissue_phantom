# paper/

Values from Zinter & Levene (2011), *Maximizing fluorescence collection efficiency in
multiphoton microscopy*, Opt. Express 19(16):15348 (open access, PMC3482884). Digest:
`scattering_plan.md` section 1 (outside this repo; the full text is beside it). The paper is CC
BY-NC-ND: quote short passages, never commit the text.

- `zinter_levene_2011_digitised.json`: Figs 5a, 5b, 6b, 6c and 7b. **All figure values are
  digitised by eye, with an uncertainty of about +-1-2 percentage points** (`"digitised": true`,
  `"uncertainty_points": 2`); label them as digitised wherever shown. Ranges are kept as
  `y_low`/`y_high` (or `x_low`/`x_high`); blank cells in the source tables are omitted.
  Each entry states its normalisation (fraction of all emitted light, or of OBA light).
- `zinter_levene_2011_setup.json`: Monte Carlo set-up, collection path, configurations, phantom
  recipe and Table 1. Each value is tagged `stated` (in the paper), `derived` (computed) or
  `assumed` (not in the paper: our choice, or a catalogue value). Also:
  - every `stated` value has a verbatim `quote` and its `section` (`X_provenance` goes with
    `X_quote` and `X_section`); a unit test checks this;
  - `audit`: what the reproduction does about each statement (`same`, `different`, `ambiguous`).
    **Update it when the reproduction changes**;
  - `not_stated`: what the paper leaves out, and what the reproduction does;
  - `text_results`: numbers the text gives for its figures. `phantom_tools/paper_audit.py`
    compares them with the digitised values.

Load both with `phantom_tools.paper.load_digitised()` and `load_setup()`.
