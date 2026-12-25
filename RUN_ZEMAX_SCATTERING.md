# Running Zemax for the scattering validation (Z0 to Z3)

Two scripts in `phantom_tools\zemax\`, both uv single-file scripts on ZOSPy (OpticStudio 2024 R1.03,
ZOSPy 2.2.0), modelled on evaluation's `make_zemax_reference.py`. **Z0 has passed** (Rob's fifth run,
`zemax_runs\z0_capability_check\Zemax_reference_output\20261207_160727\`): `failed_probes` is empty, the
tissue's top face is 2, the sides and bottom absorb, the energy budgets close in both modes, no ray
reaches the 4000-intersection cap, and the interface energy is what each mode means (see "What a
clean Z0 shows"). **Z1 has passed** (7 to 8 December 2026: 42 of 42 grid points,
`zemax_runs\z1_sample_only\comparison\rays100000\comparison.md`). Nothing needs setting or saving by
hand in OpticStudio.

Close any OpticStudio window first (the script uses a licence seat), wait for Dropbox to finish, then
in PowerShell:

Use the wrapper `run_zemax.ps1` at the repository root. It works from **any** folder, because it moves
to the repository root itself and runs the script with `uv run --script`. That way uv installs only
ZOSPy and numpy, in its own cache outside Dropbox:

```
$R = "C:\Users\Rob Campbell\UCL Dropbox\Rob Campbell\work\Projects\2026_RayCrafter\2p_tissue_phantom"
& "$R\run_zemax.ps1" z0 --check
```

Do not run `uv run ...` by hand from another folder. If uv cannot find the script it builds the whole
repository instead (RayCrafter from GitHub, which needs git) and creates a `.venv` inside Dropbox. If a
`.venv` folder appears in the repository, delete it.

If PowerShell refuses to run the wrapper ("running scripts is disabled"), run this once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 1. Z0: the capability check (issue #31), about 5 to 10 minutes

```
& "$R\run_zemax.ps1" z0 --check      # 1. connects, prints licence edition, stops
& "$R\run_zemax.ps1" z0 --list       # 2. the probes (no Zemax needed)
& "$R\run_zemax.ps1" z0              # 3. all probes
```

Go on only if the step before worked. `uv` installs what is needed the first time, in an environment
of its own. Step 3 ends with a "Z0 summary" of about a dozen lines (licence, NSC, the Henyey-Greenstein
DLL and its parameter names, Sobol, batch ray trace, which ZRD reader worked, the model-glass index,
the tissue cube's top face, and for each mode whether OpticStudio's energy at the interfaces is what
the mode is assumed to mean).
**Send back that printout and wait for Dropbox**. What a clean Z0 shows, in the summary:

- `mode_mapping_confirmed` is `True` for both modes (`mapping_problems` is empty). Z0's fifth run
  had `fresnel` False until the verdict allowed for N-BK7's absorption (below). A segment's hit
  object and flags describe where it ends, so an event is a segment and the children that start
  there. For `fresnel` the children of every interface hit sum to the parent's power (1.000000) and
  some hits have two children (the reflected one about 0.0042 at tissue/N-BK7 and N-BK7/water near
  normal incidence). OpticStudio drops a child below its Minimum Relative Ray Intensity (1e-6 of the
  ray's power), so an event may lose up to that much; the verdict allows a deficit of twice that and
  `events_below_cutoff` counts them. The coverslip's N-BK7 also absorbs in `fresnel` mode: about
  2.0e-4 per mm (Schott's data sheet: internal transmittance 0.994 at 500 nm and 0.996 at 546 nm over
  25 mm), so a child that crosses the 0.1 mm coverslip at up to 61 degrees (0.21 mm of glass) loses
  about 4e-5 of its power. The verdict allows twice the data sheet's absorption over each child's path
  in the glass, in addition to the cutoff; `events_short_in_glass` counts the events and
  `implied_absorption_per_mm_median` / `_max` give what they imply (the median should be near 2e-4).
  In `no_fresnel` mode nothing is absorbed (every child has its parent's power). A bigger deficit fails,
  with the worst events listed in `interfaces_without_scattering` (`worst_events`). For `no_fresnel` every hit has one
  child with the **full** power (1.000000); 0.996 would mean OpticStudio keeps the weight T and
  discards the reflection, which is not RayCrafter's `fresnel=False`.
- `detector_hits_downward` is 0 for both modes (the absorbing detector sees no light coming back
  down), and `rays_with_multiple_detector_hits` is 0 for `no_fresnel`.
- `model_glass_index_read_back` is 1.335 (the tissue model glass, set by the script; water is a separate
  1.33588), and `get_index_works` is `True`. If it is `False`, the indices come from Snell's law
  instead: `n_bk7_by_snell` is 1.52016 (within 0.00005) and `model_glass_by_snell` gives each glass
  its target within 0.00005.
- `hg_parameter_names_by_base` shows `Transmission, g` under base 0 (the one used: `hg_parameter_base_used`
  is 0). The mean free path is set by the DLL's `MeanPath` property, not a parameter.
- `zrd_reader_used_by_snell_probe` is `properties` or `tuple` (the ZRD reader that worked), and the
  scene probes (`tissue_faces`, `zrd_reader`, `truncation`, `scene_trial`) no longer fail with "did not
  take its position or InsideOf".
- `trace_cap` is 4000: OpticStudio caps the intersections per ray at 4000 and a bulk scatter counts as
  one. `truncated_fraction_deepest_shortest` is the share of rays cut by it for the deepest source
  (1000 µm) at the shortest l_s (48.95 µm), per mode; `truncation_estimate` is a rough random-walk
  figure (about 9 %; the measured fraction was far lower, so the estimate is too high) to compare with.
  A fraction above a few percent would mean Z1's deep points lose their longest paths; see "The scene".
- `tissue_top_face` is 2 (the Back Face) and `tissue_faces_error` is None; `scene_trial_left_the_scene`
  is about 0.001 or less for both modes (the sides and bottom absorb; the run 20261207_160727 had
  0.0005 and 0.0010, a few rays that leave sideways past the detector's edge), and `hit_faces_by_object` shows
  face numbers other than 0 (the basic ZRD format does not record them; Z0 and the interface
  probe read the full format). The energy budget in `scene_trial` closes: `unaccounted` is within 0.001 of zero for both modes,
  and `ended_at_object_*` is not a second copy of `detector` and `left_the_scene`.

Everything is also in

```
zemax_runs\z0_capability_check\Zemax_reference_output\<date_time>\   probe.json  run.json  run.log
```

A probe that fails is recorded and the rest still run (the names of the failed ones are listed at the
end; tracebacks are in `run.log`). To repeat one probe: `--only zrd_reader` (names from `--list`).

## 2. Z1: the sample-only Monte Carlo (issue #32)

Start with the short run (about 30 minutes, 25 to 45: 4 grid points of 50 000 rays and two
interface probes; most of it is Python reading the ZRD at about 40 000 segments a second):

```
& "$R\run_zemax.ps1" z1 --quick --list    # 1. what it will do (no Zemax)
& "$R\run_zemax.ps1" z1 --quick           # 2. the short first run
```

(From the repository root the same run is `uv run --script phantom_tools\zemax\z1_sample_monte_carlo.py --quick`.)
It writes, under `zemax_runs\z1_sample_only\Zemax_reference_output\quick\`, for each mode and point
`<mode>\ls_<l_s>um\depth_<d>um\` with `rays.csv.gz`, `meta.json`, `scene.zmx`, `run.json` and `run.log`,
for each mode `interface_probe\<mode>.json`, and in `zemax_runs\z1_sample_only\sessions\` the session's
log and summary. The ZRD itself goes to a temporary folder (2 to 3 GB at most for the fresnel point at 400 µm)
and is deleted after reading.

At the end it lists every run that failed and every warning (both are also in each run's `run.json`;
tracebacks in `run.log`). One failed run does not stop the others. Wait for Dropbox, then hand over
`zemax_runs\z1_sample_only\Zemax_reference_output\` (a failed run is kept in `zemax_runs\z1_sample_only\failed_runs\`, outside the reference output).

The short run ends by printing the projected time and disk use of the full grid, scaled from what it
measured (rough: the deepest points may take longer). **Send that line back too**; Rob decides from it
whether to run the full grid, which the agent then confirms looks right:

```
& "$R\run_zemax.ps1" z1 --list
& "$R\run_zemax.ps1" z1 --zrd-dir D:\zrd_scratch
```

`--zrd-filter hits` (save only rays that reach the detector) is available but is not the default: with
no absorption nearly every ray reaches the detector, so it saves little, and the energy budget check
is switched off with it. The full grid is 3 scattering lengths x 7 depths x 2 modes = 42 runs of
5 x 10^5 rays. A run that is
already done is skipped, so an interrupted session is simply started again with the same command.
`--overwrite` runs points again: the old output is moved to `zemax_runs\z1_sample_only\superseded\`
first, nothing is deleted. Each session's log and summary go to `...\sessions\`.
Time for the full grid, from Z0's fifth run (2000 rays at l_s 97.9 µm, depth 400 µm): the trace takes
about 2.5 s per 2000 rays and the ZRD read about 40 000 segments a second; `fresnel` gives about 550
segments a ray, `no_fresnel` about 85 (more at shorter l_s and greater depth). At 5 x 10^5 rays one
`fresnel` run is then an hour or several, one `no_fresnel` run 15 to 40 minutes, so the whole grid is
**days** (very roughly 2 to 4), and a `fresnel` ZRD is 10 to 25 GB. The short run's printed projection
replaces this guess. If it is too long, run the grid in pieces (`--mode`, `--ls`, `--depths`) or with
fewer rays (`--rays`); the reading, not Zemax's trace, is the cost.
Keep the ZRD scratch folder **outside Dropbox** (the unfiltered ZRD of one deep run can be gigabytes).
With `--zrd-dir` the scene is saved there too and OpticStudio writes the ZRD beside it; without it a
temporary folder is used and deleted after reading. A ZRD is never written into the run's folder.

### Testing the fast ZRD reader (about 10 minutes, when Zemax is free)

Reading the ZRD, not the trace, is what takes the time (2.5 hours for one fresnel point of
100 000 rays at l_s 48.95 µm). The `block` reader does the same reading in compiled .NET code. Run
this once; it reads one small ZRD both ways, checks that the two agree and prints the speed-up:

```
& "$R\run_zemax.ps1" z1 --mode fresnel --ls 48.95 --depths 0 --rays 2000 --skip-interface-probe --zrd-reader block --compare-readers
```

Look for the line `readers: block ... s, properties ... s (...x); agree: True`. If it says `False`
or the run fails, send `zemax_runs\z1_sample_only\failed_runs\` (or the run's `run.log`). Once it
has agreed, `--zrd-reader auto` (the default) uses `block` first and falls back to the old reader
if it cannot be compiled.

### What each Zemax mode is in RayCrafter

| Zemax mode (folder) | NSC ray trace settings | RayCrafter |
|---|---|---|
| `fresnel` | Split NSC Rays **on**, Use Polarization **on**, Scatter NSC Rays on | `fresnel=True`: analogue Fresnel at the tissue top, reflected photons go back into the tissue and keep scattering |
| `no_fresnel` | Split NSC Rays **off**, Use Polarization **off**, Scatter NSC Rays on | `fresnel=False`: no partial reflection (full-weight transmission), total internal reflection still reflects |

Splitting off with polarisation on is not run: the transmitted ray would keep weight T and the
reflection would be discarded, which matches neither RayCrafter mode. The settings actually read back
from OpticStudio are in each run's `run.json` (`nsc_trace_settings_read_back`) and `meta.json`.

### What is in a run's folder

`<set>\<mode>\ls_<l_s>um\depth_<d>um\` holds `rays.csv.gz` (every ray segment that reached the
detector in the water, plus the segments that entered the coverslip through its bottom face so that
positions at the tissue top can be compared; columns, `hit_object` and `hit_face` in
`phantom_tools\zemax\ray_csv.py`), `meta.json` (settings, counts, an energy budget, the escape
fraction as Zemax gave it), `scene.zmx` (the scene as traced), `run.json` and `run.log`. `<set>` is `quick`, `full` or `rays<N>`. Each mode also has `interface_probe\<mode>.json`:
what OpticStudio does to a ray's energy at each interface (children per hit, their power as a
fraction of the parent's) with a verdict (`mapping_verdict`) on whether that is what the mode is
assumed to mean. A mode whose verdict is not "ok" is reported as a failure at the end of the session.

### The scene (all by script)

A 10 mm cube of index 1.335 with Henyey-Greenstein bulk scatter (mean path l_s in the grid
{48.95, 73.43, 97.90} µm, g = 0.9254, no absorption) under a 0.1 mm N-BK7 coverslip (index read back
and required to be 1.52016, RayCrafter's at 520 nm) and then water (index 1.33588 at 520 nm,
RayCrafter's WATER; `--water-index` changes it), an **absorbing** Detector Rectangle in the water
0.02 mm above the coverslip (a detector with no material is transparent), and an isotropic 520 nm Source Volume
Rectangle (0.1 x 0.1 x 0.001 mm) of 5 x 10^5 rays, Sobol sampling, whose **top face is at depth d**
(as RayCrafter's emitter `depth_um`; its centre is therefore 0.5 µm deeper). The NSC limits that
would cut scattered rays short are raised (maximum segments and intersections 100 000, minimum
relative ray intensity 1e-6, absolute 0), and `SimpleRaySplitting` is switched off. OpticStudio caps the
intersections per ray at 4000 whatever is asked (Z0 found this, and that a bulk-scatter event counts as
an intersection): a ray that scatters more often is cut off. Z1 counts these rays and records them in
`meta.json` under `truncation` (a warning, not a failure); the escape fraction is then low by about
that share of the power. Z1 stops if a cap reads back below 1000 (OpticStudio's defaults are 100 and
500; a low value means a setting did not take). A path is compared with the cap, not a ray's whole
split tree, so the `fresnel` figure counts only paths that really reached it. The values
before and after are recorded in each run's `meta.json`.

The cube's **sides and bottom are absorbing**: RayCrafter loses a photon that leaves by them, and in
air they would reflect it back in (Fresnel, and total internal reflection beyond 48.5 degrees). OpticStudio
gives a Rectangular Volume three faces for these settings (Z0 saw them): 0 Side Faces, 1 Front Face
(at the object's z: the bottom, -10 mm), 2 Back Face (the top, z = 0, touching the coverslip). The
top stays open; it is found by its name. It cannot be tested by absorbing it: it is coincident with
the coverslip's front face, where the later object in the editor (the coverslip) is expected to
govern, and Z0's fourth run saw no change in the flux from absorbing it. Z1 checks instead, with
scattering off, that the cube in air loses light to air (`left_the_scene`) and that with every face
but the top absorbing it loses almost none (`--tissue-top-face N` skips this). Absorbing the sides
alone, or the bottom alone, gave the same detector flux (0.4945 W): the 0.0215 W above the upward
0.4945 W is light that reflects off both and returns up, so either removes it. A run also fails if
more than 0.1 % of the power leaves into air.

Zemax-side differences, for Rob to decide on (not copied): each Zemax ray carries a definite random
polarisation where RayCrafter uses the s/p mean (equal in expectation). RayCrafter's Stage A now traces the
coverslip/water face and the repeated reflections inside the coverslip too (raycrafter#317, #32).

## 3. Z2: RayCrafter's scattered rays through the sequential designs (issue #33), about 10 to 15 minutes

Every ray RayCrafter's Stage A let out of the tissue is traced one by one through three designs in
sequential mode (batch ray trace `CreateDirectUnpol`, real x, y, z, L, M, N from the object surface,
which is on the source plane), and its fate is compared with RayCrafter's. The rays and `.zmx` files
are already in `zemax_runs\z2_sequential\inputs\` (made on the Mac); nothing else is needed.

```
& "$R\run_zemax.ps1" z2 --list                  # 1. the three designs and their ray counts (no Zemax)
& "$R\run_zemax.ps1" z2 --check                 # 2. connects, loads the Optimised design, checks a ray starts on surface 0
& "$R\run_zemax.ps1" z2 --quick                 # 3. 2000 rays a design, also traced to every surface: a few minutes
& "$R\run_zemax.ps1" z2 --quick --glass model   # 4. the same with every glass a model glass of RayCrafter's index
& "$R\run_zemax.ps1" z2                         # 5. every ray (47 759, 47 759, 35 343), a few minutes
& "$R\run_zemax.ps1" z2 --glass model           # 6. the same, model glass
```

**Run all six in the same session, whatever the earlier ones show** (only stop if step 2 fails): the
two glass settings go to separate sets (`quick` and `quick_model_glass`, `full` and
`full_model_glass`), so nothing is overwritten, and with both the comparison can tell a glass-data
difference from a tracing one after the licence has ended. `--check` writes its log, with any
traceback, to `zemax_runs\z2_sequential\sessions\check_<time>.log`.

Each prints, per design, a line `N rays: C clear, V vignetted, M missed a surface, T TIR` and a line
`first stopping surface as RayCrafter's: P% (D rays differ)` (Zemax's first stopping surface against
RayCrafter's first lost surface, ray by ray; near 100 % is right, a few tenths of a percent at aperture
edges is expected). RayCrafter
has **clear** (reaching the image surface) **459, 367, 258** for `--quick` and **11 176, 8 800, 4 574**
for the full run (zinter_optimised, zinter_lens2_only, paraxial_design1); a few rays either way at
clear-aperture edges are expected, hundreds are not. Output, per design:
`zemax_runs\z2_sequential\Zemax_reference_output\<quick|full>\<design>\` with `traced_rays.csv.gz`
(every ray's raw result), `per_surface.npz` (every ray at every surface for the quick sets; otherwise the
rays stopped by an error and not vignetted: position, direction and codes), `system.json` (each surface as Zemax read it, with its index beside
RayCrafter's), `run.json` and `run.log`; the session's log in `zemax_runs\z2_sequential\sessions\`.
A failed design is kept in `failed_runs\` and does not stop the others (if copying into Dropbox
fails, the log says which temporary folder still holds the output); a done design is skipped, so
after a fix the same command runs only what is missing (`--overwrite` redoes, moving the old output to
`superseded\`). **Send back the printout and wait for Dropbox**; the agent then runs
`uv run compare-sequential quick quick_model_glass full full_model_glass` on the Mac.

**Rerun after 2026-12-08 (a minute or two each).** The first full sets did not trace every lost ray
surface by surface, so for a few hundred rays per design the surface where Zemax stopped them is
unknown. Zemax's error code says what went wrong (2: the ray missed a surface, 3: total internal
reflection), not where; the place comes from the vignetting code or the per-surface trace. Runs now
trace every ray stopped by an error (and not vignetted) to each surface, and the "first stopping
surface as RayCrafter's" line printed on Windows uses that trace, so it should read near 100 %. Run

```
& "$R\run_zemax.ps1" z2 --rays 50000
& "$R\run_zemax.ps1" z2 --rays 50000 --glass model
```

which write new sets `rays50000` and `rays50000_model_glass` (every ray of each design), then
`uv run compare-sequential rays50000 rays50000_model_glass` on the Mac.

**What counts as a pass** (per design): the place each ray ends (stopped in front of the objective, at
its front surface, inside it, at each element behind it, the image plane, beside the detector, or on
it) agrees for at least **99.5 %** of the rays, and the share on the detector differs by at most
**0.5 points**. RayCrafter's detector shares: 0.2008, 0.1808 and 0.1227 (full; quick 0.1950, 0.1825,
0.1225).

If something goes wrong:

- **"start-surface check"** fails: Zemax does not start the rays on surface 0 as assumed. Send the
  printout; nothing else can be trusted until it passes.
- **"Zemax had no index for the glass of surfaces ..."** (a warning, not a failure): an old Ohara
  name (SSL2, FPL53, BPM4, PBM2Y) is missing from Zemax's catalogue, and a model glass with
  RayCrafter's index at the wavelength stands in. Steps 4 and 6 use such model glasses everywhere.
- **"indices differ from RayCrafter's"** (a warning): `system.json` lists each surface's two indices.
- Anything else `FAILED`: send that design's `run.log` from `failed_runs\`.

The Cousa designs are not in Z2 yet (see `log.md`, 2026-12-08).
## 4. Z3: the whole system end to end (issue #34)

`z3_end_to_end.py` builds Zinter & Levene's whole system in non-sequential mode and traces it: Z1's
sample (l_s 97.9 µm only) with the water up to the objective, the Olympus 20x objective, the
dichroic's clear aperture, Lens 1, Lens 2, the H7422 recess and the photocathode. Everything behind
the water is read from `zemax_runs\z3_end_to_end\geometry.json`, which is RayCrafter's own WP5
designs (so both programs trace the same system). The objective is refocused on the emitter at
each depth, as in WP5. **Z3 has passed**, on the rays that pass every lens in order: the short run,
Optimised and Lens 2 only on 8 December 2026, the other three layouts on 24 December (30 of 30 points,
`zemax_runs\z3_end_to_end\comparison\full\comparison.md`). To run it again, first the short run
(about 5 to 15 minutes: 2 configurations x depths 0 and 1000 µm x 50 000 rays):

```
& "$R\run_zemax.ps1" z3 --quick --list    # 1. what it will do (no Zemax)
& "$R\run_zemax.ps1" z3 --quick           # 2. the short first run
```

Each point prints one line, e.g. `OFA 23.31±0.19 (RC 23.26); OBA ...; Detector ...`: Zemax's share
of all the emitted light at each place (percent, ± its standard error) and, in brackets,
RayCrafter's in the same mode (`zemax_runs\z3_end_to_end\raycrafter_no_fresnel.json`). **The quick
run is good** if every point completes and each Zemax number is within about 1 point of RayCrafter's
(at 50 000 rays the error is about 0.2 points). RayCrafter expects, in percent of the emitted light:

| Point | OFA | OBA | Dichroic | Lens 1 | Lens 2 | Detector |
|---|---|---|---|---|---|---|
| optimised, 0 µm | 23.3 | 18.3 | 18.3 | 18.2 | 18.2 | 10.7 |
| optimised, 1000 µm | 27.5 | 10.9 | 10.8 | 10.6 | 10.6 | 6.3 |
| lens_2_only, 0 µm | 23.3 | 18.3 | 18.3 | — | 16.5 | 16.4 |
| lens_2_only, 1000 µm | 27.5 | 10.9 | 10.8 | — | 5.2 | 4.7 |

It ends with the projected time of the full grid. **Send that line and the printout back**, wait for
Dropbox, then run the full grid (12 runs of 5 x 10^5 rays; very roughly 1 to 3 hours, the projection
replaces this guess):

```
& "$R\run_zemax.ps1" z3 --list
& "$R\run_zemax.ps1" z3
```

A run that is done is skipped, so an interrupted session is started again with the same command; a
failed run is kept in `zemax_runs\z3_end_to_end\failed_runs\` and the others go on. The three other
Fig. 6c configurations (HC125, Lens 1 only, No lenses) were run on 2026-12-24 (#111) with
`z3 --configs "hc125,lens_1_only,no_lenses"` (18 runs; all pass). In PowerShell a list with commas
must be in quotes, or the names arrive as one argument. `--zrd-dir D:\zrd_scratch` keeps the ZRD files outside Dropbox (by default they
go to a temporary folder and are deleted after reading).

**The other two phantoms (#111, for Fig. 5b's tail).** `--scattering-length 50` or `75` runs the same
scene with the paper's l_s 48.95 or 73.43 µm and writes to a set of its own (`full_ls50`,
`full_ls75`). No RayCrafter values are printed beside these (the reference file is for l_s 97.9).
Four runs, the Optimised path at 0 and 1000 µm:

```
.\run_zemax.ps1 z3 --scattering-length 50 --configs optimised --depths "0,1000" --list
.\run_zemax.ps1 z3 --scattering-length 50 --configs optimised --depths "0,1000"
.\run_zemax.ps1 z3 --scattering-length 75 --configs optimised --depths "0,1000"
```

**A good run:** each point completes, and the OFA and OBA shares are within about 1.5 points of
RayCrafter's WP5 values (`reproduction/results/zinter_levene_full.json`; those have Fresnel loss
at the tissue surface, which Z3's mode has not, so they are not a strict test):

| l_s | Depth | OFA | OBA |
|---|---|---|---|
| 50 | 0 µm | 30.3 | 22.8 |
| 50 | 1000 µm | 34.3 | 10.1 |
| 75 | 0 µm | 26.9 | 20.3 |
| 75 | 1000 µm | 30.3 | 10.5 |

The Fig. 5b analysis is done on the Mac from `rays.npz` and `segments.npz`.

**Output**, in `zemax_runs\z3_end_to_end\Zemax_reference_output\<set>\<configuration>\depth_<d>um\`:
`meta.json` (each place's share with its standard error, the losses by surface, the geometry and
every setting read back), `rays.npz` (each saved ray: how far it got, its power, and where it
crossed the OFA, the OBA and the dichroic plane), `segments.npz` (every saved ray's segments from
the water on: the raw data, so that nothing needs Zemax again), `scene.zmx`, `run.json`, `run.log`.
The `.npz` files stay in Dropbox (not in git): about 100 to 200 MB a run in the full grid.

**How it works** (details in `z3_scene.py` and `z3_sequence.py`; decisions in `log.md`):

- Mode `no_fresnel` only (Split NSC Rays and Use Polarization off): RayCrafter's objective and
  collection path are geometric, with no surface loss. The comparison runs RayCrafter's WP5
  set-up with `fresnel=False` to match.
- Each lens is an NSC Standard Lens with a model glass of RayCrafter's index at 520 nm (read back
  with `GetIndex`). **The scene has no stops**: a ray *reaches* a place if, from the objective's
  front face on, it met every surface of the sequential design in order, each inside its clear
  semi-diameter. This is RayCrafter's own test, applied to each ray's path from the ZRD; a test
  checks it against RayCrafter's trace ray by ray.
- The water's sides and top are absorbing beyond the objective's front face (RayCrafter loses that
  light). If no light gets through the objective, the run fails and suggests `--water-top open`
  (a diagnostic only: the comparison gives such points no verdict).
- The ZRD keeps only rays that enter the objective (filter `H5|H6`); if that saves no ray, the
  point fails in the same way.
- The ZRD is read by a compiled C# loop; if that fails (while compiling or while reading), the
  point is read again in Python with a warning. If a run still fails in the reader, add
  `--zrd-reader properties` (the Python reader only; slower, perhaps 5 to 10 times).

**Comparison** (on the Mac, by the agent): `uv run compare-z3 zemax_runs/z3_end_to_end/Zemax_reference_output/full`
writes `zemax_runs/z3_end_to_end/comparison/full/` (Z1's test per place: `|RayCrafter - Zemax| <=
max(4 x combined SE, 0.5 points)`; the paper's digitised Figs 6b and 6c are reported beside, with
no verdict).

### Z3 with the square photocathode (issue #111): two runs, about 5 minutes

**Run on 2026-12-25: PASS, nothing to do.** Both runs finished and every place agrees with RayCrafter
(`zemax_runs\z3_end_to_end\comparison\full_square\comparison.md`; session
`zemax_runs/z3_end_to_end/sessions/full_square_20261225T144556Z.json`). Zemax's square detector and
the test on the paths agree for every ray in the square. The optional 24-run set below has not been run.

The paper's photocathode is a 5 x 5 mm square, and since #110 the primary designs have it; Z3's
earlier runs had the Ø5 mm disc. The square applied on the Mac to the rays Zemax traced with the
disc scene agrees with RayCrafter at all 24 points
(`zemax_runs\z3_end_to_end\comparison\square_on_disc_rays\square.md`). That does not use Zemax's
own square detector. These two runs do, and test only that: a Detector Rectangle with 2.5 mm
half-widths catches the same rays as the test on their paths. To run them again:

Close OpticStudio, wait for Dropbox, then in PowerShell:

```
cd "C:\Users\Rob Campbell\UCL Dropbox\Rob Campbell\work\Projects\2026_RayCrafter\2p_tissue_phantom"
.\run_zemax.ps1 z3 --cathode square --configs optimised --depths "0,1000" --no-segments --check
.\run_zemax.ps1 z3 --cathode square --configs optimised --depths "0,1000" --no-segments --list
.\run_zemax.ps1 z3 --cathode square --configs optimised --depths "0,1000" --no-segments
```

- **`--check`** ends with a line that has `Non-sequential mode: ok. Nothing was written.`
- **`--list`** (no Zemax) starts with `Set 'full_square': 500000 rays per run, 2 runs` and its last
  line is `2 of 2 runs to do.` If it says anything else, stop and send it.
- **The runs** take a minute or two each. If they are interrupted, give the same command again: a
  finished run is skipped.
- `--no-segments` keeps the output small (about 10 MB a run instead of 130 to 240 MB), but
  `compare-z3 --recompute` cannot be used on these runs.

Each run prints Zemax's shares (percent of all the emitted light, ± standard error) with RayCrafter's
in brackets, `(RC ...)`. **A pass:** it ends with `Runs: 2. Failed: 0.`, there is no warning that
Zemax's square detector and the test on the paths disagree, and every number is within about 0.5 of
the one in brackets (table below). A run fails by itself if the two disagree for more than 0.1 % of
the rays in the square. **Send the printout back and wait for Dropbox.** The verdict comes from the
Mac (without the two options it reports INCOMPLETE):

```
uv run compare-z3 zemax_runs/z3_end_to_end/Zemax_reference_output/full_square --configs optimised --depths 0,1000
```

It writes `zemax_runs/z3_end_to_end/comparison/full_square/` and leaves `comparison/full/` as it is.
The test is Z3's: max(4 x combined standard error, 0.5 points) at every place. The runs are in
`zemax_runs\z3_end_to_end\Zemax_reference_output\full_square\`, a failed one in
`failed_runs\full_square\`.

RayCrafter expects (`zemax_runs\z3_end_to_end\raycrafter_no_fresnel_square.json`, 524 288 photons a
point in 4 replicates; the standard error at the detector is at most 0.08 points):

| Layout | Depth | OFA | OBA | Dichroic | Lens 1 | Lens 2 | Detector |
|---|---|---|---|---|---|---|---|
| optimised | 0 µm | 23.26 | 18.33 | 18.31 | 18.18 | 18.18 | 13.37 |
| optimised | 1000 µm | 27.45 | 10.90 | 10.84 | 10.57 | 10.57 | 7.46 |
| lens_2_only | 0 µm | 23.26 | 18.33 | 18.31 | — | 16.46 | 16.38 |
| lens_2_only | 1000 µm | 27.45 | 10.90 | 10.84 | — | 5.15 | 4.82 |
| lens_1_only | 0 µm | 23.26 | 18.33 | 18.31 | 18.18 | — | 5.64 |
| lens_1_only | 1000 µm | 27.45 | 10.90 | 10.84 | 10.57 | — | 3.29 |
| no_lenses | 0 µm | 23.26 | 18.33 | 18.31 | — | — | 1.62 |
| no_lenses | 1000 µm | 27.45 | 10.90 | 10.84 | — | — | 0.32 |

**What is new in the scene:** the detector on the image plane is the 5 x 5 mm square itself (Detector
Rectangle, sides along x and y as in RayCrafter), and the 1000 mm wide absorbing plane is 1 mm behind
it instead of on the image plane. As in the other Z3 runs there are no coatings and no Fresnel losses
(`no_fresnel`). `photocathode_detector_flux_w` in `meta.json` counts every ray landing in the square,
including rays that did not pass every surface in order (up to about 0.5 points, Optimised at
1000 µm), so it reads above the `Detector` share and is a lower-bound check only.

**Optional: all 24 runs** (four layouts at six depths, about 30 minutes; HC125 has its own round
photocathode and is refused). They retrace the rays of the set `full`, as the seed is the same, so
they add little to the two runs above. `--seed 2` makes new rays, but runs already done are skipped
and keep their seed. **This writes about 4.5 GB into Dropbox**, unless `--no-segments` is added:

```
.\run_zemax.ps1 z3 --cathode square --list
.\run_zemax.ps1 z3 --cathode square
```

`--list` ends with `22 of 24 runs to do.`, as the two runs above are done (`24 of 24 runs to do.` if
their output is not there). The comparison is then the command above without `--configs` and `--depths`.

## 5. The virtual objective: the MRC-LMB DLL (issue #5), about a minute

**Before the first run, install the DLL** (once). It is `ImmersionObjective.dll`, a 64-bit sequential
user-defined surface by David Nguyen (MRC-LMB), attached to
<https://community.zemax.com/code-exchange-10/dll-user-defined-surface-immersion-objective-lens-model-319>
as `immersionobjective.zip`. Unzip it and open `immersionobjective.zar` in OpticStudio (File > Load
Archive): that puts the DLL in `Documents\Zemax\DLL\Surfaces\`. Or copy `ImmersionObjective.dll`
there by hand. Then close OpticStudio.

```
& "$R\run_zemax.ps1" objective-dll --list     # 1. objectives, values, fields (no Zemax)
& "$R\run_zemax.ps1" objective-dll --check    # 2. finds the DLL, loads it, prints its parameter names
& "$R\run_zemax.ps1" objective-dll            # 3. the run
```

Step 2 should end with `DLL ImmersionObjective.dll loaded` and the parameter headers
`{1: 'Objective lens focal length', 2: 'Immersion medium refractive index', ...}` ("by name"). If it
says `DLL NOT FOUND OR NOT LOADED`, it says what to check (the folder, the file, Windows blocking it);
send that output. It then traces one on-axis ray through the DLL and prints where it lands; a
`DLL LOADED BUT A RAY FAILS` line means the DLL is listed but does not run (Visual C++ runtime, or
Windows blocking the file).

Step 3 builds, for each of four objectives (the three patent objectives with the values the repository
and RayCrafter's catalogue use, and the Olympus 20x with its datasheet NA 1.0), and for two image-space
media (`sample_air`: no material after the DLL surface, as in the author's sample file; `immersion`: a
model glass of the immersion index after the DLL surface and on the image surface), a system: the back aperture (2 f NA across) f in front of the DLL
surface (radius n f), the focus n f behind it. Then, with single real rays:

- **Consistency (not validation):** on-axis rays at 12 pupil heights have h = f n sin(theta) to 1e-6
  and pass through the focus. With a surface of radius n f centred on the focus this holds for *any*
  ray that reaches the focus, so it only shows the set-up is as intended.
- **Near-axis coma (the test of aplanatism):** the tangential offense against the sine condition,
  OSC = (mean height of the two marginal rays - chief height) / chief height, at 0.5, 1 and 2 % of
  the rated field. Pass: |OSC| <= 1e-3 at 1 %. Zemax's own OSCD is recorded beside it.
- **Parameter response:** the rays are traced again with Par n, then Par f, scaled by 1.05 and the
  radius kept. `reads_n` / `reads_f` say whether the ray directions or OPD changed, that is, whether
  the DLL reads each parameter. `False` is a warning, not a failure, and matters for #7.
- **Focus:** where the real rays and the paraxial marginal ray cross the axis. If the real rays miss
  the image plane by more than 0.1 µm, the wave-optics analyses are also run at Zemax's best focus
  (Quick Focus, RMS wavefront), in `at_best_focus_not_n_f\`, labelled as such.

What the first run (2026-12-08, `failed_runs\20261208_150126\`) showed. The DLL sends rays on at
their angles in the immersion medium whatever the index after it. `sample_air` passed. In `immersion`
the image surface had no glass, so Zemax refracted the rays into air at the image plane: the check
above failed by n - 1 and the NA 1.0 objective's edge rays were lost. The image surface now gets the
same glass. Also, the OPD Zemax reports equals the DLL surface's sag / lambda in both media (about
1700 waves RMS on the axis): the DLL appears to add no path term, so the wavefront, Zernike, PSF and
Strehl exports are not the objective's wavefront. They are kept as raw data; the geometric rays are
what the DLL gives. A warning is printed if the on-axis RMS wavefront is above 0.1 waves.

Then it exports the reference set. **What counts as a pass:** the summary at the end lists all eight
systems with `consistency_ok: True` and `near_axis_coma_ok: True`, and there are no `FAILED` lines.
Report `reads_n`, `reads_f` and `focus_at_n_f` too. Notes printed with the summary: the image space is
telecentric, and in `sample_air` Zemax's ISNA reads about NA / n (its image space has index 1). The
RMS wavefront by field is raw Zemax output, not the objective's wavefront (see above), and not a
pass criterion. A run with anything failed goes
to `zemax_runs\objective_dll\failed_runs\<date_time>\`, never to the append-only reference output.
Send the printout back and wait for Dropbox. A good run is in

```
zemax_runs\objective_dll\Zemax_reference_output\<date_time>\   summary.json  run.json  run.log
    <objective>\<medium>\   summary.json  sine_condition*.csv  near_axis_coma*.csv  axis_crossings.csv
                            parameter_probe_rays.csv  single_rays_*.csv  footprint_*.csv
                            prescription.txt  rms_spot_vs_field.txt  rms_wavefront_vs_field.txt
                            strehl_vs_field.txt (+ _curves.csv)  system.zmx
                            field_<n>\  spot  opd_fan  wavefront_map  zernike_standard  huygens_psf
                                        (maps and PSFs also as _grid.csv)
                            at_best_focus_not_n_f\   only if the focus is off
```

`--objectives nikon_cfi75_lwd16xw` and `--media sample_air` run a part; `--dll NAME` takes a DLL of
another name (path, case and `.dll` do not matter). If the DLL cannot be found or loaded at the start,
the run stops at once. A system whose rays all fail is recorded as failed and the others still run.

**Licence.** The thread gives no licence for the DLL or its sample file, so the DLL is **not** put in
this repository; each user downloads it. The numbers it produces in our runs are ours to publish, with
the thread and Hwang and Lee (Opt. Express 16, 21170, 2008) cited. The author wrote that he could not
reproduce Hwang and Lee's results with it and did not use it in the end, which is why the run checks
the sine condition before anything else.

## If something fails

- **Connection or licence error**: send the output. It needs a licence that allows the ZOS-API.
- **"no Henyey-Greenstein DLL"** or **"no parameter ... looks like g"**: send Z0's `probe.json`; Z1 then
  takes `--hg-dll NAME` and `--hg-parameters "0=1.0,1=0.9254"` (positions in the DLL's list).
- **"the detector counted X W but the ZRD's detector segments sum to Y W"**: the ZRD reader or the
  meaning of a segment is not as assumed. Send the run folder; Z0's `zrd_reader` probe dumps rays.
- **A run is marked FAILED with "the energy budget does not close", "ray errors", "N <= 0" or "more
  than once"**: the counts show the numbers cannot be trusted. The run is in `failed_runs\` with the
  reasons in its `run.json`; send it.
- **"no parameter header", "index ... cannot be read" or "parameters ... left at their defaults"**: the
  scene stops rather than guess. Send Z0's `probe.json`. `--accept-unverified` goes on past the first two
  (with a warning in `run.json`); `--hg-parameter-base 0|1` settles an ambiguous parameter list.
- **Any other `FAILED`**: send that run's `run.log`. Usually one name to correct.
- **Z3: "only ... of the light reached the objective's front face"**: run that point again with
  `--water-top open` and send its `run.log`.
- **Z3: "no parameter header among ('radius1',)"** (a Standard Lens's columns are named otherwise):
  send the `run.log`; `--accept-unverified` goes on with the parameter order Radius 1, Conic 1,
  Clear 1, Edge 1, Thickness, Radius 2, Conic 2, Clear 2, Edge 2.
- To run again after a fix: the same command (done points are skipped; failed ones were not kept
  as output; they are in `failed_runs\`).
