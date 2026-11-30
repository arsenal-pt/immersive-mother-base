[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputPath)
$ErrorActionPreference = 'Stop'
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
$game = 'E:/SteamLibrary/steamapps/common/MGS_TPP/mgsvtpp.exe'
$before = Get-Item -LiteralPath $game
$handle = [IO.File]::Open($game,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
$reader = [IO.BinaryReader]::new($handle)
try {
    if ($reader.ReadUInt16() -ne 0x5a4d) { throw 'Missing MZ header.' }
    $handle.Position = 60
    $pe = $reader.ReadUInt32()
    if ($pe -lt 64 -or $pe -ge 65536) { throw 'Invalid PE header offset.' }
    $handle.Position = $pe
    if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0x8664) { throw 'Unexpected game format.' }
    $sections = $reader.ReadUInt16()
    $timestamp = $reader.ReadUInt32()
    $handle.Position = $pe + 20
    $optional = $reader.ReadUInt16()
    if ($sections -lt 1 -or $sections -gt 96 -or $optional -lt 112 -or $optional -gt 4096) { throw 'Invalid PE table.' }
    $handle.Position = $pe + 24
    if ($reader.ReadUInt16() -ne 0x20b) { throw 'Expected PE32+.' }
    $handle.Position = $pe + 24 + $optional
    $selected = @(
        for ($i=0; $i -lt $sections; $i++) {
            $row = $reader.ReadBytes(40)
            if ($row.Length -ne 40) { throw 'Short section row.' }
            $name = [Text.Encoding]::ASCII.GetString($row,0,8).TrimEnd([char]0)
            if ($name -ne '.edata') { continue }
            [ordered]@{name=$name; rva=[BitConverter]::ToUInt32($row,12); bytes=[BitConverter]::ToUInt32($row,16); fileOffset=[BitConverter]::ToUInt32($row,20); characteristics=[BitConverter]::ToUInt32($row,36)}
        }
    )
    if ($selected.Count -ne 1) { throw 'Expected one stock .edata section.' }
    $sec = $selected[0]
    if (($sec.characteristics -band 0x40000000) -eq 0 -or ($sec.characteristics -band 0x20000000) -ne 0 -or $sec.bytes -gt 12MB -or $sec.bytes -le 0 -or [Int64]$sec.fileOffset + $sec.bytes -gt $handle.Length) { throw 'Unexpected section permissions or bounds.' }
    $handle.Position = $sec.fileOffset
    $body = $reader.ReadBytes([int]$sec.bytes)
    if ($body.Length -ne $sec.bytes) { throw 'Short data read.' }
} finally { $reader.Dispose() }
$after = Get-Item -LiteralPath $game
if ($before.Length -ne $after.Length -or $before.LastWriteTimeUtc.Ticks -ne $after.LastWriteTimeUtc.Ticks) { throw 'Game file changed during read.' }
$full = [UInt64[]]@('d566897f8dcf','8a5adda58132','1ceef08b256e','3b3588ad2bb3','b8a0bf169f98','5c0383ef20fd','05e6b0534d0f','e672a5cf2034','5a3bebafd741','30f36ae2929d' | ForEach-Object { [Convert]::ToUInt64($_,16) })
$lower = [UInt32[]]@('94a7af05','52277fd0','ef98a387' | ForEach-Object { [Convert]::ToUInt32($_,16) })
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
public sealed class StockDataName {
    public int sectionOffset { get; set; }
    public string literal { get; set; }
    public string hash { get; set; }
    public string width { get; set; }
}
public sealed class StockDataNameReview {
    public int completeStrings { get; set; }
    public List<StockDataName> matches { get; set; } = new List<StockDataName>();
    public static StockDataNameReview Check(byte[] data, Func<string,bool,ulong> hash, ulong[] full, uint[] low) {
        var wantFull = new HashSet<ulong>(full);
        var wantLow = new HashSet<uint>(low);
        var result = new StockDataNameReview();
        for (int start = 0; start < data.Length; ) {
            if (data[start] < 32 || data[start] > 126) { start++; continue; }
            int end = start;
            while (end < data.Length && data[end] >= 32 && data[end] <= 126) end++;
            int length = end - start;
            if (end < data.Length && data[end] == 0 && length <= 255) {
                result.completeStrings++;
                string text = Encoding.ASCII.GetString(data,start,length);
                ulong value = hash(text,false);
                uint bits = unchecked((uint)value);
                if (wantFull.Contains(value)) result.matches.Add(new StockDataName { sectionOffset=start, literal=text, hash=value.ToString("x12"), width="48" });
                if (wantLow.Contains(bits)) result.matches.Add(new StockDataName { sectionOffset=start, literal=text, hash=bits.ToString("x8"), width="32" });
            }
            start = end;
        }
        return result;
    }
}
'@
$r = [StockDataNameReview]::Check($body,$hashName,$full,$lower)
$sec['sha256'] = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($body)).ToLowerInvariant()
$o = [ordered]@{
    gamePath=$game; fileBytes=$after.Length; fileWriteUtc=$after.LastWriteTimeUtc.ToString('o')
    peTimestamp=$timestamp; section=$sec; format='Complete contiguous printable ASCII sequences up to 255 bytes followed by NUL in the named section. Text or code elsewhere and wide strings are outside this sample.'
    controls=$controls; hashAssemblies=$assemblyPins; totalStrings=$r.completeStrings; matches=$r.matches
}
$dest = [IO.File]::Open($OutputPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try {
    $writer = [IO.StreamWriter]::new($dest,[Text.UTF8Encoding]::new($false))
    try { $writer.WriteLine(($o | ConvertTo-Json -Depth 8)) } finally { $writer.Dispose() }
} finally { $dest.Dispose() }
Write-Output ("{0} literal matches from {1} complete ASCII strings in {2} declared bytes" -f $r.matches.Count,$r.completeStrings,$sec.bytes)
foreach ($match in $r.matches) { Write-Output ("{0} {1} {2}  section offset 0x{3:x}" -f $match.width,$match.hash,$match.literal,$match.sectionOffset) }
