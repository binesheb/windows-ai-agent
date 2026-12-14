[CmdletBinding()]
param([switch]$PurgeData)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$taskName = 'BNSh Windows AI Agent'
$stopScript = Join-Path $PSScriptRoot 'stop-agent.ps1'
if (Test-Path -LiteralPath $stopScript) { & $stopScript }

$pluginManager = Join-Path $root 'tools\manage_plugin.py'
$venvPython = Join-Path $root '.venv\Scripts\python.exe'
$systemPython = Get-Command python.exe -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath $pluginManager) {
    try {
        if (Test-Path -LiteralPath $venvPython) {
            & $venvPython $pluginManager uninstall
            if ($LASTEXITCODE -ne 0) { Write-Warning 'Could not remove the ChatGPT Desktop plugin registration.' }
        }
        elseif ($systemPython) {
            & $systemPython.Source $pluginManager uninstall
            if ($LASTEXITCODE -ne 0) { Write-Warning 'Could not remove the ChatGPT Desktop plugin registration.' }
        }
        else {
            Write-Warning 'Python is unavailable; remove the BNSh plugin entry from the personal marketplace manually.'
        }
    }
    catch {
        Write-Warning "ChatGPT Desktop plugin cleanup failed: $_"
    }
}

Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
if ($PurgeData) {
    $venv = Join-Path $root '.venv'
    if (Test-Path -LiteralPath $venv) {
        Remove-Item -LiteralPath $venv -Recurse -Force
    }
    $dataRoot = Join-Path $env:LOCALAPPDATA 'WindowsAIAgent'
    if (Test-Path -LiteralPath $dataRoot) {
        Remove-Item -LiteralPath $dataRoot -Recurse -Force
    }
    $auditLogs = Join-Path $root 'logs'
    if (Test-Path -LiteralPath $auditLogs) {
        Remove-Item -LiteralPath $auditLogs -Recurse -Force
    }
}
Write-Host 'BNSh Windows AI Agent scheduled task removed.'
if ($PurgeData) {
    Write-Host 'Local token and logs, plus the repository virtual environment, were removed.'
}
else {
    Write-Host 'Local token and logs were preserved. Repository files and workspace data were not touched.'
}
