@echo off
setlocal
chcp 65001 >nul 2>&1
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "ROOT_DIR=%~dp0"
cd /d "%ROOT_DIR%"

set "SYSTEM_PYTHON="
set "SYSTEM_PY_ARGS="

where py >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "SYSTEM_PYTHON=py"
    set "SYSTEM_PY_ARGS=-3"
) else (
    where python >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        set "SYSTEM_PYTHON=python"
    )
)

if not defined SYSTEM_PYTHON (
    echo Error: Python 3 is required.
    echo Install Python and run again.
    exit /b 1
)

set "VENV_DIR=%ROOT_DIR%.venv"
set "VENV_PYTHON=%VENV_DIR%\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
    echo Creating virtual environment in .venv ...
    "%SYSTEM_PYTHON%" %SYSTEM_PY_ARGS% -m venv "%VENV_DIR%"
    if %ERRORLEVEL% NEQ 0 (
        echo Error: failed to create .venv.
        exit /b 1
    )
)

"%VENV_PYTHON%" -m pip --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo pip is missing in .venv, trying ensurepip ...
    "%VENV_PYTHON%" -m ensurepip --upgrade >nul 2>&1
    if %ERRORLEVEL% NEQ 0 (
        "%SYSTEM_PYTHON%" %SYSTEM_PY_ARGS% -m pip --version >nul 2>&1
        if %ERRORLEVEL% EQU 0 (
            echo ensurepip is unavailable, trying system pip fallback ...
            "%SYSTEM_PYTHON%" %SYSTEM_PY_ARGS% -m pip --python "%VENV_PYTHON%" install --upgrade pip
            if %ERRORLEVEL% NEQ 0 (
                echo Error: failed to install pip into .venv.
                exit /b 1
            )
        ) else (
            echo Error: could not restore pip in .venv.
            exit /b 1
        )
    )
)

"%VENV_PYTHON%" -m pip --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Error: pip is still unavailable in .venv.
    exit /b 1
)

"%VENV_PYTHON%" src\cli.py %*
set "EXIT_CODE=%ERRORLEVEL%"
if %EXIT_CODE% NEQ 0 (
    echo.
    echo Script finished with error code %EXIT_CODE%.
    pause
)
exit /b %EXIT_CODE%
