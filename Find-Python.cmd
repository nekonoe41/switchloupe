@echo off
rem Called within the launcher's SETLOCAL. Never install a runtime.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "CE_SELECTOR="
set "CE_PYTHON=%SWITCHLOUPE_PYTHON%"
if defined CE_PYTHON goto explicit
for %%P in (py.exe) do set "CE_PYTHON=%%~$PATH:P"
if not defined CE_PYTHON goto fallback
set "CE_SELECTOR=-3"
call :check
if not errorlevel 1 exit /b 0
:fallback
set "CE_SELECTOR="
for %%P in (python.exe) do set "CE_PYTHON=%%~$PATH:P"
if not defined CE_PYTHON goto missing
:explicit
if not exist "%CE_PYTHON%" goto missing
call :check
if not errorlevel 1 exit /b 0
:missing
echo Python 3.10+ with zlib required. See Guide.html or set SWITCHLOUPE_PYTHON to python.exe. 1>&2
exit /b 4
:check
"%CE_PYTHON%" %CE_SELECTOR% -I -S -B -c "import sys,zlib;sys.exit(0 if (3,10)<=sys.version_info<(4,) else 1)" >nul 2>&1
if errorlevel 1 exit /b 1
exit /b 0
