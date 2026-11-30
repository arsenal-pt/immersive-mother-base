param(
    [Parameter(Mandatory)][string]$Editor,
    [Parameter(Mandatory,ParameterSetName='Paths')][string[]]$Cases,
    [Parameter(Mandatory,ParameterSetName='Forwarded')][string]$CaseData,
    [Parameter(Mandatory)][string]$Output
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
function Assert-True($Condition, $Message) {
    if (-not $Condition) { throw $Message }
}
function File-Sha([string]$Path) {
    $algorithm = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($Path)
    try { return [BitConverter]::ToString($algorithm.ComputeHash($stream)).Replace('-','').ToLowerInvariant() }
    finally { $stream.Dispose(); $algorithm.Dispose() }
}
function Read-Form([string]$Path) {
    $document = [FvTwool.Fv2]::new()
    $original = [Console]::Out
    $messages = [IO.StringWriter]::new()
    try {
        [Console]::SetOut($messages)
        $document.Read($Path)
    } finally {
        [Console]::SetOut($original)
    }
    Assert-True ($messages.ToString().Trim().Length -eq 0) "FvTwool reported an error reading $Path"
    return $document
}
function Write-Form($Document, [string]$Path) {
    $original = [Console]::Out
    $messages = [IO.StringWriter]::new()
    try {
        [Console]::SetOut($messages)
        $Document.Write($Path)
    } finally {
        [Console]::SetOut($original)
    }
    Assert-True ($messages.ToString().Trim().Length -eq 0) "FvTwool reported an error writing $Path"
}
function All-Fields($Document, [bool]$IncludeAttachments) {
    $variables = @(foreach ($entry in $Document.variableDataEntries) {
        [ordered]@{type=$entry.typeEnum; unknown=$entry.unknown0; subCount=$entry.subEntryCount
            meshCount=$entry.meshGroupCount; textureCount=$entry.textureSwapCount; unknown1=$entry.unknown1
            boneCount=$entry.boneModelAttachmentCount; cnpCount=$entry.cnpModelAttachmentCount; entries=$entry.variableDataSubEntries }
    })
    $materials = @(foreach ($m in $Document.materialParameterEntries) {
        ,@($m[0],$m[1],$m[2],$m[3])
    })
    $fields = [ordered]@{signature=$Document.signature.ToString('x16'); textures=$Document.textureCount
        unknown=$Document.unknown0; hidden=$Document.hideMeshGroupEntries; shown=$Document.showMeshGroupEntries
        swaps=$Document.textureSwapEntries; bones=$Document.boneModelAttachEntries; variables=$variables; materials=$materials }
    if ($IncludeAttachments) {
        $fields['attachments'] = $Document.cnpModelAttachEntries
        $fields['files'] = @(foreach ($file in $Document.externalFileEntries) { $file.ToString('x16') })
    }
    return (ConvertTo-Json -InputObject $fields -Compress -Depth 16)
}
# FvTwool 1.5.1 is a 32-bit .NET Framework application.
if ($PSCmdlet.ParameterSetName -eq 'Forwarded') {
    $json = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($CaseData))
    $paths = ConvertFrom-Json -InputObject $json
    $Cases = @(foreach ($path in $paths) { [string]$path })
}
if ([IntPtr]::Size -ne 4) {
    $runtime = Join-Path $env:WINDIR 'SysWOW64/WindowsPowerShell/v1.0/powershell.exe'
    $data = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject @($Cases) -Compress))
    & $runtime -NoLogo -NoProfile -NonInteractive -File $PSCommandPath -Editor $Editor -CaseData ([Convert]::ToBase64String($data)) -Output $Output
    if ($LASTEXITCODE -ne 0) { throw "The 32-bit publisher check exited with $LASTEXITCODE" }
    return
}
$Editor = (Resolve-Path -LiteralPath $Editor).Path
$hashDll = Join-Path (Split-Path -Parent $Editor) 'CityHash.dll'
Assert-True ((File-Sha $Editor) -eq 'e9761db87e2a39f9bea88d41d0ea2b04875297972ee57ccc69dce06dc1f0f914') 'Unexpected FvTwool binary'
Assert-True ((File-Sha $hashDll) -eq '664664a75f69b01e7dfefd2b143e37f1138f8a16ab4655f053fb9a56ab3611fb') 'Unexpected hash implementation'
[void][Reflection.Assembly]::LoadFrom($Editor)
$blade = [FvTwool.Hashing]::HashFileNameWithExtension('/Assets/tpp/weapon/bld/Scenes/bl00_main0_def.fmdl')
Assert-True ($blade.ToString('x16') -eq '84a356f302d4a100') 'Publisher decoded a different model path'
Assert-True (-not [IO.Directory]::Exists($Output)) 'Choose a new verification directory'
$destination = [IO.Directory]::CreateDirectory($Output).FullName
$results = @(for ($case = 0; $case -lt $Cases.Length; $case++) {
    $folder = (Resolve-Path -LiteralPath $Cases[$case]).Path
    $receipt = Get-Content -LiteralPath (Join-Path $folder 'HAND-PROP-VARIATIONS.json') -Raw | ConvertFrom-Json
    $blade = [FvTwool.Hashing]::HashFileNameWithExtension($receipt.model)
    Assert-True ($blade.ToString('x16') -ceq $receipt.modelCode) 'Publisher decoded a different receipt model'
    $originalPath = Join-Path $folder $receipt.restore
    Assert-True ((File-Sha $originalPath) -eq $receipt.originalSha256) 'Duty original differs from source'
    $base = Read-Form $originalPath
    foreach ($item in $receipt.variants.PSObject.Properties) {
        $side = $item.Name
        $entry = $item.Value
        $hash = [FvTwool.Hashing]::HashFileNameLegacy($side, $true)
        Assert-True ($hash.ToString('x16').Substring(8) -eq $entry.code) 'Publisher socket hash differs'
        $path = Join-Path $folder $entry.file
        Assert-True ((File-Sha $path) -eq $entry.sha256) 'Variation differs from receipt'
        $decoded = Read-Form $path
        Assert-True ((All-Fields $base $false) -ceq (All-Fields $decoded $false)) 'Existing decoded variation fields changed'
        Assert-True ($decoded.cnpModelAttachmentCount -eq $base.cnpModelAttachmentCount + 1) 'Incorrect attachment count'
        for ($i = 0; $i -lt $base.cnpModelAttachmentCount; $i++) {
            Assert-True ($decoded.cnpModelAttachEntries[$i].Equals($base.cnpModelAttachEntries[$i])) 'A previous CNP attachment changed'
        }
        $model = $decoded.cnpModelAttachEntries[-1]
        $priorFiles = @($base.externalFileEntries)
        $hasModel = $blade -in $priorFiles
        Assert-True ($decoded.externalFileSectionCount -eq $base.externalFileSectionCount + [int](-not $hasModel)) 'Unexpected external file count'
        for ($i = 0; $i -lt $base.externalFileSectionCount; $i++) {
            Assert-True ($decoded.externalFileEntries[$i] -eq $base.externalFileEntries[$i]) 'Existing external reference changed'
        }
        Assert-True ($model.cnpStrCode32.ToString('x8') -ceq $entry.code -and $model.emptyStrCode32.ToString('x8') -ceq 'bf169f98') 'Wrong hand record'
        Assert-True ($model.fmdlIndex -ge 0 -and $decoded.externalFileEntries[$model.fmdlIndex] -eq $blade) 'Wrong attached model'
        $optional = @($model.frdvIndex, $model.unknownIndex0, $model.unknownIndex1, $model.simIndex, $model.unknownIndex2)
        Assert-True (@($optional | Where-Object { $_ -ne -1 }).Count -eq 0) 'Unexpected optional attachments'
        $roundtrip = Join-Path $destination ("case-{0}-{1}.fv2" -f $case,$side)
        Write-Form $decoded $roundtrip
        $reread = Read-Form $roundtrip
        Assert-True ((All-Fields $decoded $true) -ceq (All-Fields $reread $true)) 'Publisher round-trip changed decoded fields'
        [ordered]@{source=$receipt.source; original=$receipt.originalSha256; socket=$side; model=$blade.ToString('x16')
            copy=$entry.sha256; publisherCopy=(File-Sha $roundtrip); publisherByteExact=((File-Sha $roundtrip) -eq $entry.sha256)
            priorVariableTypes=@($base.variableDataEntries | ForEach-Object {$_.typeEnum}); priorFiles=$base.externalFileSectionCount}
    }
})
$record = [ordered]@{editor=(File-Sha $Editor); cases=$Cases.Count; variants=$results; nativeGameplay=$false}
[IO.File]::WriteAllText((Join-Path $destination 'PUBLISHER-REOPEN.json'), (ConvertTo-Json -InputObject $record -Depth 12), [Text.UTF8Encoding]::new($false))
Write-Output ("Publisher read/write checks passed ({0})." -f $results.Count)
