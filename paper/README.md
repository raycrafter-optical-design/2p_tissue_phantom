# paper/

Values from Zinter & Levene (2011), *Maximizing fluorescence collection efficiency in
multiphoton microscopy*, Opt. Express 19(16):15348 (open access, PMC3482884). What the paper
states is recorded in `zinter_levene_2011_setup.json` and `zinter_levene_2011_audit.json`; the
full text is kept outside this repo
(`../Claude_collection_path_challenge/zinter_levene_2011_fulltext_PMC3482884.txt`). The paper is CC
BY-NC-ND: quote short passages, never commit the text.

- `zinter_levene_2011_digitised.json`: Figs 5a, 5b, 6b, 6c and 7b. **All figure values are
  digitised by eye, with an uncertainty of about +-1-2 percentage points** (`"digitised": true`,
  `"uncertainty_points": 2`); label them as digitised wherever shown. Ranges are kept as
  `y_low`/`y_high` (or `x_low`/`x_high`); blank cells in the source tables are omitted.
  Each entry states its normalisation (fraction of all emitted light, or of OBA light).
- `zinter_levene_2011_setup.json`: Monte Carlo set-up, collection path, configurations, phantom
  recipe and Table 1. Each value is tagged `stated` (in the paper), `derived` (computed) or
  `assumed` (not in the paper: our choice, or a catalogue value). Every `stated` value has a short
  `quote` and its `section` (`X_provenance` goes with `X_quote` and `X_section`). Quotes are
  verbatim from the plain-text copy, so subscripts are flattened (`gfluor`, `f1`); only the
  superscript of 5 x 10⁵ is restored. A unit test checks them against that copy where it exists
  (`ZINTER_LEVENE_FULLTEXT` gives its path).
- `zinter_levene_2011_audit.json`:
  - `rows`: what the reproduction does about each statement (`same`, `different`, or `ambiguous`
    where the paper can be read in more than one way). Names in braces are filled from the design
    code and results; **update the words and the status when the reproduction changes**;
  - `not_stated`: what the paper leaves out, and what the reproduction does;
  - `text_results`: numbers the text gives for its figures. `phantom_tools/paper_audit.py`
    compares them with the digitised values.

Load them with `phantom_tools.paper.load_digitised()`, `load_setup()` and `load_audit()`.
