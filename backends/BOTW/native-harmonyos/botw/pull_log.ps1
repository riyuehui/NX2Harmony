# Pull the running game's log (no restart) to artifacts\runs\<Tag>.log and print its tail without the periodic lines
# (Kirby Star Allies' ksa/pull_log.ps1 with this game's names).
#   native-harmonyos\botw\pull_log.ps1 -Tag botw-a1 [-Wait 50] [-Lines 40] [-Grep <regex>]
param([Parameter(Mandatory = $true)][string]$Tag, [int]$Wait = 0, [int]$Lines = 40, [string]$Grep = '')
. "$PSScriptRoot\..\ohos_env.ps1"
# This project's package name (ohos_env.ps1's default is Kirby Star Allies': that file is shared, not this game's).
if (-not $env:TOTK_OHOS_BUNDLE) { $bundle = 'nx2h.u000000.botw' }
Set-Location $port
New-Item -ItemType Directory -Force $runs | Out-Null
if ($Wait) { Start-Sleep -Seconds $Wait }
$log = Join-Path $runs "$Tag.log"
Remove-Item -LiteralPath $log -ErrorAction SilentlyContinue   # a failed pull must not show an older log of that tag
$null = & $hdc @d file recv -b $bundle /data/storage/el2/base/haps/entry/files/android/totk-native.log $log
"pid: '" + "$(& $hdc @d shell "pidof $bundle")".Trim() + "'"
if (-not (Test-Path -LiteralPath $log)) { "no totk-native.log on the phone for $bundle"; return }
$text = Get-Content $log | Where-Object { $_ -notmatch '^\[ohos-pin\]|Verifying game data|^\[gyro\]' }
if ($Grep) { $text = $text | Where-Object { $_ -match $Grep } }
$text | Select-Object -Last $Lines | ForEach-Object { $_.Substring(0, [Math]::Min(240, $_.Length)) }
