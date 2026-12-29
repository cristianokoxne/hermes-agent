[CmdletBinding()]
param(
    [ValidateSet('setup', 'start', 'stop', 'status', 'info', 'logs', 'open', 'remove')]
    [string]$Action = 'status',

    [ValidatePattern('^[a-z0-9][a-z0-9_-]{0,63}$')]
    [string]$WorkspaceId = 'default'
)

$ErrorActionPreference = 'Stop'

$scriptRoot = Split-Path -Parent $PSCommandPath
$runtimeRoot = Join-Path $scriptRoot '.runtime'
$sourceRoot = Join-Path $runtimeRoot 'camofox-browser'
$envFile = Join-Path $runtimeRoot "$WorkspaceId.env"
$containerName = "hermes-workspace-mvp-$WorkspaceId"
$browserVolume = "hermes_workspace_mvp_${WorkspaceId}_browser"
$workspaceVolume = "hermes_workspace_mvp_${WorkspaceId}_workspace"
$apiPort = 19377
$noVncPort = 16080
$vncPort = 15901
$viewerUrl = "http://127.0.0.1:${noVncPort}/vnc.html?autoconnect=true&resize=scale"
$camofoxCommit = 'e5a36f5cd0332fde6597de474329a308a53a0716'
$camofoxImage = 'camofox-browser:135.0.1-x86_64'

function Assert-DockerReady {
    docker info --format '{{.ServerVersion}}' | Out-Null
}

function Get-WorkspaceSecret {
    if (Test-Path -LiteralPath $envFile) {
        $entry = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^CAMOFOX_API_KEY=' } | Select-Object -First 1
        if ($entry) {
            return $entry.Substring('CAMOFOX_API_KEY='.Length)
        }
    }

    New-Item -ItemType Directory -Path $runtimeRoot -Force | Out-Null
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    # [Convert]::ToHexString is unavailable in Windows PowerShell 5.1.
    $secret = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    Set-Content -LiteralPath $envFile -Value "CAMOFOX_API_KEY=$secret" -NoNewline
    return $secret
}

function Assert-SourceReady {
    if (-not (Test-Path -LiteralPath $sourceRoot)) {
        New-Item -ItemType Directory -Path $runtimeRoot -Force | Out-Null
        # Keep Unix shell scripts as LF. Windows Git's autocrlf would otherwise
        # turn package names in the upstream install script into invalid values.
        git -c core.autocrlf=false clone https://github.com/jo-inc/camofox-browser.git $sourceRoot
    }

    git -C $sourceRoot config core.autocrlf false
    git -C $sourceRoot fetch --depth 1 origin $camofoxCommit
    git -C $sourceRoot checkout --detach --force $camofoxCommit
    # Rebuild the index after changing the line-ending policy. A plain checkout
    # does not rewrite otherwise unchanged text files in an existing Windows clone.
    git -C $sourceRoot rm --cached --quiet -r .
    git -C $sourceRoot reset --hard $camofoxCommit
}

function Build-Image {
    Assert-SourceReady
    docker build `
        --build-arg 'ARCH=x86_64' `
        --build-arg 'CAMOUFOX_VERSION=135.0.1' `
        --build-arg 'CAMOUFOX_RELEASE=beta.24' `
        --tag $camofoxImage `
        --file (Join-Path $sourceRoot 'Dockerfile') `
        $sourceRoot
    if ($LASTEXITCODE -ne 0) {
        throw 'The upstream Camofox image build failed.'
    }
}

function Start-Workspace {
    Assert-DockerReady
    if (-not (docker image inspect $camofoxImage 2>$null)) {
        Build-Image
    }

    $secret = Get-WorkspaceSecret
    $existing = docker ps -aq --filter "name=^/$containerName$"
    if ($existing) {
        docker start $containerName | Out-Null
    }
    else {
        docker run -d `
            --name $containerName `
            --restart unless-stopped `
            --cpus 2 `
            --memory 2g `
            --shm-size 512m `
            --pids-limit 512 `
            --security-opt no-new-privileges:true `
            -p "127.0.0.1:${apiPort}:9377" `
            -p "127.0.0.1:${noVncPort}:6080" `
            -p "127.0.0.1:${vncPort}:5900" `
            -e "CAMOFOX_PORT=9377" `
            -e "CAMOFOX_API_KEY=$secret" `
            -e "ENABLE_VNC=1" `
            -e "BROWSER_IDLE_TIMEOUT_MS=2147483647" `
            -e "VNC_BIND=0.0.0.0" `
            -e "VNC_RESOLUTION=1280x800" `
            -e "MAX_OLD_SPACE_SIZE=512" `
            -v "${browserVolume}:/root/.camofox" `
            -v "${workspaceVolume}:/workspace" `
            $camofoxImage | Out-Null
    }
}

function Show-Status {
    docker ps -a --filter "name=^/$containerName$" --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
    if (docker ps -q --filter "name=^/$containerName$") {
        Write-Host "noVNC: $viewerUrl" -ForegroundColor Green
        Write-Host "API:   http://127.0.0.1:$apiPort" -ForegroundColor Green
    }
}

function Show-Info {
    $running = [bool](docker ps -q --filter "name=^/$containerName$")
    $exists = [bool](docker ps -aq --filter "name=^/$containerName$")
    [pscustomobject]@{
        workspace_id = $WorkspaceId
        container = $containerName
        exists = $exists
        running = $running
        api_url = "http://127.0.0.1:$apiPort"
        viewer_url = $viewerUrl
        vnc_address = "127.0.0.1:$vncPort"
        browser_volume = $browserVolume
        workspace_volume = $workspaceVolume
        local_only = $true
    } | ConvertTo-Json -Compress
}

switch ($Action) {
    'setup' {
        Assert-DockerReady
        Build-Image
        [void](Get-WorkspaceSecret)
        Write-Host "MVP runtime prepared for workspace '$WorkspaceId'." -ForegroundColor Green
    }
    'start' {
        Start-Workspace
        Show-Status
    }
    'stop' {
        docker stop $containerName
    }
    'status' {
        Show-Status
    }
    'info' {
        Show-Info
    }
    'logs' {
        docker logs --tail 200 $containerName
    }
    'open' {
        Start-Process $viewerUrl
    }
    'remove' {
        docker rm -f $containerName
    }
}
