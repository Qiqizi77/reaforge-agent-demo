@echo off
setlocal
cd /d "%~dp0"
echo Starting ReaForge live bridge on http://127.0.0.1:8765
echo Then run reaforge_reaper_companion.lua inside REAPER.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_live_bridge.ps1"
pause
