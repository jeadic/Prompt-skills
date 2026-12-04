<#
.SYNOPSIS
Windows launcher for Prompt-skills install.py (supports local run or remote irm | iex).
#>
param(
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$ForwardArgs
)

$ErrorActionPreference = "Stop"
$RepoUrl = "https://gitforge.nandlab.es/admini/Prompt-skills.git"

$ScriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { "" }
$InstallerPy = if ($ScriptDir) { Join-Path $ScriptDir "install.py" } else { "" }

if (-not $InstallerPy -or -not (Test-Path $InstallerPy)) {
  $TargetRepo = Join-Path $HOME "Prompt-skills"
  if (Test-Path (Join-Path $TargetRepo ".git")) {
    git -C $TargetRepo pull --ff-only
  } else {
    git clone $RepoUrl $TargetRepo
  }
  $InstallerPy = Join-Path $TargetRepo "install.py"
}

$PyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PyCmd) { $PyCmd = Get-Command python3 -ErrorAction SilentlyContinue }
if (-not $PyCmd) {
  throw "Python 3 is required to run install.py. Install Python 3 and retry."
}

& $PyCmd.Source $InstallerPy @ForwardArgs
exit $LASTEXITCODE
