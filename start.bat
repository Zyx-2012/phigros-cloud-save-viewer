@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if exist "runtime\python\python.exe" (
  set "PYTHONHOME=%~dp0runtime\python"
  set "PYTHONPATH="
  set "PYTHONNOUSERSITE=1"
  "runtime\python\python.exe" "scripts\launch.py"
  if errorlevel 1 pause
  exit /b
)
where uv >nul 2>nul
if errorlevel 1 (
  echo Please install uv first: https://docs.astral.sh/uv/getting-started/installation/
  pause
  exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
  echo Please install Node.js LTS for the original report template engine.
  pause
  exit /b 1
)

uv sync --locked --no-dev
if errorlevel 1 (
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8765 in your browser. Ctrl+C to stop.
uv run --no-sync python run.py
pause
