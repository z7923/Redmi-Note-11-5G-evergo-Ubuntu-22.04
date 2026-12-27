# Merge this review package into D:\AndroidUbuntu26ReBuild (no deletions).
$src = Join-Path $PSScriptRoot ".."
$dst = "D:\AndroidUbuntu26ReBuild"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item -Path (Join-Path $src "*") -Destination $dst -Recurse -Force
Write-Host "Synced review package to $dst (merge only, nothing deleted)."
Write-Host "Then run: powershell -ExecutionPolicy Bypass -File $dst\scripts\run-codex-review.ps1"
