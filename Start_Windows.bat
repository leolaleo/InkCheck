@echo off
setlocal
cd /d "%~dp0"
if not exist "InkCheck.html" (
    echo Extract the full InkCheck folder first. Then open InkCheck.html in Chrome or Edge.
    pause
    exit /b 1
)
echo Opening InkCheck. If the browser does not appear, open InkCheck.html in Chrome or Edge.
start "" "%~dp0InkCheck.html"
if errorlevel 1 pause
