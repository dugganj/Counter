@echo off
rem SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
rem SPDX-License-Identifier: Apache-2.0
rem Usage: RunCounter.bat   Runs Counter from source in the CounterPort conda environment.
rem Set RUNCOUNTER_DRYRUN=1 to print what would run instead of starting it.
setlocal
set "ROOT=%~dp0"
set "ENV_NAME=CounterPort"
set "APP=main.py"
set "APP_DIR=%ROOT%counter"
set "PYTHONW=%USERPROFILE%\miniconda3\envs\%ENV_NAME%\pythonw.exe"

if not exist "%PYTHONW%" (
    echo Conda environment %ENV_NAME% not found: %PYTHONW%
    echo Create it with: conda env create -f environment.yml
    goto fail
)
if defined RUNCOUNTER_DRYRUN (
    echo ENV=%ENV_NAME%
    echo PYTHONW=%PYTHONW%
    echo APP_DIR=%APP_DIR%
    echo APP=%APP%
    exit /b 0
)
start "" /d "%APP_DIR%" "%PYTHONW%" "%APP%"
exit /b 0

:fail
if not defined RUNCOUNTER_DRYRUN pause
exit /b 1
