$ErrorActionPreference = 'Stop'
$dataRoot = Join-Path $env:LOCALAPPDATA 'WindowsAIAgent'
$rootFile = Join-Path $dataRoot 'agent-root.txt'
$tokenFile = Join-Path $dataRoot 'auth.token'

if (-not (Test-Path -LiteralPath $rootFile)) {
    [Console]::Error.WriteLine('BNSh agent is not installed. Run tools\install.ps1 from the agent repository.')
    exit 1
}
$agentRoot = (Get-Content -LiteralPath $rootFile -Raw).Trim()
$python = Join-Path $agentRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    [Console]::Error.WriteLine("BNSh virtual environment was not found: $python")
    exit 1
}
if (-not (Test-Path -LiteralPath $tokenFile)) {
    [Console]::Error.WriteLine('BNSh local token is missing. Run tools\install.ps1 again.')
    exit 1
}

try {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 3
    if ($health.status -ne 'healthy') {
        [Console]::Error.WriteLine('BNSh REST API is not healthy. Start the BNSh Windows AI Agent task.')
        exit 1
    }
}
catch {
    [Console]::Error.WriteLine('BNSh REST API is not reachable at 127.0.0.1:8765. Start the BNSh Windows AI Agent task.')
    exit 1
}

Set-Location -LiteralPath $agentRoot
$env:BNSH_MCP_TRANSPORT = 'stdio'
& $python -m agent.mcp_server
exit $LASTEXITCODE
