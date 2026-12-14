# The test kit for a friend's phone: one folder with the signed HAP (the friend's sideload tool re-signs it), the game data
# under data\ in the app's files\ layout (romfs.bin as a hard link on the same volume and never rebuilt; the rest copied,
# since the seed script and the export rewrite them in place and a hard link would change the kit with them, or a
# half-written pack would land in it; nothing is converted), hdc.exe with its DLL and NOTICE from the SDK's toolchains
# (OpenHarmony, Apache-2.0), the kit's own scripts and double-click .cmd launchers. The data is the user's own game
# material: the kit is for the two testers only, never published (artifacts\ is ignored by git).
# Kirby Star Allies' ksa/make_kit.ps1 with this game's folders. The kit's own scripts are ksa\kit\'s (push.ps1,
# collect.ps1, README.txt): this project has not ported them into botw\kit yet, so with none there the kit is built without
# them (the data and the HAP, and a warning), and the hdc push is hand work until they exist.
#   native-harmonyos\botw\make_kit.ps1 [-Tag botw-a1] [-Name botw-kit-test] [-Copy]
#   -> artifacts\kit\<Name>\   (default name botw-kit-<date-time>; -Copy copies romfs.bin too)
param([string]$Tag = '', [string]$Name = '', [switch]$Copy)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\..\ohos_env.ps1"
$prep = Join-Path $port 'prepared\botw'
$kitSrc = Join-Path $PSScriptRoot 'kit'

# the HAP: the given tag, else the newest signed botw-a* HAP (by the HAP's own time, not its folder's)
$rel = Join-Path $port 'artifacts\release'
if (-not $Tag) {
    $last = Get-ChildItem $rel -Directory -Filter 'botw-a*' | ForEach-Object { Get-Item -LiteralPath (Join-Path $_.FullName "totk-harmonyos-$($_.Name)-signed.hap") -ErrorAction SilentlyContinue } |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $last) { throw "no signed botw-a* HAP under $rel" }
    $Tag = $last.Directory.Name
}
$hap = Join-Path $rel "$Tag\totk-harmonyos-$Tag-signed.hap"
if (-not (Test-Path -LiteralPath $hap)) { throw "missing $hap" }

if (-not $Name) { $Name = 'botw-kit-' + (Get-Date -Format 'yyyyMMdd-HHmm') }
$out = Join-Path $port "artifacts\kit\$Name"
if (Test-Path -LiteralPath $out) { throw "$out exists: give another -Name" }
New-Item -ItemType Directory -Force $out | Out-Null

# data\ in the app's files\ layout: what push_botw.ps1 -GameData -Fonts -RomFS -Seed sends
$data = @(
    @{ From = "$prep\game-data\runtime-tables.bin"; To = 'game-botw\runtime-tables.bin' },
    @{ From = "$prep\game-data\romfs-config.txt"; To = 'game-botw\romfs-config.txt' },
    @{ From = "$prep\game-data\shared-fonts.txt"; To = 'game-botw\shared-fonts.txt' },
    @{ From = "$prep\romfs\runtime-index.bin"; To = 'game-botw\runtime-index.bin' },
    @{ From = "$prep\romfs\romfs.bin"; To = 'game-botw\romfs.bin' },
    @{ From = "$prep\seed-build\shaders\botw917504\sb-align.txt"; To = 'android\shaders\botw917504\sb-align.txt' },
    @{ From = "$prep\seed-build\shaders\botw917504\seed.vkpack"; To = 'android\shaders\botw917504\seed.vkpack' }
)
$fonts = @(Get-ChildItem "$prep\shared-fonts\*.bfttf")
if ($fonts.Count -ne 6) { throw "$prep\shared-fonts has $($fonts.Count) .bfttf files, the runtime wants six" }
$fonts | ForEach-Object { $data += @{ From = $_.FullName; To = "game-botw\fonts\$($_.Name)" } }
# romfs-config.txt is "KEY value" (game_data_ohos.py; the runtime reads it with runtime_game_number)
$line = Get-Content -LiteralPath "$prep\game-data\romfs-config.txt" | Where-Object { $_ -match '^ROMFS_IMAGE_SIZE[ =]+\d+\s*$' } | Select-Object -First 1
if (-not $line) { throw "$prep\game-data\romfs-config.txt has no ROMFS_IMAGE_SIZE line" }
$romfsSize = [long](($line -replace '^ROMFS_IMAGE_SIZE[ =]+', '').Trim())
if ($romfsSize -ne (Get-Item -LiteralPath "$prep\romfs\romfs.bin").Length) { throw "romfs.bin is not the size romfs-config.txt names ($romfsSize)" }

$links = 0; $copies = 0; $bytes = [long]0
foreach ($f in $data) {
    if (-not (Test-Path -LiteralPath $f.From -PathType Leaf)) { throw "missing $($f.From)" }
    $dst = Join-Path $out ('data\' + $f.To)
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    $linked = $false
    if (-not $Copy -and $f.To -eq 'game-botw\romfs.bin') { try { New-Item -ItemType HardLink -Path $dst -Target $f.From | Out-Null; $linked = $true; $links++ } catch { } }
    if (-not $linked) { Copy-Item -LiteralPath $f.From -Destination $dst; $copies++ }
    $bytes += (Get-Item -LiteralPath $f.From).Length
}

# the list push.ps1 pushes (anything else the friend drops into data\ is not pushed; a stray .vkpack stops it)
[IO.File]::WriteAllText((Join-Path $out 'data-files.txt'),
    "# push.ps1 pushes these files under data\ (paths with /), nothing else`r`n" + (($data | ForEach-Object { $_.To.Replace('\', '/') }) -join "`r`n") + "`r`n",
    (New-Object System.Text.ASCIIEncoding))

# the HAP, hdc, then the kit's scripts (UTF-8 with BOM: Windows PowerShell 5.1 needs it for the Chinese text), the
# launchers and the README, when this project has its own botw\kit
$hapName = Split-Path $hap -Leaf
Copy-Item -LiteralPath $hap -Destination (Join-Path $out $hapName)
$tools = Split-Path $hdc
New-Item -ItemType Directory -Force (Join-Path $out 'hdc') | Out-Null
foreach ($t in 'hdc.exe', 'libusb_shared.dll', 'NOTICE.txt') {
    $src = Join-Path $tools $t
    if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $out "hdc\$t") }
    elseif ($t -ne 'NOTICE.txt') { throw "missing $src" }
}
$kitScripts = @('push.ps1', 'collect.ps1', 'README.txt') | Where-Object { Test-Path -LiteralPath (Join-Path $kitSrc $_) }
if ($kitScripts.Count -eq 0) {
    Write-Warning "no kit scripts at $kitSrc yet (port ksa\kit's push.ps1, collect.ps1 and README.txt here): the kit has the data, the HAP and hdc only"
} else {
    $bom = New-Object System.Text.UTF8Encoding($true)
    foreach ($s in $kitScripts) {
        if ($s -eq 'README.txt') { continue }
        [IO.File]::WriteAllText((Join-Path $out $s), [IO.File]::ReadAllText((Join-Path $kitSrc $s), [Text.Encoding]::UTF8), $bom)
    }
    if (Test-Path -LiteralPath (Join-Path $kitSrc 'README.txt')) {
        $readme = [IO.File]::ReadAllText((Join-Path $kitSrc 'README.txt'), [Text.Encoding]::UTF8).Replace('{HAP}', $hapName).Replace("`r`n", "`n").Replace("`n", "`r`n")
        [IO.File]::WriteAllText((Join-Path $out 'README.txt'), $readme, $bom)
    }
    $launch = @{ '推送数据.cmd' = 'push.ps1'; '收集日志.cmd' = 'collect.ps1' }
    foreach ($k in $launch.Keys) {
        if (-not (Test-Path -LiteralPath (Join-Path $kitSrc $launch[$k]))) { continue }
        $cmd = "@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -File ""%~dp0$($launch[$k])"" %*`r`npause`r`n"
        [IO.File]::WriteAllText((Join-Path $out $k), $cmd, (New-Object System.Text.ASCIIEncoding))
    }
}

"kit: $out"
"  HAP $hapName ($Tag), hdc from $tools"
"  data: {0} files, {1:N0} MiB ({2} hard links, {3} copies)" -f $data.Count, ($bytes / 1MB), $links, $copies
