@echo off
setlocal DisableDelayedExpansion
call "%~dp0Find-Python.cmd"
if errorlevel 1 (
  pause
  exit /b 4
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -STA -NoLogo -NoProfile -File "%~dp0SwitchLoupe.ps1"
if errorlevel 1 (
  echo Could not launch the UI. Check PowerShell policy or use the bundled CLI.
  pause
  exit /b 1
)
exit /b 0
