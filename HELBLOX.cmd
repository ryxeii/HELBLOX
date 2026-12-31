@echo off
cd /d "%~dp0"
setlocal
set "HB_EXE=%~dp0out\HELBLOX-Qt\HELBLOX.exe"
if exist "%~dp0out\Transfert\HELBLOX.exe" set "HB_EXE=%~dp0out\Transfert\HELBLOX.exe"
if exist "%~dp0out\Final\HELBLOX.exe" set "HB_EXE=%~dp0out\Final\HELBLOX.exe"
if exist "%~dp0out\2.0.0\Final\HELBLOX.exe" set "HB_EXE=%~dp0out\2.0.0\Final\HELBLOX.exe"
if exist "%~dp0out\2.0.1\Final\HELBLOX.exe" set "HB_EXE=%~dp0out\2.0.1\Final\HELBLOX.exe"
if exist "%~dp0out\2.5\Final\HELBLOX.exe" set "HB_EXE=%~dp0out\2.5\Final\HELBLOX.exe"
if exist "%HB_EXE%" (
    if exist "%~dp0.cache\live275\encryption_config.json" (
        start "" "%HB_EXE%" --workspace-profile
    ) else (
        start "" "%HB_EXE%"
    )
    exit /b
)
start "" "%~dp0RobloxAccountManager\.venv\Scripts\pythonw.exe" "%~dp0Engine\desktop.py"
