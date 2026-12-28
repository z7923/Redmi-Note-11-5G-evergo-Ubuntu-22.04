# Codex independent re-verification (Windows): local safe checks only.
# Never accesses/modifies a real phone; no flash/erase/format/unlock.
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "..")
New-Item -ItemType Directory -Force review\test-results | Out-Null
$checks = @()
function Check($name, $ok, $detail) {
  $script:checks += @{ name = $name; ok = [bool]$ok; detail = "$detail" }
}
$build = Get-Content scripts\build-ubuntu2204.sh -Raw
Check "target-22.04-jammy" ($build -match 'UBUNTU_VERSION:-22\.04' -and $build -match 'CODENAME:-jammy') ""
Check "official-sources" ($build -match 'cdimage\.ubuntu\.com' -and $build -match 'ports\.ubuntu\.com') ""
Check "26.04-active-removed" ((-not (Test-Path scripts\build-ubuntu2604.sh)) -and (-not (Test-Path scripts\test-2604.py)) -and (-not (Test-Path .github\workflows\build-ubuntu2604.yml))) ""
Check "hybrid-ramdisk-builder" ((Test-Path scripts\build-hybrid-ramdisk.py) -and (Test-Path config\hybrid-init.sh)) ""
foreach ($t in @("test-2204.py","test-hybrid-tools.py","test-device.py","test-presence.py","test-progress.py","test-progress-notify.py","test-report-progress.py")) {
  python "scripts\$t" | Out-Null
  Check $t ($LASTEXITCODE -eq 0) "exit=$LASTEXITCODE"
}
$bad = @()
foreach ($line in Get-Content MANIFEST.sha256) {
  if ($line -match '^([0-9a-f]{64})\s+(\d+)\s+(.+)$') {
    $p = $Matches[3] -replace '/', '\'
    if (-not (Test-Path $p)) { $bad += $p; continue }
    $h = (Get-FileHash $p -Algorithm SHA256).Hash.ToLower()
    if ($h -ne $Matches[1]) { $bad += $p }
  }
}
Check "manifest-complete" ($bad.Count -eq 0) ($bad -join ",")
$ok = -not ($checks | Where-Object { -not $_.ok })
@{ ok = $ok; checks = $checks } | ConvertTo-Json -Depth 4 |
  Set-Content review\test-results\codex-review-result.json -Encoding UTF8
if ($ok) { exit 0 } else { exit 1 }
