@echo off
rem SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
rem SPDX-License-Identifier: Apache-2.0
rem Usage: Build.bat [app^|installer]   Builds Counter's installer, dist\Counter-Setup-<version>.exe.
rem It builds the program folder with PyInstaller in the CounterPort environment, then the installer with Inno Setup 6.
rem "app" builds only the program folder, dist\Counter; "installer" builds only the installer, from the dist\Counter already there.
rem The release workflow builds in these two parts and signs the program folder in between. A build made here is unsigned.
rem Set SIGNED_UNINSTALLER_DIR to a folder for a signed installer: Inno Setup writes the uninstaller there to be signed and stops, and uses it when run again.
rem Set BUILD_CHECKONLY=1 to check the tools and stop.
setlocal
set "ROOT=%~dp0"
set "ENV_DIR=%USERPROFILE%\miniconda3\envs\CounterPort"
set "PYTHON=%ENV_DIR%\python.exe"
set "APP_DIR=%ROOT%counter"
set "BUILD_DIR=%ROOT%build"
set "DIST_DIR=%ROOT%dist"
set "MISSING="
set "PART=%~1"
if not "%PART%"=="" if /i not "%PART%"=="app" if /i not "%PART%"=="installer" (
    echo Usage: Build.bat [app^|installer]
    goto fail
)
if not exist "%APP_DIR%\installer\BuildApp.py" (
    echo Not found: %APP_DIR%\installer\BuildApp.py
    goto fail
)

echo Checking the build tools...
if not exist "%PYTHON%" (
    echo   Missing: the CounterPort conda environment, expected at %ENV_DIR%
    echo            Create it with: conda env create -f environment.yml
    set "MISSING=1"
    goto findIscc
)
"%PYTHON%" -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo   Missing: PyInstaller in CounterPort. Install it with: conda env update -f environment.yml --prune
    set "MISSING=1"
)

:findIscc
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto foundIscc
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto foundIscc
set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto foundIscc
echo   Missing: Inno Setup 6. Install it for your user only, without admin rights:
echo            winget install --id JRSoftware.InnoSetup --exact --scope user
echo            or download it from https://jrsoftware.org/isdl.php and choose "Install for me only"
set "MISSING=1"
:foundIscc

if defined MISSING goto fail
echo   CounterPort: %PYTHON%
echo   Inno Setup:  %ISCC%
if defined BUILD_CHECKONLY exit /b 0

rem The trial's finding: without the environment's Library\bin on PATH, PyInstaller misses the SSL DLLs and the built Counter fails at run time.
set "PATH=%ENV_DIR%\Library\bin;%ENV_DIR%;%PATH%"

if /i "%PART%"=="installer" goto buildInstaller
echo Building the program folder with PyInstaller...
"%PYTHON%" "%APP_DIR%\installer\BuildApp.py" --build "%BUILD_DIR%" --dist "%DIST_DIR%"
if errorlevel 1 goto fail
if /i "%PART%"=="app" (
    echo.
    echo Built %DIST_DIR%\Counter
    call :pauseIfDoubleClicked
    exit /b 0
)

:buildInstaller
if not exist "%BUILD_DIR%\version.txt" (
    echo No program folder to build the installer from: run Build.bat app first
    goto fail
)
if not exist "%DIST_DIR%\Counter\Counter.exe" (
    echo No program folder to build the installer from: run Build.bat app first
    goto fail
)
set /p VERSION=<"%BUILD_DIR%\version.txt"
set "SIGNING="
if defined SIGNED_UNINSTALLER_DIR set "SIGNING="/DSignedUninstallerDir=%SIGNED_UNINSTALLER_DIR%""
echo Building the installer with Inno Setup...
"%ISCC%" /Q %SIGNING% "/DAppVersion=%VERSION%" "/DAppDir=%DIST_DIR%\Counter" "/DOutputDir=%DIST_DIR%" "/DLicencePage=%BUILD_DIR%\LicencePage.txt" "%APP_DIR%\installer\Counter.iss"
if errorlevel 1 goto fail

echo.
echo Built %DIST_DIR%\Counter-Setup-%VERSION%.exe
call :pauseIfDoubleClicked
exit /b 0

:fail
echo Build stopped.
call :pauseIfDoubleClicked
exit /b 1

:pauseIfDoubleClicked
echo %CMDCMDLINE% | findstr /i /c:"%~nx0" >nul && pause
exit /b 0
