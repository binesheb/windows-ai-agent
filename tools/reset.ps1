[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param(
    [switch]$RotateToken,
    [switch]$ClearLogs
)

$ErrorActionPreference = 'Stop'
if (-not $RotateToken -and -not $ClearLogs) {
    throw 'Specify -RotateToken, -ClearLogs, or both. Workspace/project files are never removed.'
}

$root = Split-Path -Parent $PSScriptRoot
$dataRoot = Join-Path $env:LOCALAPPDATA 'WindowsAIAgent'
if ($RotateToken) {
    $tokenPath = Join-Path $dataRoot 'auth.token'
    if ($PSCmdlet.ShouldProcess($tokenPath, 'Revoke local agent token')) {
        Remove-Item -LiteralPath $tokenPath -Force -ErrorAction SilentlyContinue
        Write-Host 'Local token revoked. A new token will be generated on the next authenticated startup.'
    }
}
if ($ClearLogs) {
    $targets = @(
        (Join-Path $root 'logs\audit.jsonl'),
        (Join-Path $dataRoot 'logs\api.stdout.log'),
        (Join-Path $dataRoot 'logs\api.stderr.log'),
        (Join-Path $dataRoot 'logs\mcp.stdout.log'),
        (Join-Path $dataRoot 'logs\mcp.stderr.log')
    )
    foreach ($target in $targets) {
        if (Test-Path -LiteralPath $target -PathType Leaf) {
            if ($PSCmdlet.ShouldProcess($target, 'Delete agent log')) {
                Remove-Item -LiteralPath $target -Force
            }
        }
    }
}
Write-Host 'Reset operation completed. Project/workspace files were not modified.'
