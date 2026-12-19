@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem The handler is fixed by hooks.json. The event stays on stdin.
set "ERRORLEVEL="
set "handler="
for %%H in (contract_gate.py raw_guard.py audit_on_write.py finish_check.py) do if /i "%~1"=="%%H" set "handler=%%H"
if not defined handler goto invalid
if not exist "%~dp0%handler%" goto invalid

rem Search PATH only. Do not run an executable from the model directory.
for %%P in (python.exe) do set "runtime=%%~$PATH:P"
for %%P in (py.exe) do set "launcher=%%~$PATH:P"
if not defined runtime goto try_launcher
if /i "%runtime%"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" if defined launcher goto try_launcher
"%runtime%" -I -X utf8 -B "%~dp0%handler%"
exit /b %ERRORLEVEL%

:try_launcher
if not defined launcher goto missing
"%launcher%" -3 -I -X utf8 -B "%~dp0%handler%"
exit /b %ERRORLEVEL%

:invalid
echo rule-of-thumb-model: unknown or missing Windows hook. 1>&2
exit /b 1

:missing
echo rule-of-thumb-model: %handler% could not run. Install Python 3.11+ on PATH. 1>&2
exit /b 1
