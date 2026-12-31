@echo off
setlocal DisableDelayedExpansion
call "%~dp0Find-Python.cmd"
if errorlevel 1 (
  pause
  exit /b 4
)
"%CE_PYTHON%" %CE_SELECTOR% -I -S -B -X utf8 "%~dp0verify.py"
if errorlevel 1 goto failed
if not exist "%SystemRoot%\System32\OpenSSH\ssh.exe" echo OpenSSH missing. Offline use only.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -STA -File "%~dp0SwitchLoupe.ps1" -SmokeTest
if errorlevel 1 goto failed
echo PASS offline Windows checks only. No SSH or hardware tested.
pause
exit /b 0
:failed
echo FAILED. Review the messages above. Do not connect a target.
pause
exit /b 1
