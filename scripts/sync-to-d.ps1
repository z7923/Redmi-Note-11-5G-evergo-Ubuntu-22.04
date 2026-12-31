# Merge this review package into D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04 (no deletions).
$src = Join-Path $PSScriptRoot ".."
$dst = "D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item -Path (Join-Path $src "*") -Destination $dst -Recurse -Force
Write-Host "Synced review package to $dst (merge only, nothing deleted)."
Write-Host "Then run: powershell -ExecutionPolicy Bypass -File $dst\scripts\run-codex-review.ps1"
