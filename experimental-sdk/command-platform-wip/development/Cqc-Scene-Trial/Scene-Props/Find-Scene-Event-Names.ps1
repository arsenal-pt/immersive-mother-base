[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputPath)
$ErrorActionPreference = 'Stop'
$dictionary = 'E:/MGSV Modding/Tools/Dictionaries/mgsv-lookup-strings-0d50b08a0e348e270abfff1c97cebf4454ac2b83'
$tool = 'E:/MGSV Modding/Tools/GzsTool'
$assemblyPins = [ordered]@{
    'CityHash.dll' = 'def6c4506d461b65e4059b2936b2cbd5f852ba5d1d8a1a527f1c0e6dc7008c8f'
    'GzsTool.Core.dll' = 'bd641918bbcd6d7efcee7f1dcbb8de2879355220ff04d10c5e05e2e31d8449b7'
}
foreach ($name in $assemblyPins.Keys) {
    $file = Join-Path $tool $name
    if ((Get-FileHash -LiteralPath $file).Hash -ne $assemblyPins[$name]) { throw "Hashing library differs: $name" }
    $null = [Reflection.Assembly]::LoadFrom($file)
}
if ([IO.File]::Exists($OutputPath)) { throw 'Output already exists.' }
$hashMethod = [GzsTool.Core.Utility.Hashing].GetMethod('HashFileNameLegacy')
$hashName = [Delegate]::CreateDelegate([Func[string,bool,UInt64]], $hashMethod)
$controls = [ordered]@{
    'HM_bl00_main0_def' = '8a5adda58132'
    'HM_bl00_main0_def1' = '22ee40c58fa2'
    'ExecCommand' = '575b2379c011'
}
foreach ($name in $controls.Keys) {
    if ($hashName.Invoke($name,$false).ToString('x12') -ne $controls[$name]) { throw "Unexpected event hash for $name" }
}
# Whole, case-sensitive strings only. Comparing 32-bit fields separately does not assign them an operation.
$longs = [UInt64[]]@('d566897f8dcf','8a5adda58132','1ceef08b256e','3b3588ad2bb3','b8a0bf169f98','5c0383ef20fd','05e6b0534d0f','e672a5cf2034','5a3bebafd741','30f36ae2929d' | ForEach-Object { [Convert]::ToUInt64($_,16) })
$shorts = [UInt32[]]@('94a7af05','52277fd0','ef98a387' | ForEach-Object { [Convert]::ToUInt32($_,16) })
Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
public sealed class SceneLiteralMatch {
    public string width { get; set; }
    public string hash { get; set; }
    public string literal { get; set; }
    public int line { get; set; }
}
public sealed class SceneLiteralScan {
    public int lines { get; set; }
    public List<SceneLiteralMatch> matches { get; set; } = new List<SceneLiteralMatch>();
    public static SceneLiteralScan Read(byte[] raw, Func<string,bool,ulong> hashName, ulong[] full, uint[] lower) {
        var wantFull = new HashSet<ulong>(full);
        var wantLower = new HashSet<uint>(lower);
        var result = new SceneLiteralScan();
        using (var reader = new StreamReader(new MemoryStream(raw,false),new UTF8Encoding(false,true),true)) {
            string name;
            while ((name = reader.ReadLine()) != null) {
                result.lines++;
                if (name.Length == 0) continue;
                ulong value = hashName(name,false);
                if (wantFull.Contains(value))
                    result.matches.Add(new SceneLiteralMatch {width="48",hash=value.ToString("x12"),literal=name,line=result.lines});
                uint low = unchecked((uint)value);
                if (wantLower.Contains(low))
                    result.matches.Add(new SceneLiteralMatch {width="32",hash=low.ToString("x8"),literal=name,line=result.lines});
            }
        }
        return result;
    }
}
'@
$files = @('Strings/tpp-evf.txt','Strings/tpp-fcnp.txt','Strings/tpp-gskl.txt','Strings/tpp-fsd.txt','Strings/tpp-parts.txt','Strings/tpp-vfx.txt','FmdlTool/fmdl_dictionary.txt','Strings/tpp-lua.txt','Strings/tpp-cityhash-logs_unique.txt','Strings/tpp-fox2.txt')
$manifest = [Collections.Generic.List[object]]::new()
$totalBytes = 0L
foreach ($rel in $files) {
    $path = Join-Path $dictionary $rel
    $bytes = [IO.FileInfo]::new($path).Length
    if ($bytes -gt 26MB -or ($totalBytes + $bytes) -gt 40MB) { throw 'Unexpected dictionary size.' }
    $body = [IO.File]::ReadAllBytes($path)
    if ($bytes -ne $body.Length) { throw 'Dictionary changed.' }
    $sha = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($body)).ToLowerInvariant()
    $row = [SceneLiteralScan]::Read($body,$hashName,$longs,$shorts)
    $manifest.Add([ordered]@{file=$rel; bytes=$bytes; sha256=$sha; lines=$row.lines; matches=$row.matches})
    $totalBytes += $bytes
}
$result = [ordered]@{
    description='Exact literals for the stored frame 3397 event and the same integer sequence at 8310. A matching integer spelling alone does not establish parameter type or behavior.'
    dictionaryRevision='0d50b08a0e348e270abfff1c97cebf4454ac2b83'; hashAssemblies=$assemblyPins
    hashControls=$controls; rawBytesRead=$totalBytes; files=$manifest
}
$stream = [IO.File]::Open($OutputPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try {
    $writer = [IO.StreamWriter]::new($stream,[Text.UTF8Encoding]::new($false))
    try { $writer.WriteLine(($result | ConvertTo-Json -Depth 8)) } finally { $writer.Dispose() }
} finally { $stream.Dispose() }
foreach ($row in $manifest) {
    foreach ($match in $row.matches) { Write-Output ("{0} {1} {2}  {3} line {4}" -f $match.width,$match.hash,$match.literal,$row.file,$match.line) }
}
Write-Output ("Searched {0} bytes in {1} stock string sources" -f $totalBytes,$manifest.Count)
