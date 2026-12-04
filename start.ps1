param(
    [switch]$Live,
    [ValidateRange(60, 86400)][int]$Interval = 120,
    [double[]]$BBox = @(30, -10, 36, -4),
    [ValidateRange(1024, 65535)][int]$Port = 18427
)
. "$PSScriptRoot/scripts/env.ps1"
if ($BBox.Count -ne 4 -or $BBox[0] -lt -90 -or $BBox[2] -gt 90 -or $BBox[0] -ge $BBox[2] -or
    $BBox[1] -lt -180 -or $BBox[3] -gt 180 -or $BBox[1] -ge $BBox[3]) {
    throw 'BBox attend sud, ouest, nord, est et doit avoir une surface positive.'
}
if (!(Test-Path -LiteralPath 'web/dist/index.html')) {
    pnpm --dir web build
    if ($LASTEXITCODE -ne 0) { throw 'Compilation frontend impossible. Exécutez scripts/project.ps1 -Action install.' }
}
$runtime = Join-Path $env:FLIGHT_DATA 'runtime'
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$manifest = Join-Path $runtime 'services.json'
if (Test-Path -LiteralPath $manifest) {
    foreach ($entry in (Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json)) {
        $running = Get-CimInstance Win32_Process -Filter "ProcessId=$($entry.Id)"
        if ($running -and $running.CommandLine -like "*$($entry.Flag)*") {
            throw 'Les services Flight Analytics sont déjà actifs. Utilisez stop.ps1 avant une relance.'
        }
    }
}
$probe = [Net.Sockets.TcpClient]::new()
try {
    $probe.Connect('127.0.0.1', $Port)
    throw "Le port $Port est déjà occupé."
} catch [Net.Sockets.SocketException] {
    if ($_.Exception.SocketErrorCode -ne 'ConnectionRefused') { throw }
} finally { $probe.Dispose() }

$entries = @()
foreach ($mode in @('api') + $(if ($Live) { @('live') } else { @() })) {
    $flag = Join-Path $runtime "$mode-$([guid]::NewGuid().ToString('N')).stop"
    $parameters = @('-m', 'flight.service', $mode, '--stop-file', ('"' + $flag + '"'), '--port', $Port)
    if ($mode -eq 'live') {
        $parameters += @('--interval', $Interval, '--bbox') + @($BBox | ForEach-Object { $_.ToString([Globalization.CultureInfo]::InvariantCulture) })
    }
    $process = Start-Process -FilePath $flightPython -ArgumentList $parameters -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtime "$mode.out.log") -RedirectStandardError (Join-Path $runtime "$mode.err.log")
    $entries += [PSCustomObject]@{ Mode = $mode; Id = $process.Id; Flag = $flag }
    ConvertTo-Json -InputObject @($entries) | Set-Content -Encoding utf8 -LiteralPath $manifest
}
$deadline = (Get-Date).AddSeconds(25)
do {
    try {
        $response = Invoke-WebRequest "http://127.0.0.1:$Port/" -TimeoutSec 2
        if ($response.StatusCode -eq 200) {
            Write-Output "Flight Analytics : http://127.0.0.1:$Port/"
            return
        }
    } catch { Start-Sleep -Milliseconds 500 }
} until ((Get-Date) -ge $deadline)
throw "Le serveur ne répond pas. Consultez $runtime/api.err.log."
