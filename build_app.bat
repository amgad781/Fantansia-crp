@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo        Fantasia Academy CRP - Build & Package Script
echo ========================================================
echo.

cd /d "%~dp0"

:: 1. Run Tests
echo [1/3] Running automated test suite...
.\venv\Scripts\pytest.exe -k "not test_ui" -q
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Unit tests failed. Aborting build.
    exit /b %ERRORLEVEL%
)
echo [OK] Core tests passed successfully.
echo.

:: 2. PyInstaller Packaging
echo [2/3] Building standalone executable with PyInstaller...
.\venv\Scripts\pyinstaller.exe --clean FantasiaCRP.spec
if %ERRORLEVEL% neq 0 (
    echo [ERROR] PyInstaller build failed.
    exit /b %ERRORLEVEL%
)
echo [OK] PyInstaller build complete. Binaries located in: dist\FantasiaCRP\
echo.

:: 3. Inno Setup Compiler (if installed)
echo [3/3] Looking for Inno Setup 6 Compiler...
set "ISCC_PATH="
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
) else if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=C:\Program Files\Inno Setup 6\ISCC.exe"
)

if defined ISCC_PATH (
    echo [INFO] Found ISCC at "!ISCC_PATH!". Compiling Windows installer...
    "!ISCC_PATH!" installer.iss
    if !ERRORLEVEL! equ 0 (
        echo [OK] Installer successfully generated in: Output\
    ) else (
        echo [WARNING] Inno Setup compilation encountered an issue.
    )
) else (
    echo [INFO] Inno Setup 6 compiler (ISCC.exe) not found on this system.
    echo        To generate a Windows setup installer (FantasiaCRP_Setup_v0.2.0.exe):
    echo        1. Download and install Inno Setup 6 from https://jrsoftware.org/isinfo.php
    echo        2. Right-click 'installer.iss' and select 'Compile'.
    echo        The portable build in 'dist\FantasiaCRP\' is fully ready to use.
)

echo.
echo ========================================================
echo                  Build Process Complete
echo ========================================================
pause

