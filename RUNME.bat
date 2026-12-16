:: This is lowkey useless now

@echo off
cd /d "%~dp0"

where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 "qfd_builder.py"
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "qfd_builder.py"
    exit /b 0
)

echo Python 3 is required to run QFD Matrix Builder.
echo Press any key to open the official Python download page...
pause >nul
start https://www.python.org/downloads/