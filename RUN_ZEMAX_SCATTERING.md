# Running Zemax for the scattering validation (Z0 and Z1)

Two scripts in `phantom_tools\zemax\`, both uv single-file scripts on ZOSPy (OpticStudio 2024 R1.03,
ZOSPy 2.2.0), modelled on evaluation's `make_zemax_reference.py`. **Nothing here has been run yet:**
the scripts were written from the ZOS-API documentation and ZOSPy's stubs without OpticStudio at
hand, so Z0 exists to find out what is wrong before Z1 spends time. Nothing needs setting or saving
by hand in OpticStudio.

Close any OpticStudio window first (the script uses a licence seat), wait for Dropbox to finish, then
in PowerShell:

```
cd "<project folder>\2p_tissue_phantom"
```

## 1. Z0: the capability check (issue #31), about 5 to 10 minutes

```
uv run phantom_tools\zemax\z0_capability_check.py --check      # 1. connects, prints licence edition, stops
uv run phantom_tools\zemax\z0_capability_check.py --list       # 2. the probes (no Zemax needed)
uv run phantom_tools\zemax\z0_capability_check.py              # 3. all probes
```

Go on only if the step before worked. `uv` installs what is needed the first time, in an environment
of its own. Step 3 ends with a "Z0 summary" of about a dozen lines (licence, NSC, the Henyey-Greenstein
DLL and its parameter names, Sobol, batch ray trace, which ZRD reader worked, the model-glass index).
**Send back that printout and wait for Dropbox**; everything is also in

```
zemax_runs\z0_capability_check\Zemax_reference_output\<date_time>\   probe.json  run.json  run.log
```

A probe that fails is recorded and the rest still run (the names of the failed ones are listed at the
end; tracebacks are in `run.log`). To repeat one probe: `--only zrd_reader` (names from `--list`).

## 2. Z1: the sample-only Monte Carlo (issue #32)

Start with the short run (about 5 minutes if Z0 was clean; 4 grid points of 50 000 rays and two
interface probes):

```
uv run phantom_tools\zemax\z1_sample_monte_carlo.py --quick --list    # 1. what it will do (no Zemax)
uv run phantom_tools\zemax\z1_sample_monte_carlo.py --quick           # 2. the short first run
```

At the end it lists every run that failed and every warning (both are also in each run's `run.json`;
tracebacks in `run.log`). One failed run does not stop the others. Wait for Dropbox, then hand over
`zemax_runs\z1_sample_only\Zemax_reference_output\` (a failed run is kept in `...\_failed\`).

Only after the short run looks right (the agent will say), the full grid:

```
uv run phantom_tools\zemax\z1_sample_monte_carlo.py --list
uv run phantom_tools\zemax\z1_sample_monte_carlo.py --zrd-filter hits --zrd-dir D:\zrd_scratch
```

The full grid is 3 scattering lengths x 7 depths x 2 modes = 42 runs of 5 x 10^5 rays. A run that is
already done is skipped, so an interrupted session is simply started again with the same command.
`--overwrite` runs points again: the old output is moved to `superseded\` first, nothing is deleted.
Keep the ZRD scratch folder **outside Dropbox** (the unfiltered ZRD of one deep run can be gigabytes;
the script deletes each ZRD after reading unless `--zrd-dir` is given, in which case delete them
yourself afterwards).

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
detector in the water; columns and units in `phantom_tools\zemax\ray_csv.py`), `meta.json` (settings
and counts, the escape fraction as Zemax gave it), `scene.zmx` (the scene as traced), `run.json` and
`run.log`. `<set>` is `quick`, `full` or `rays<N>`. Each mode also has `interface_probe\<mode>.json`:
what OpticStudio does to a ray's energy at each interface (children per hit, their power as a
fraction of the parent's), which the plan asks us to record.

### The scene (all by script)

A 10 mm cube of index 1.335 with Henyey-Greenstein bulk scatter (mean path l_s in the grid
{48.95, 73.43, 97.90} um, g = 0.9254, no absorption) under a 0.1 mm N-BK7 coverslip and then water,
a Detector Rectangle in the water 0.02 mm above the coverslip, and an isotropic 520 nm Source Volume
Rectangle (0.1 x 0.1 x 0.001 mm) of 5 x 10^5 rays, Sobol sampling, whose **top face is at depth d**
(as RayCrafter's emitter `depth_um`; its centre is therefore 0.5 um deeper). The NSC limits that
would cut scattered rays short (100 segments per ray, 1e-6 W minimum ray power) are raised.

## If something fails

- **Connection or licence error**: send the output. It needs a licence that allows the ZOS-API.
- **"no Henyey-Greenstein DLL"** or **"no parameter ... looks like g"**: send Z0's `probe.json`; Z1 then
  takes `--hg-dll NAME` and `--hg-parameters "0=1.0,1=0.9254"` (positions in the DLL's list).
- **"the detector counted X W but the ZRD's detector segments sum to Y W"**: the ZRD reader or the
  meaning of a segment is not as assumed. Send the run folder; Z0's `zrd_reader` probe dumps rays.
- **Any other `FAILED`**: send that run's `run.log`. Usually one name to correct.
- To run again after a fix: the same command (done points are skipped; failed ones were not kept
  as output).
