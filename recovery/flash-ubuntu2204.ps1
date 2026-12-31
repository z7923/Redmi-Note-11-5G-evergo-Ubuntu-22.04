param(
    [string]$BundleDir = "D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\artifacts\ubuntu2204-runtime-bundle-52339966993",
    [string]$Fastboot = "E:\codex\2026-12-27\new-chat\work\platform-tools\fastboot.exe",
    [switch]$BootOnly,
    [switch]$Execute
)

$ErrorActionPreference = "Stop"

function Invoke-FastbootGetVar([string]$Name) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $output = (& $Fastboot getvar $Name 2>&1 | ForEach-Object { "$_" } | Out-String)
    $ErrorActionPreference = $old
    return $output
}

if (-not (Test-Path -LiteralPath $Fastboot)) { throw "fastboot not found: $Fastboot" }
$bundlePath = Join-Path $BundleDir "runtime-bundle.json"
if (-not (Test-Path -LiteralPath $bundlePath)) { throw "runtime bundle manifest missing: $bundlePath" }
$bundle = Get-Content -LiteralPath $bundlePath -Raw | ConvertFrom-Json
$boot = Join-Path $BundleDir $bundle.boot_filename
$userdata = Join-Path $BundleDir $bundle.userdata_filename
foreach ($item in @(@($boot, $bundle.boot_sha256, $bundle.boot_size), @($userdata, $bundle.userdata_sha256, $bundle.userdata_size))) {
    if (-not (Test-Path -LiteralPath $item[0])) { throw "bundle file missing: $($item[0])" }
    $file = Get-Item -LiteralPath $item[0]
    if ($file.Length -ne [int64]$item[2]) { throw "size mismatch: $($item[0])" }
    $hash = (Get-FileHash -LiteralPath $item[0] -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $item[1]) { throw "SHA256 mismatch: $($item[0])" }
}

$product = Invoke-FastbootGetVar "product"
$slot = Invoke-FastbootGetVar "current-slot"
$unlocked = Invoke-FastbootGetVar "unlocked"
if ($product -notmatch "product:\s*evergo") { throw "fastboot device is not evergo" }
if ($slot -notmatch "current-slot:\s*a") { throw "unexpected current slot; expected a" }
if ($unlocked -notmatch "unlocked:\s*yes") { throw "bootloader is not unlocked" }

$commands = @()
$commands += ,@("flash", "boot_a", $boot)
if (-not $BootOnly) {
    $commands += ,@("flash", "userdata", $userdata)
}
$commands += ,@("reboot")

Write-Host "Ubuntu 22.04 runtime: $($bundle.target)"
Write-Host "Boot: $boot"
Write-Host "Boot SHA256: $($bundle.boot_sha256)"
if ($BootOnly) {
    Write-Host "Mode: BootOnly (flash boot_a only)"
} else {
    Write-Host "Userdata: $userdata"
    Write-Host "Userdata SHA256: $($bundle.userdata_sha256)"
    Write-Host "WARNING: flashing userdata destroys Android internal storage. Recovery: restore-stock.ps1 -Mode BootAndUserdata -Execute"
}
Write-Host "Sensitive partitions nvdata/nvram/persist/lk/tee/md1img/preloader will NOT be touched."
foreach ($parts in $commands) { Write-Host ("fastboot " + ($parts -join " ")) }
if (-not $Execute) {
    Write-Host "Dry run only. Add -Execute to perform this exact plan."
    exit 0
}

foreach ($parts in $commands) {
    & $Fastboot @parts
    if ($LASTEXITCODE -ne 0) {
        throw "fastboot command failed: $($parts -join ' ')"
    }
}
