$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$projectRoot = (Get-Location).Path
if (-not $env:FLIGHT_DATA) { $env:FLIGHT_DATA = Join-Path $projectRoot 'data' }
$env:FLIGHT_DATA = [IO.Path]::GetFullPath($env:FLIGHT_DATA)
if ($env:CONDA_DEFAULT_ENV -eq 'spark' -and $env:CONDA_PREFIX) {
    $flightPython = Join-Path $env:CONDA_PREFIX 'python.exe'
} elseif ($env:FLIGHT_PYTHON) {
    $flightPython = $env:FLIGHT_PYTHON
} else {
    $flightPython = Join-Path $env:USERPROFILE 'miniconda3/envs/spark/python.exe'
}
if (!(Test-Path -LiteralPath $flightPython)) {
    throw 'Activez Conda spark ou indiquez le chemin de Python dans FLIGHT_PYTHON.'
}
$env:PYTHONUTF8 = '1'
function Invoke-FlightPython {
    & $flightPython @args
    if ($LASTEXITCODE -ne 0) { throw "Python a retourné $LASTEXITCODE pour $args." }
}
