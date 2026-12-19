@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Only hooks.json supplies a handler. Keep the event on stdin for the selected process.
set "ERRORLEVEL="
set "handler="
for %%H in (scrub_launch.py codex_sandbox.py) do if /i "%~1"=="%%H" set "handler=%%H"
if not defined handler goto invalid
if not exist "%~dp0%handler%" goto missing_script

rem Search PATH only. Probe with NUL so an incompatible Python cannot consume the event
rem or turn its own option error (exit 2) into what looks like a policy refusal.
for %%P in (python.exe) do set "runtime=%%~$PATH:P"
for %%P in (py.exe) do set "launcher=%%~$PATH:P"
if not defined runtime goto try_launcher
"%runtime%" -I -S -X utf8 -B -c "import sys; sys.exit(sys.version_info < (3, 10))" <nul >nul 2>&1
if not "%ERRORLEVEL%"=="0" goto try_launcher
"%runtime%" -I -X utf8 -B "%~dp0%handler%"
goto result

:try_launcher
if not defined launcher goto missing_runtime
"%launcher%" -3 -I -S -X utf8 -B -c "import sys; sys.exit(sys.version_info < (3, 10))" <nul >nul 2>&1
if not "%ERRORLEVEL%"=="0" goto missing_runtime
"%launcher%" -3 -I -X utf8 -B "%~dp0%handler%"

:result
set "code=%ERRORLEVEL%"
rem Setup checks can only warn. A Python file-open error is not a policy denial.
if "%code%"=="2" exit /b 1
exit /b %code%

:invalid
echo agent-setup: unknown Windows hook. 1>&2
exit /b 1

:missing_script
echo agent-setup: %handler% is missing. Reinstall the plugin. 1>&2
exit /b 1

:missing_runtime
echo agent-setup: %handler% could not run. Install Python 3.10+ on PATH. 1>&2
exit /b 1
