param([switch]$Simulate)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
function Invoke-Compose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose a échoué : $args" }
}
if ($Simulate) {
    Invoke-Compose run --rm tools python -m flight.stream --simulate
    return
}
Invoke-Compose build tools
Invoke-Compose run --rm tools python -m flight.collect airports
foreach ($month in 1..3) {
    $existing = if ($month -eq 1) { "On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_2025_1.csv" } else { "2025-0$month.csv" }
    Invoke-Compose run --rm tools sh -c 'test -f "/data/raw/bts/$1" || exec python -m flight.collect bts 2025 "$2"' -- $existing $month
}
Invoke-Compose run --rm batch
Invoke-Compose run --rm train
