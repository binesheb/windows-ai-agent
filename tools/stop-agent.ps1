$ErrorActionPreference = 'Stop'
$taskName = 'BNSh Windows AI Agent'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'

try {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
}
catch { }

Start-Sleep -Seconds 2
if (Test-Path -LiteralPath $python) {
    $expectedPython = [IO.Path]::GetFullPath($python)
    $processes = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ExecutablePath -and
        ([IO.Path]::GetFullPath($_.ExecutablePath) -ieq $expectedPython) -and
        $_.CommandLine -and
        ($_.CommandLine -match 'agent\.main:app|agent\.mcp_server')
    }
    foreach ($process in $processes) {
        Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
    }
}
$dataRoot = Join-Path $env:LOCALAPPDATA 'WindowsAIAgent'
Remove-Item -LiteralPath (Join-Path $dataRoot 'api.pid'), (Join-Path $dataRoot 'mcp.pid') -Force -ErrorAction SilentlyContinue
Write-Host 'BNSh Windows AI Agent processes stopped.'
