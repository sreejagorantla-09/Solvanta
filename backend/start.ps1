$config = Join-Path $PSScriptRoot '..\frontend\.env.local'
if (Test-Path $config) {
    foreach ($line in Get-Content $config) {
        if ($line -match '^VITE_SUPABASE_URL=(.*)$') { $env:SUPABASE_URL = $Matches[1].Trim() }
        if ($line -match '^VITE_SUPABASE_PUBLISHABLE_KEY=(.*)$') { $env:SUPABASE_PUBLISHABLE_KEY = $Matches[1].Trim() }
    }
}
& "$PSScriptRoot\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir $PSScriptRoot --reload --reload-dir "$PSScriptRoot\app" --no-access-log
