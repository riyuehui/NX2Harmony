# Send DRAGON QUEST XI S's prepared material to the phone (it stays in ignored folders on the PC and in the app's sandbox).
# Unicorn Overlord's uo/push_uo.ps1 with this game's folders:
#   -GameData  prepared/dqxis/game-data/{runtime-tables.bin,romfs-config.txt,shared-fonts.txt} -> files/game-dqxis
#   -Fonts     prepared/dqxis/shared-fonts/*.bfttf (six)                                     -> files/game-dqxis/fonts
#   -RomFS     prepared/dqxis/romfs/{runtime-index.bin,romfs.bin}                             -> files/game-dqxis
#              (the game's legacy v4 UE4 paks, LZ5-compressed, live inside romfs.bin; merge_xci_dqxis.py packs them)
#   -Seed      prepared/dqxis/seed-build/shaders/dqxis262144/{sb-align.txt,seed.vkpack}       -> files/android/shaders/dqxis262144
#              (the seed script writes both there; DQXIS_SEED_BUILD names another build folder, as for the UO copy;
#              seed.vkpack may also sit in the build folder itself, where the OoT and Z-A seed scripts put it)
#   -Save      prepared/dqxis/<backup>/user-data (account.uid + save/<id>/..., subfolders too) -> files/android/user-data
# The folders are created by libtotk_ohos.so at start (totk_napi.c: files/game-dqxis, its fonts/,
# android/shaders/dqxis262144; hdc file send cannot create folders), so start the app once before the first push:
#   & $hdc @d shell "aa start -b $bundle -a EntryAbility --ps command start"   (then aa force-stop)
# For -Save start it once to the title (the runtime makes user-data/save/<id>; the save's own subfolders, if any, appear
# once the game has saved there), then send: it replaces that save's files.
# Checks before anything is sent (-DryRun stops after them): every local file exists; every target folder exists on the
# phone (only a DQXIS build makes files/game-dqxis, GAME_DATA_DIR); /data has room for what is sent plus 1 GiB (df; files
# being replaced count as free). The app is stopped before the RomFS and the seed go (it maps both). A file of 256 MiB or
# more waits for dqxis\heavy_gate.ps1 first (another project on this PC may be benchmarking); each sent file's size is
# checked on the phone afterwards.
#   native-harmonyos\dqxis\push_dqxis.ps1 -GameData -Fonts -RomFS -Seed
param([switch]$GameData, [switch]$Fonts, [switch]$RomFS, [switch]$Seed, [string]$Save = '', [switch]$DryRun)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\..\ohos_env.ps1"
# This project's package name (ohos_env.ps1's default is Kirby Star Allies': that file is shared, not this game's).
if (-not $env:TOTK_OHOS_BUNDLE) { $bundle = 'nx2h.u000000.dqxis' }
. "$PSScriptRoot\heavy_gate.ps1"
$files = '/data/storage/el2/base/haps/entry/files'          # the app's view (hdc file send -b)
$real = "/data/app/el2/100/base/$bundle/haps/entry/files"   # the same folder for hdc shell
$prep = Join-Path $port 'prepared\dqxis'
$shaders = 'android/shaders/dqxis262144'
$big = 256MB
function Sh([string]$c) { (& $hdc @d shell $c | Out-String).Trim() }

$plan = [System.Collections.Generic.List[object]]::new()
function Add-Send([string]$local, [string]$remote) {
    if (-not (Test-Path -LiteralPath $local -PathType Leaf)) { throw "missing $local" }
    $plan.Add([pscustomobject]@{ Local = $local; Remote = $remote; Bytes = (Get-Item -LiteralPath $local).Length })
}
if ($GameData) { foreach ($f in 'runtime-tables.bin', 'romfs-config.txt', 'shared-fonts.txt') { Add-Send "$prep\game-data\$f" "game-dqxis/$f" } }
if ($Fonts) {
    $set = @(Get-ChildItem "$prep\shared-fonts\*.bfttf")
    if ($set.Count -ne 6) { throw "$prep\shared-fonts has $($set.Count) .bfttf files, the runtime wants six" }
    $set | ForEach-Object { Add-Send $_.FullName "game-dqxis/fonts/$($_.Name)" }
}
if ($RomFS) { foreach ($f in 'runtime-index.bin', 'romfs.bin') { Add-Send "$prep\romfs\$f" "game-dqxis/$f" } }
if ($Seed) {
    $build = if ($env:DQXIS_SEED_BUILD) { $env:DQXIS_SEED_BUILD } else { Join-Path $prep 'seed-build' }
    $dir = Join-Path $build 'shaders\dqxis262144'
    $pack = Join-Path $dir 'seed.vkpack'
    if (-not (Test-Path -LiteralPath $pack)) { $pack = Join-Path $build 'seed.vkpack' }
    Add-Send (Join-Path $dir 'sb-align.txt') "$shaders/sb-align.txt"
    Add-Send $pack "$shaders/seed.vkpack"
}
if ($Save) {
    $src = Join-Path $prep "$Save\user-data"
    if (-not (Test-Path (Join-Path $src 'account.uid'))) { throw "no user-data backup at $src" }
    Add-Send (Join-Path $src 'account.uid') 'android/user-data/account.uid'
    if (-not (Test-Path -LiteralPath (Join-Path $src 'save') -PathType Container)) { throw "no save folder in $src" }
    $base = (Get-Item -LiteralPath (Join-Path $src 'save')).FullName.TrimEnd('\')
    Get-ChildItem -LiteralPath $base -Directory | ForEach-Object {   # save/<id>/..., every file at any depth
        Get-ChildItem -LiteralPath $_.FullName -File -Recurse | ForEach-Object {
            Add-Send $_.FullName ('android/user-data/save/' + $_.FullName.Substring($base.Length + 1).Replace('\', '/'))
        }
    }
}
if (-not $plan.Count) { 'nothing to send: give -GameData, -Fonts, -RomFS, -Seed and/or -Save <backup>'; return }

# The target folders: present only once a DQXIS build of this bundle has started.
foreach ($dir in @($plan | ForEach-Object { $_.Remote -replace '/[^/]+$', '' } | Sort-Object -Unique)) {
    if ((Sh "[ -d $real/$dir ] && echo present || echo absent") -notmatch 'present') {
        if ($dir -like 'android/user-data*') {
            throw "files/$dir is not on the phone for ${bundle}: hdc cannot make folders, so start the game to the title and let it save once (it makes user-data/save/<id> and the save's own folders), then aa force-stop and send"
        }
        throw "files/$dir is not on the phone for ${bundle}: install the DQXIS build and start it once (aa start -b $bundle -a EntryAbility --ps command start), then aa force-stop"
    }
}
# Room on /data: what is sent, less what it replaces, plus 1 GiB.
$need = [long]($plan | Measure-Object Bytes -Sum).Sum
$replaced = [long]0
foreach ($p in $plan) { $s = Sh "stat -c %s $real/$($p.Remote) 2>/dev/null"; if ($s -match '^\d+$') { $replaced += [long]$s } }
$df = Sh 'df -k /data'
# The phone reports /data under whatever mount the shell sees first (here a debug HAP's sandbox path), so the row is the
# first after the header with a numeric Available column, whatever its mount point; a long line may wrap.
$rows = @($df -split "`r?`n" | Where-Object { $_ -and $_ -notmatch '^Filesystem' })
$cols = ($rows -join ' ').Trim() -split '\s+'
$pct = [array]::FindIndex($cols, [Predicate[string]]{ param($c) $c -match '^\d+%$' })
if ($pct -lt 1 -or $cols[$pct - 1] -notmatch '^\d+$') { throw "df -k /data: no Available column in`n$df" }
$avail = [long]$cols[$pct - 1] * 1KB   # ... Available Use% Mounted-on
"{0} files, {1:N0} MiB to send ({2:N0} MiB replaced); /data has {3:N0} MiB free" -f $plan.Count, ($need / 1MB), ($replaced / 1MB), ($avail / 1MB)
if ($need - $replaced + 1GB -gt $avail) { throw ("not enough room on /data: {0:N0} MiB needed with the 1 GiB margin" -f (($need - $replaced + 1GB) / 1MB)) }
if ($DryRun) { $plan | ForEach-Object { "  {0} -> files/{1} ({2:N0} bytes)" -f $_.Local, $_.Remote, $_.Bytes }; return }

if ($RomFS -or $Seed -or $Save) { $null = Sh "aa force-stop $bundle" }   # the app maps romfs.bin and the pack it opened
foreach ($p in $plan) {
    if ($p.Bytes -ge $big) { Wait-HeavyGate "push $(Split-Path $p.Local -Leaf)" }
    $t0 = Get-Date
    $r = (& $hdc @d file send -b $bundle $p.Local "$files/$($p.Remote)" | Out-String).Trim()
    $sec = [math]::Max(0.001, ((Get-Date) - $t0).TotalSeconds)
    $last = ($r -split "`r?`n")[-1]
    if ($r -match '\[Fail\]') { throw "hdc file send $($p.Local): $r" }
    $got = Sh "stat -c %s $real/$($p.Remote)"
    if ($got -ne "$($p.Bytes)") { throw "files/$($p.Remote) is $got bytes on the phone, $($p.Bytes) here ($last)" }
    "{0} -> files/{1}: {2} ({3:N0} s, {4:N1} MB/s)" -f (Split-Path $p.Local -Leaf), $p.Remote, $last, $sec, ($p.Bytes / 1MB / $sec)
}