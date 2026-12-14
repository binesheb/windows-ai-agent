[CmdletBinding()]
param([switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ((git status --porcelain)) {
    throw 'Local changes detected; refusing to overwrite them.'
}
$origin = (git remote get-url origin).Trim()
$currentBranch = (git branch --show-current).Trim()
if (-not $currentBranch) {
    throw 'Detached HEAD detected; checkout main or fix/mcp-directory-listing before updating.'
}
$allowedBranches = @('main', 'fix/mcp-directory-listing')
if ($allowedBranches -notcontains $currentBranch) {
    throw "Unapproved update branch '$currentBranch'; refusing to fetch update content."
}
$allowedOrigins = @(
    'https://github.com/binesheb/windows-ai-agent.git',
    'https://github.com/binesheb/windows-ai-agent',
    'git@github.com:binesheb/windows-ai-agent.git',
    'ssh://git@github.com/binesheb/windows-ai-agent.git'
)
if ($allowedOrigins -notcontains $origin) {
    throw "Untrusted origin '$origin'; refusing to fetch update content."
}

git fetch origin $currentBranch
if ($LASTEXITCODE -ne 0) { throw "Git fetch failed for branch '$currentBranch'." }
$local = (git rev-parse HEAD).Trim()
$remote = (git rev-parse "origin/$currentBranch").Trim()
if ($local -eq $remote) {
    Write-Host 'Windows AI Agent is up to date.'
    exit 0
}
if ($CheckOnly) {
    Write-Host "Update available: $($remote.Substring(0,12))"
    exit 10
}

git merge --ff-only "origin/$currentBranch"
if ($LASTEXITCODE -ne 0) { throw 'Fast-forward update failed.' }

try {
    $venvPython = Join-Path $root '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython)) {
        & (Join-Path $PSScriptRoot 'install.ps1') -NoStart
        if (-not (Test-Path -LiteralPath $venvPython)) { throw 'Initial installation failed.' }
    }
    else {
        & $venvPython -m pip install -r (Join-Path $root 'requirements.txt')
        if ($LASTEXITCODE -ne 0) { throw 'Dependency update failed.' }
        & $venvPython -m pip check
        if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency check failed.' }
    }
}
catch {
    $failure = $_
    git reset --hard $local
    throw "Update was rolled back to $($local.Substring(0,12)) because dependency setup failed: $failure"
}

$taskName = 'BNSh Windows AI Agent'
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($null -ne $task) {
    & (Join-Path $PSScriptRoot 'stop-agent.ps1')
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
        throw 'Updated agent did not become healthy. Review %LOCALAPPDATA%\WindowsAIAgent\logs.'
    }
}
else {
    Write-Host 'Update installed. Run tools\install.ps1 to register and start the scheduled task.'
}

Write-Host "Updated to $((git rev-parse HEAD).Substring(0,12))."
