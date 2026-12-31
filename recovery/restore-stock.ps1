param(
    [ValidateSet("BootOnly", "BootAndUserdata")]
    [string]$Mode = "BootOnly",
    [switch]$Execute,
    [string]$Fastboot = "E:\codex\2026-12-27\new-chat\work\platform-tools\fastboot.exe",
    [string]$RecoveryRoot = "D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\recovery\stock-OS1.0.1.0"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Fastboot)) {
    throw "fastboot not found: $Fastboot"
}

$expected = @{
    "boot.img"     = "cfa33691a316959aef07b76e707b07feae7705ab5131ed286969d587974d9b64"
    "userdata.img" = "59ebbdd9cc10a7ef5faa65d2aa564d849d576c8c8f90cc69c65c4d39d2b1706d"
}

foreach ($name in $expected.Keys) {
    $path = Join-Path $RecoveryRoot $name
    if (-not (Test-Path -LiteralPath $path)) {
        throw "missing recovery image: $path"
    }
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
    if ($actual -ne $expected[$name]) {
        throw "SHA-256 mismatch for $name"
    }
}

$nativeErrorPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$productOutput = (& $Fastboot getvar product 2>&1 | ForEach-Object { "$_" } | Out-String)
$ErrorActionPreference = $nativeErrorPreference
if ($LASTEXITCODE -ne 0 -or $productOutput -notmatch "product:\s*evergo") {
    throw "fastboot device is not evergo"
}

$commands = @()
$commands += ,@("flash", "boot_a", (Join-Path $RecoveryRoot "boot.img"))
if ($Mode -eq "BootAndUserdata") {
    $commands += ,@("flash", "userdata", (Join-Path $RecoveryRoot "userdata.img"))
}
$commands += ,@("reboot")

Write-Host "Mode: $Mode"
Write-Host "Sensitive partitions nvdata/nvram/persist/lk/tee/md1img/preloader will NOT be touched."
if ($Mode -eq "BootAndUserdata") {
    Write-Host "WARNING: BootAndUserdata erases Android internal storage data."
}

foreach ($parts in $commands) {
    Write-Host ("fastboot " + ($parts -join " "))
}

if (-not $Execute) {
    Write-Host "Dry run only. Re-run with -Execute to perform these operations."
    exit 0
}

foreach ($parts in $commands) {
    & $Fastboot @parts
    if ($LASTEXITCODE -ne 0) {
        throw "fastboot command failed: $($parts -join ' ')"
    }
}
