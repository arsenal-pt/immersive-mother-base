param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$url = 'http://127.0.0.1:8786/'
function Test-Planner {
    try {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 2
    } catch {
        if ($null -ne $_.Exception.Response) { throw 'Port 8786 returned an unexpected response.' }
        return $false
    }
    if ($response.StatusCode -ne 200 -or $response.Content -notmatch 'map-geometry\.js') {
        throw 'Port 8786 belongs to another application.'
    }
    return $true
}
if ($CheckOnly) { Test-Planner; return }
$gate = New-Object System.Threading.Mutex($false,'Local\ImmersiveMotherBaseFloorPlanner')
$held = $false
try {
    try { $held = $gate.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $held = $true }
    if (!$held) { return }
    if (!(Test-Planner)) {
        $config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'planner.json') -Raw | ConvertFrom-Json
        $launcher = Get-Item -LiteralPath $config.launcher
        if ($launcher.Name -ne 'Start-Workspace.ps1' -or (Get-FileHash -LiteralPath $launcher.FullName).Hash -ne $config.sha256) {
            throw 'The registered planner launcher has changed. Register it again with the menu installer.'
        }
        $shell = (Get-Item -LiteralPath $config.powerShell).FullName
        if ([IO.Path]::GetFileName($shell) -ne 'pwsh.exe') { throw 'The registered PowerShell 7 executable is unavailable.' }
        $argsForPlanner = '-NoLogo -NoProfile -NonInteractive -File "' + $launcher.FullName + '"'
        $process = Start-Process -FilePath $shell -ArgumentList $argsForPlanner -WorkingDirectory $launcher.DirectoryName -WindowStyle Hidden -PassThru
        if (!$process.WaitForExit(25000) -or $process.ExitCode -ne 0 -or !(Test-Planner)) {
            throw 'The registered planner did not start on port 8786.'
        }
    }
    Start-Process -FilePath $url
} catch {
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'last-error.txt'),$_.Exception.Message)
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
