@echo off
setlocal
set "ROOT=D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04"
set "REPO=E:\codex\2026-12-27\new-chat\work\evergo-repo-stage-20261227\evergo-delivery"
set "WORK=E:\codex\2026-12-27\new-chat\work"
set "ADB=%WORK%\platform-tools\adb.exe"

powershell -NoProfile -Command "try { $r=Invoke-WebRequest -Uri 'http://127.0.0.1:8787/api/state' -UseBasicParsing -TimeoutSec 1; if($r.StatusCode -eq 200){exit 0}else{exit 1} } catch { exit 1 }"
if not errorlevel 1 (
  start "" "http://127.0.0.1:8787/"
  exit /b 0
)

start "" /b powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 1; Start-Process 'http://127.0.0.1:8787/'"
python "%ROOT%\scripts\progress-dashboard.py" --delivery-root "%ROOT%" --git-root "%REPO%" --work-root "%WORK%" --adb "%ADB%"
endlocal
