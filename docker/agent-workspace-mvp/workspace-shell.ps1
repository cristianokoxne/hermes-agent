[CmdletBinding()]
param(
    [ValidateSet('start', 'status', 'open')]
    [string]$Action = 'start'
)

$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $PSCommandPath
$shellPort = 19080
$shellUrl = "http://127.0.0.1:$shellPort"
$hermesPython = Join-Path $env:LOCALAPPDATA 'hermes\hermes-agent\venv\Scripts\python.exe'
$shellServer = Join-Path $scriptRoot 'shell_server.py'

function Test-ShellRunning {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 "$shellUrl/api/status"
        return $response.StatusCode -eq 200
    }
    catch {
        return $false
    }
}

function Start-Shell {
    & (Join-Path $scriptRoot 'workspace-mvp.ps1') start
    if (-not (Test-ShellRunning)) {
        if (-not (Test-Path -LiteralPath $hermesPython)) {
            throw "Hermes Python runtime not found at $hermesPython"
        }
        Start-Process -FilePath $hermesPython `
            -ArgumentList ('"{0}"' -f $shellServer) `
            -WorkingDirectory $scriptRoot `
            -WindowStyle Hidden
        for ($attempt = 0; $attempt -lt 20 -and -not (Test-ShellRunning); $attempt++) {
            Start-Sleep -Milliseconds 250
        }
    }
    Invoke-RestMethod -Method Post -Uri "$shellUrl/api/bootstrap" | Out-Null
    Start-Process $shellUrl
}

switch ($Action) {
    'start' { Start-Shell }
    'status' {
        if (Test-ShellRunning) {
            Invoke-RestMethod -Uri "$shellUrl/api/status" | ConvertTo-Json -Depth 5
        }
        else {
            Write-Host "Shell is not running. Start it with: .\workspace-shell.ps1 start" -ForegroundColor Yellow
        }
    }
    'open' {
        if (-not (Test-ShellRunning)) { Start-Shell } else { Start-Process $shellUrl }
    }
}
