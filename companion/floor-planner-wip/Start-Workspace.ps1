param(
    [int]$Port = 8786,
    [string]$StateRoot,
    [switch]$Preview
)
$ErrorActionPreference = 'Stop'
$packetRoot = $PSScriptRoot
$old = Join-Path (Split-Path $packetRoot -Parent) 'motherbase-floorplanner-20261103'
$geometry = "$old/geometry/planner-geometry.json"
$wrapper = "$packetRoot/Run-Planner-Owned.py"
if ($Preview) {
    if ($Port -ne 8787 -or !$StateRoot) { throw 'Preview uses port 8787 and an isolated draft directory' }
    $state = (Resolve-Path -LiteralPath $StateRoot).Path
    $qa = (Resolve-Path -LiteralPath "$packetRoot/qa").Path + [IO.Path]::DirectorySeparatorChar
    if (!$state.StartsWith($qa,[StringComparison]::OrdinalIgnoreCase)) { throw 'Preview state must be under this packet QA directory' }
} else {
    if ($Port -ne 8786 -or $StateRoot) { throw 'The workspace uses port 8786 and the existing draft directory' }
    $state = "$old/user-plan"
}
function Hash([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
if ((Hash $geometry) -ne 'fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79') { throw 'Geometry changed' }
$manifest = Get-Content -Raw -LiteralPath "$packetRoot/SOURCE-ALLOWLIST.json" | ConvertFrom-Json
foreach ($file in $manifest.files) {
    if ((Hash "$packetRoot/$($file.path)") -ne $file.sha256) { throw "Source changed: $($file.path)" }
}
$portPattern = '^\s*TCP\s+\S+:' + $Port + '\s+\S+\s+LISTENING\s+'
if (netstat.exe -ano -p TCP | Select-String -Pattern $portPattern) { throw "Port $Port already has a listener" }
$run = "$packetRoot/runtime/" + [Guid]::NewGuid().ToString('N')
New-Item -ItemType Directory -Path $run,"$run/temp" | Out-Null
$env:TEMP = "$run/temp"
$env:TMP = "$run/temp"
$env:PYTHONPYCACHEPREFIX = "$run/temp/pycache"
$argv = '-B "{0}" --run-root "{1}" --state-root "{2}" --geometry "{3}" --port {4}' -f $wrapper,$run,$state,$geometry,$Port
$owned = Start-Process -FilePath 'C:/Python314/python.exe' -ArgumentList $argv -WorkingDirectory $packetRoot -WindowStyle Hidden -RedirectStandardOutput "$run/stdout.log" -RedirectStandardError "$run/stderr.log" -PassThru
$receipt = [ordered]@{pid=$owned.Id; nativeStartUtc=$owned.StartTime.ToUniversalTime().ToString('o'); runRoot=$run; stateRoot=$state; port=$Port; wrapperSHA256=(Hash $wrapper)}
$receipt | ConvertTo-Json | Set-Content -LiteralPath "$run/LAUNCH.json" -Encoding utf8NoBOM
$deadline = [DateTime]::UtcNow.AddSeconds(10)
while (!(Test-Path -LiteralPath "$run/READY.json") -and !$owned.HasExited -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 180 }
if (!(Test-Path -LiteralPath "$run/READY.json")) {
    Get-Content -LiteralPath "$run/stderr.log" -TotalCount 30
    throw "Workspace did not report ready: $run"
}
$response = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/" -TimeoutSec 6
if ($response.StatusCode -ne 200 -or $response.Content -notmatch 'map-geometry.js') { throw 'Workspace identity did not match the prepared build' }
$name = if ($Preview) {'PREVIEW-RUN.txt'} else {'CURRENT-RUN.txt'}
[IO.File]::WriteAllText("$packetRoot/$name",$run,[Text.UTF8Encoding]::new($false))
$receipt | ConvertTo-Json
