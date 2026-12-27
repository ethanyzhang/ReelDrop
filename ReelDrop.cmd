@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"

if not exist "%PY%" goto setup
"%PY%" -c "import imageio_ffmpeg, yt_dlp" 2>nul
if not errorlevel 1 goto run

:setup
where.exe uv.exe >nul 2>nul
if errorlevel 1 (
    echo Install uv in PowerShell, then reopen ReelDrop.cmd:
    echo   winget install --id astral-sh.uv -e
    echo   https://docs.astral.sh/uv/getting-started/installation/
    goto failed
)
uv.exe venv --allow-existing --python ">=3.11" .venv || goto failed
uv.exe pip install --python "%PY%" -r requirements.txt || goto failed

:run
"%PY%" app.py %*
if errorlevel 1 goto failed
popd
exit /b 0

:failed
popd
if "%~1"=="" pause
exit /b 1
