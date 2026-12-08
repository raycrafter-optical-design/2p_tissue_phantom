# Run a Zemax script of this repository from any folder (Windows PowerShell).
#
#   & "<path to>\2p_tissue_phantom\run_zemax.ps1" z0 --check
#   & "<path to>\2p_tissue_phantom\run_zemax.ps1" z0
#   & "<path to>\2p_tissue_phantom\run_zemax.ps1" z1 --quick --list
#   & "<path to>\2p_tissue_phantom\run_zemax.ps1" z2 --quick
#   & "<path to>\2p_tissue_phantom\run_zemax.ps1" z3 --quick
#   & "<path to>\2p_tissue_phantom\run_zemax.ps1" objective-dll --check
#
# It changes to the repository root and runs the script with `uv run --script`, so uv installs
# only what the script needs (ZOSPy, numpy) in its own cache outside Dropbox. Running uv on a
# path that does not exist makes uv build the whole project instead (RayCrafter from GitHub,
# a .venv in Dropbox), which is what this wrapper prevents.
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet("z0", "z1", "z2", "z3", "objective-dll")]
    [string]$Step,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ScriptArgs
)

$ErrorActionPreference = "Stop"
$scripts = @{
    "z0" = "phantom_tools\zemax\z0_capability_check.py"
    "z1" = "phantom_tools\zemax\z1_sample_monte_carlo.py"
    "z2" = "phantom_tools\zemax\z2_sequential_trace.py"
    "z3" = "phantom_tools\zemax\z3_end_to_end.py"
    "objective-dll" = "phantom_tools\zemax\objective_dll_reference.py"
}

Set-Location -Path $PSScriptRoot
$script = Join-Path $PSScriptRoot $scripts[$Step]
if (-not (Test-Path $script)) {
    Write-Error "Cannot find $script. Has Dropbox finished syncing?"
}

# uv prints progress on stderr; PowerShell would show it as a red NativeCommandError.
$ErrorActionPreference = "Continue"
uv run --script $script @ScriptArgs 2>&1 | ForEach-Object { "$_" }
