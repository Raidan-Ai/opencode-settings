# Requires Python 3.10+, Git. Native Windows, no WSL.
$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'install.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
  & py -3 $scriptPath @args
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
  & python $scriptPath @args
} else {
  throw 'Install Python 3.10+ first.'
}
exit $LASTEXITCODE
