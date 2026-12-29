# Keep the worker credential in this process only. Never write it into React settings.
$ErrorActionPreference = 'Stop'
$key = Read-Host 'Paste the private Solvanta worker UUID (hidden):' -AsSecureString
try {
    $env:SOLVANTA_PRIVACY_WORKER = [System.Net.NetworkCredential]::new('', $key).Password
    $parsed = [guid]::Empty
    if (![guid]::TryParseExact($env:SOLVANTA_PRIVACY_WORKER.Trim(), 'D', [ref]$parsed)) { throw 'Expected a worker UUID.' }
    $env:SOLVANTA_PRIVACY_WORKER = $parsed.ToString()
    # Replace only this workspace's Uvicorn development server after the prompt.
    $listener = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        $signature = " -m uvicorn app.main:app --app-dir $PSScriptRoot --reload --reload-dir $PSScriptRoot\app"
        if ($process.Name -ne 'python.exe' -or !($process.CommandLine.EndsWith($signature) -or $process.CommandLine.EndsWith("$signature --no-access-log"))) {
            throw 'Port 8000 is occupied by another server. Stop it before starting Solvanta.'
        }
        taskkill.exe /PID $process.ProcessId /T /F
        if ($LASTEXITCODE -ne 0) { throw 'Could not stop the existing Solvanta server.' }
    }
    & "$PSScriptRoot\start.ps1"
} finally {
    Remove-Item Env:SOLVANTA_PRIVACY_WORKER -ErrorAction SilentlyContinue
    $key.Dispose()
}
