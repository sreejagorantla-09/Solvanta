$ErrorActionPreference = "Stop"
function Invoke-SolvantaCheck([string]$Program, [string[]]$Arguments) {
    Write-Host "Running $Program $Arguments"
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Check failed ($LASTEXITCODE) $Program $Arguments" }
}
Push-Location "$PSScriptRoot\backend"
try {
    Invoke-SolvantaCheck '.\.venv\Scripts\python.exe' @('-m','pip','check')
    Invoke-SolvantaCheck '.\.venv\Scripts\python.exe' @('-m','compileall','-q','app','scripts','tests')
    Invoke-SolvantaCheck '.\.venv\Scripts\python.exe' @('-m','pytest','--capture=sys','-q','-W','error')
    Set-Location "$PSScriptRoot\frontend"
    Invoke-SolvantaCheck node @('tests/database.mjs')
    Invoke-SolvantaCheck node @('tests/portals.mjs')
    Invoke-SolvantaCheck node @('tests/ingestion.mjs','--triage')
    Invoke-SolvantaCheck node @('tests/ingestion.mjs','--embeddings','--retrieval','--generation')
    Invoke-SolvantaCheck npm.cmd @('run','build')
    Write-Host 'PASS local regression suite'
} finally { Pop-Location }
