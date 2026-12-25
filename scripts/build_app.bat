@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo        Fantasia Academy CRP - Build and Package Script
echo ========================================================
echo.

:: Get the project root directory (parent of this script's folder)
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "PROJECT_ROOT=%%~fI"

echo [INFO] Project root: %PROJECT_ROOT%
cd /d "%PROJECT_ROOT%"

:: Use D: drive for temporary build artifacts if available
if exist "D:\" (
    if not exist "D:\pytest_temp" mkdir "D:\pytest_temp"
    set "TEMP=D:\pytest_temp"
    set "TMP=D:\pytest_temp"
)

:: 1. Run Tests
echo [1/3] Running automated test suite...
venv\Scripts\pytest.exe -k "not test_ui" -q
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Unit tests failed. Aborting build.
    exit /b %ERRORLEVEL%
)
echo [OK] Core tests passed successfully.
echo.

:: 2. PyInstaller Packaging
echo [2/3] Building standalone executable with PyInstaller...
venv\Scripts\pyinstaller.exe --noconfirm --clean FantasiaCRP.spec
if %ERRORLEVEL% neq 0 (
    echo [ERROR] PyInstaller build failed.
    exit /b %ERRORLEVEL%
)
echo [OK] PyInstaller build complete. Binaries located in: dist\FantasiaCRP\

:: Copy launcher scripts from project root to dist
copy /y START_FANTASIA.bat dist\FantasiaCRP\ >nul
copy /y START_FANTASIA_SAFE_MODE.bat dist\FantasiaCRP\ >nul
echo [OK] Launcher scripts copied to dist\FantasiaCRP\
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
    echo [INFO] Inno Setup 6 compiler [ISCC.exe] not found on this system.
    echo        To generate a Windows setup installer [FantasiaCRP_Setup_v0.2.0.exe]:
    echo        1. Download and install Inno Setup 6 from https://jrsoftware.org/isinfo.php
    echo        2. Right-click 'installer.iss' and select 'Compile'.
    echo        The portable build in 'dist\FantasiaCRP\' is fully ready to use.
)

echo.
echo ========================================================
echo                  Build Process Complete
echo ========================================================
pause