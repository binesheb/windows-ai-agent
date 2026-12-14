$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw "Virtual environment Python not found: $python" }

$dataRoot = Join-Path $env:LOCALAPPDATA 'WindowsAIAgent'
$logRoot = Join-Path $dataRoot 'logs'
New-Item -ItemType Directory -Path $logRoot -Force | Out-Null

function Rotate-Log {
    param([string]$Path)
    if ((Test-Path -LiteralPath $Path) -and (Get-Item -LiteralPath $Path).Length -gt 5MB) {
        for ($index = 2; $index -ge 1; $index--) {
            $source = "$Path.$index"
            $destination = "$Path.$($index + 1)"
            if (Test-Path -LiteralPath $source) {
                Move-Item -LiteralPath $source -Destination $destination -Force
            }
        }
        Move-Item -LiteralPath $Path -Destination "$Path.1" -Force
    }
}

foreach ($logPath in @(
    (Join-Path $logRoot 'api.stdout.log'),
    (Join-Path $logRoot 'api.stderr.log'),
    (Join-Path $logRoot 'mcp.stdout.log'),
    (Join-Path $logRoot 'mcp.stderr.log'),
    (Join-Path $root 'logs\audit.jsonl')
)) {
    Rotate-Log -Path $logPath
}

$apiOut = Join-Path $logRoot 'api.stdout.log'
$apiErr = Join-Path $logRoot 'api.stderr.log'
$mcpOut = Join-Path $logRoot 'mcp.stdout.log'
$mcpErr = Join-Path $logRoot 'mcp.stderr.log'
$apiPid = Join-Path $dataRoot 'api.pid'
$mcpPid = Join-Path $dataRoot 'mcp.pid'

$api = $null
$mcp = $null
try {
    $apiStart = @{
        FilePath = $python
        ArgumentList = @('-m', 'uvicorn', 'agent.main:app', '--host', '127.0.0.1', '--port', '8765')
        WorkingDirectory = $root
        PassThru = $true
        WindowStyle = 'Hidden'
        RedirectStandardOutput = $apiOut
        RedirectStandardError = $apiErr
    }
    $api = Start-Process @apiStart
    Set-Content -LiteralPath $apiPid -Value $api.Id -Encoding ascii

    $mcpStart = @{
        FilePath = $python
        ArgumentList = @('-m', 'agent.mcp_server')
        WorkingDirectory = $root
        PassThru = $true
        WindowStyle = 'Hidden'
        RedirectStandardOutput = $mcpOut
        RedirectStandardError = $mcpErr
    }
    $mcp = Start-Process @mcpStart
    Set-Content -LiteralPath $mcpPid -Value $mcp.Id -Encoding ascii

    while ($true) {
        Start-Sleep -Seconds 2
        $api.Refresh()
        $mcp.Refresh()
        if ($api.HasExited) { throw "REST API exited with code $($api.ExitCode)." }
        if ($mcp.HasExited) { throw "MCP server exited with code $($mcp.ExitCode)." }
    }
}
finally {
    foreach ($process in @($mcp, $api)) {
        if ($null -ne $process) {
            try {
                $process.Refresh()
                if (-not $process.HasExited) {
                    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
                }
            }
            catch { }
        }
    }
    Remove-Item -LiteralPath $apiPid, $mcpPid -Force -ErrorAction SilentlyContinue
}
