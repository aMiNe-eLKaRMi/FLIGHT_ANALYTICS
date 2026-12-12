param(
  [Parameter(Mandatory)][ValidateSet('check','install','prepare','batch','train','frontend','test')][string]$Action
)
. "$PSScriptRoot/env.ps1"
switch ($Action) {
    check {
        Invoke-FlightPython -c "import pyspark, fastapi, requests; print('PySpark', pyspark.__version__)"
        java -version
        if ($LASTEXITCODE -ne 0) { throw 'Java indisponible.' }
        pnpm --version
    }
    install {
        Invoke-FlightPython -m pip install -r requirements.txt -r requirements-test.txt
        pnpm --dir web install --frozen-lockfile
        if ($LASTEXITCODE -eq 0) { pnpm --dir web exec playwright install chromium }
    }
    prepare {
        Invoke-FlightPython -m flight.collect airports
        foreach ($month in 1..3) {
            if ($month -eq 1 -and (Get-ChildItem -Path "$env:FLIGHT_DATA/raw/bts/*2025_1.csv" -ErrorAction SilentlyContinue)) { continue }
            Invoke-FlightPython -m flight.collect bts 2025 $month
        }
    }
    batch { Invoke-FlightPython -m flight.batch }
    train { Invoke-FlightPython -m flight.optimize }
    frontend { pnpm --dir web build }
    test {
        Invoke-FlightPython -m unittest discover -s tests -v
        Invoke-FlightPython scripts/test_spark.py
        Invoke-FlightPython scripts/test_graphx.py
        Invoke-FlightPython -m ruff check flight graphx scripts tests
        Invoke-FlightPython scripts/smoke.py
        pnpm --dir web exec playwright test functional
    }
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
