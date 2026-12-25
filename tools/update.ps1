param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
function Invoke-Git {
    param([string[]]$GitArgs)
    $result = & git @GitArgs
    if ($LASTEXITCODE -ne 0) { throw "Git command failed (exit $LASTEXITCODE): $($GitArgs[0])" }
    return $result
}
if ((Invoke-Git -GitArgs @('status','--porcelain') | Out-String).Trim()) { throw 'Local changes detected; refusing to overwrite them.' }
$origin = (Invoke-Git -GitArgs @('remote','get-url','origin')).Trim()
$allowedOrigins = @(
    'https://github.com/binesheb/windows-ai-agent.git',
    'git@github.com:binesheb/windows-ai-agent.git',
    'ssh://git@github.com/binesheb/windows-ai-agent.git'
)
if ($allowedOrigins -notcontains $origin) { throw 'Untrusted origin; refusing to fetch update content.' }
$branch = (Invoke-Git -GitArgs @('rev-parse','--abbrev-ref','HEAD')).Trim()
if ($branch -ne 'main') { throw 'Switch to main before updating.' }
Invoke-Git -GitArgs @('fetch','origin','main') | Out-Host
$local = (Invoke-Git -GitArgs @('rev-parse','HEAD')).Trim()
$remote = (Invoke-Git -GitArgs @('rev-parse','origin/main')).Trim()
$relation = (Invoke-Git -GitArgs @('rev-list','--left-right','--count','HEAD...origin/main')).Trim() -split '\s+'
if ([int]$relation[0] -ne 0) { throw 'Local main is ahead or diverged; refusing update.' }
if ($local -eq $remote) { Write-Host 'Windows AI Agent is up to date.'; exit 0 }
if ($CheckOnly) { Write-Host "Update available: $($remote.Substring(0,12))"; exit 10 }
Invoke-Git -GitArgs @('merge','--ff-only',$remote) | Out-Host
if ((Invoke-Git -GitArgs @('rev-parse','HEAD')).Trim() -ne $remote) { throw 'Updated revision does not match the fetched target.' }
Write-Host "Updated to $($remote.Substring(0,12))."
