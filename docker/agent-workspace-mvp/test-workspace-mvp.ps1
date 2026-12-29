[CmdletBinding()]
param(
    [ValidatePattern('^[a-z0-9][a-z0-9_-]{0,63}$')]
    [string]$WorkspaceId = 'default'
)

$ErrorActionPreference = 'Stop'
$containerName = "hermes-workspace-mvp-$WorkspaceId"

if (-not (docker ps -q --filter "name=^/$containerName$")) {
    throw "Workspace '$WorkspaceId' is not running. Start it first."
}

$ports = docker inspect $containerName --format '{{json .NetworkSettings.Ports}}' | ConvertFrom-Json
foreach ($containerPort in '9377/tcp', '6080/tcp', '5900/tcp') {
    $bindings = $ports.$containerPort
    if (-not $bindings) {
        throw "Missing published port for $containerPort."
    }
    foreach ($binding in $bindings) {
        if ($binding.HostIp -notin @('127.0.0.1', '::1')) {
            throw "Unsafe host binding for ${containerPort}: $($binding.HostIp)."
        }
    }
}

$api = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 'http://127.0.0.1:19377/health'
if ($api.StatusCode -ne 200) {
    throw "Camofox health endpoint returned HTTP $($api.StatusCode)."
}

$viewer = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 'http://127.0.0.1:16080'
if ($viewer.StatusCode -ne 200) {
    throw "noVNC returned HTTP $($viewer.StatusCode)."
}

$checkUserId = "mvp-check-$WorkspaceId"
$tabPayload = @{ userId = $checkUserId; sessionKey = 'visual-check'; url = 'https://example.com' } |
    ConvertTo-Json -Compress
$tab = Invoke-RestMethod -Method Post -ContentType 'application/json' `
    -Uri 'http://127.0.0.1:19377/tabs' -Body $tabPayload
if (-not $tab.tabId) {
    throw 'Camofox did not return a tab ID.'
}

$snapshot = Invoke-RestMethod -Uri (
    "http://127.0.0.1:19377/tabs/{0}/snapshot?userId={1}" -f $tab.tabId, $checkUserId
)
if ((ConvertTo-Json $snapshot -Depth 10) -notmatch 'Example Domain') {
    throw 'The visual Camofox browser did not load example.com.'
}

Write-Host 'Workspace MVP checks passed: local-only API, VNC/noVNC, and a visual browser tab are working.' -ForegroundColor Green
