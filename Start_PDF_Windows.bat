@echo off
setlocal
cd /d "%~dp0"
if not exist "start.py" (
    echo Extract the complete ZIP first.
    pause
    exit /b 1
)
echo PDF edition. Keep this window open. The first setup downloads the CPU runtime.
echo Setup details are saved to inkcheck-start.log here. To read images only, open InkCheck.html.
set "PY="
for %%V in (3.12 3.11 3.13) do (
    if not defined PY (
        py -%%V -c "import sys; sys.exit(sys.maxsize.bit_length() != 63)" >nul 2>&1
        if not errorlevel 1 set "PY=py -%%V"
    )
)
if not defined PY set "PY=python"
%PY% -u start.py
if errorlevel 1 (
    echo.
    echo Check the error above and inkcheck-start.log if present.
    echo For PDFs, use 64-bit Python 3.12 or 3.11 and an internet connection for setup.
    echo You can also open InkCheck.html directly to read images.
    pause
    exit /b 1
)
