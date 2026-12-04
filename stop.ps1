. "$PSScriptRoot/scripts/env.ps1"
$manifest = Join-Path $env:FLIGHT_DATA 'runtime/services.json'
if (!(Test-Path -LiteralPath $manifest)) { return }
foreach ($entry in (Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json)) {
    $running = Get-CimInstance Win32_Process -Filter "ProcessId=$($entry.Id)"
    if ($running -and $running.CommandLine -like "*$($entry.Flag)*") {
        New-Item -ItemType File -Path $entry.Flag -Force | Out-Null
        Wait-Process -Id $entry.Id -Timeout 90 -ErrorAction Stop
        Write-Output "$($entry.Mode) arrêté."
    }
}
