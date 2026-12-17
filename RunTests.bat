@echo off
rem SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
rem SPDX-License-Identifier: Apache-2.0
rem Usage: RunTests.bat [windows] [install]   Runs Counter's tests in the CounterPort conda environment.
rem Add "windows" to also run the tests that open app windows.
rem Add "install" to also build the installer and run the install test, which installs into test folders.
rem Set RUNTESTS_DRYRUN=1 to print what would run instead of running it.
setlocal
set "WINDOWS="
set "INSTALL="
if /i "%~1"=="windows" set "WINDOWS=1"
if /i "%~1"=="install" set "INSTALL=1"
if /i "%~2"=="windows" set "WINDOWS=1"
if /i "%~2"=="install" set "INSTALL=1"
if not "%~1"=="" if /i not "%~1"=="windows" if /i not "%~1"=="install" goto badArgs
if not "%~2"=="" if /i not "%~2"=="windows" if /i not "%~2"=="install" goto badArgs

set "ROOT=%~dp0"
set "ENV_NAME=CounterPort"
set "TEST_DIR=%ROOT%counter\tests"
set "PYTHON=%USERPROFILE%\miniconda3\envs\%ENV_NAME%\python.exe"

if not exist "%PYTHON%" (
    echo Conda environment %ENV_NAME% not found: %PYTHON%
    echo Create it with: conda env create -f environment.yml
    goto fail
)
if defined RUNTESTS_DRYRUN (
    echo ENV=%ENV_NAME%
    echo PYTHON=%PYTHON%
    echo TEST_DIR=%TEST_DIR%
    echo WINDOWS=%WINDOWS%
    echo INSTALL=%INSTALL%
    exit /b 0
)
if defined WINDOWS (
    echo Running the tests, including tests that open app windows. Sounds are muted.
    set "COUNTER_WINDOW_TESTS=1"
) else (
    echo Running the tests. Tests that open windows are skipped; add "windows" to run them.
)
if defined INSTALL (
    echo The install test builds the installer with Build.bat, then installs Counter silently into test folders, updates and uninstalls it.
    echo It never touches your own Counter install, its shortcuts or %%APPDATA%%\Counter. No windows open.
    set "COUNTER_INSTALL_TESTS=1"
)
"%PYTHON%" -m unittest discover -s "%TEST_DIR%" -p "Test*.py" -v
set "RESULT=%ERRORLEVEL%"
call :pauseIfDoubleClicked
exit /b %RESULT%

:badArgs
echo Usage: RunTests.bat [windows] [install]
:fail
if not defined RUNTESTS_DRYRUN call :pauseIfDoubleClicked
exit /b 1

:pauseIfDoubleClicked
echo %CMDCMDLINE% | findstr /i /c:"%~nx0" >nul && pause
exit /b 0
