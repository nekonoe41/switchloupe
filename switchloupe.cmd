@echo off
setlocal DisableDelayedExpansion
call "%~dp0Find-Python.cmd"
if errorlevel 1 exit /b 4
"%CE_PYTHON%" %CE_SELECTOR% -I -S -B -X utf8 "%~dp0launch.py" %*
exit /b %errorlevel%
