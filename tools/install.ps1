[CmdletBinding()]
param([switch]$NoStart)

$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'This installer supports Windows only.' }

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$venvPython = Join-Path $root '.venv\Scripts\python.exe'

function Test-PythonCandidate {
    param([string]$Command, [string[]]$Prefix)
    try {
        $versionText = & $Command @Prefix -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
        if ($LASTEXITCODE -ne 0) { return $false }
        $version = [version]$versionText.Trim()
        return ($version -ge [version]'3.11' -and $version -lt [version]'3.14')
    }
    catch { return $false }
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    $pythonCommand = $null
    $pythonPrefix = @()
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($version in @('3.11', '3.12', '3.13')) {
            $candidatePrefix = @("-$version")
            if (Test-PythonCandidate -Command $launcher.Source -Prefix $candidatePrefix) {
                $pythonCommand = $launcher.Source
                $pythonPrefix = $candidatePrefix
                break
            }
        }
    }

    if (-not $pythonCommand) {
        $python = Get-Command python.exe -ErrorAction SilentlyContinue
        if ($python -and (Test-PythonCandidate -Command $python.Source -Prefix @())) {
            $pythonCommand = $python.Source
        }
    }
    if (-not $pythonCommand) {
        throw 'Python 3.11, 3.12, or 3.13 is required. Install Python and rerun this script.'
    }

    & $pythonCommand @pythonPrefix -m venv (Join-Path $root '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create the Python virtual environment.' }
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Virtual environment creation failed: $venvPython"
}
$venvVersionText = & $venvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect virtual environment Python version.' }
$venvVersion = [version]$venvVersionText.Trim()
if ($venvVersion -lt [version]'3.11' -or $venvVersion -ge [version]'3.14') {
    throw "Virtual environment Python $venvVersion is unsupported; recreate .venv with Python 3.11-3.13."
}
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Failed to upgrade pip.' }
& $venvPython -m pip install -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $venvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Installed dependencies are inconsistent.' }
& $venvPython -c "from agent.core.auth import get_or_create_token; get_or_create_token()"
if ($LASTEXITCODE -ne 0) { throw 'Failed to initialize the local agent credential.' }

$dataRoot = Join-Path $env:LOCALAPPDATA 'WindowsAIAgent'
New-Item -ItemType Directory -Path (Join-Path $dataRoot 'logs') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $dataRoot 'agent-root.txt') -Value $root -Encoding utf8
& $venvPython (Join-Path $root 'tools\manage_plugin.py') install --repo-root $root
if ($LASTEXITCODE -ne 0) { throw 'Failed to register the ChatGPT Desktop local plugin.' }
$taskName = 'BNSh Windows AI Agent'
$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$powerShell = (Get-Command powershell.exe).Source
$runner = Join-Path $PSScriptRoot 'run-agent.ps1'
$argument = '-NoProfile -ExecutionPolicy Bypass -File "' + $runner + '"'

$action = New-ScheduledTaskAction -Execute $powerShell -Argument $argument -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $currentUser
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -StartWhenAvailable

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Local loopback-only BNSh Windows AI Agent' -Force | Out-Null

if (-not $NoStart) {
    Start-ScheduledTask -TaskName $taskName
    $deadline = (Get-Date).AddSeconds(45)
    $healthy = $false
    while ((Get-Date) -lt $deadline) {
        try {
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health' -TimeoutSec 2
            if ($health.status -eq 'healthy') { $healthy = $true; break }
        }
        catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) {
        $apiLog = Join-Path $dataRoot 'logs\api.stderr.log'
        $mcpLog = Join-Path $dataRoot 'logs\mcp.stderr.log'
        if (Test-Path $apiLog) { Get-Content $apiLog -Tail 30 }
        if (Test-Path $mcpLog) { Get-Content $mcpLog -Tail 30 }
        throw 'The agent did not become healthy within 45 seconds. Review the logs above.'
    }
}

Write-Host 'BNSh Windows AI Agent installed.'
Write-Host 'REST API: http://127.0.0.1:8765'
Write-Host 'MCP endpoint: http://127.0.0.1:8766/mcp'
Write-Host "Credential file: $(Join-Path $env:LOCALAPPDATA 'WindowsAIAgent\auth.token')"
Write-Host 'The credential value is not displayed. Keep both listeners loopback-only.'
if ($NoStart) { Write-Host 'Task registered but not started (-NoStart).' }
