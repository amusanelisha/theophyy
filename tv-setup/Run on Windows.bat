@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py tv_setup.py %*) || (python tv_setup.py %*)
pause
