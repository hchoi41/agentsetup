@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Only hooks.json supplies a handler. Keep the event on stdin for the selected process.
set "ERRORLEVEL="
set "handler="
for %%H in (contract_gate.py raw_guard.py audit_on_write.py finish_check.py) do if /i "%~1"=="%%H" set "handler=%%H"
if not defined handler goto invalid
if not exist "%~dp0%handler%" goto missing_script
if not exist "%~dp0run_windows.py" goto missing_script

rem Load the exact runner path in-process. File locks, syntax errors and missing
rem imports must follow :failed without printing a raw Python traceback. SystemExit
rem and the hook library's explicit exit paths do not invoke sys.excepthook.
set "bootstrap=import os, sys; sys.excepthook = lambda *_: os._exit(3); import runpy; sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')"

rem Search PATH only. Probe with NUL so an incompatible Python cannot consume the event
rem or turn its own option error (exit 2) into what looks like a policy refusal.
for %%P in (python.exe) do set "runtime=%%~$PATH:P"
for %%P in (py.exe) do set "launcher=%%~$PATH:P"
if not defined runtime goto try_launcher
"%runtime%" -I -S -X utf8 -B -c "import sys; sys.exit(sys.version_info < (3, 11))" <nul >nul 2>&1
if not "%ERRORLEVEL%"=="0" goto try_launcher
"%runtime%" -I -X utf8 -B -c "%bootstrap%" "%~dp0run_windows.py" "%handler%"
goto result

:try_launcher
if not defined launcher goto missing_runtime
"%launcher%" -3 -I -S -X utf8 -B -c "import sys; sys.exit(sys.version_info < (3, 11))" <nul >nul 2>&1
if not "%ERRORLEVEL%"=="0" goto missing_runtime
"%launcher%" -3 -I -X utf8 -B -c "%bootstrap%" "%~dp0run_windows.py" "%handler%"

:result
set "code=%ERRORLEVEL%"
rem _hooklib can exit directly with 0 or 1. Only the runner sends 12 for a refusal.
if "%code%"=="0" exit /b 0
if "%code%"=="1" exit /b 1
if "%code%"=="12" exit /b 2
set "reason=Python exit %code%"
goto failed

:invalid
echo rule-of-thumb-model: unknown Windows hook. 1>&2
exit /b 1

:missing_script
set "reason=missing handler file"
goto failed

:missing_runtime
set "reason=Python 3.11+ unavailable on PATH"

:failed
rem As in run_hook.sh, startup errors are advisory only in a model. Use the system
rem shell only on failure. Parse the event as data and never interpolate its paths.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command ^
  "$eventData=$null; if ([Console]::IsInputRedirected) { try {" ^
  "  [Console]::InputEncoding=[Text.UTF8Encoding]::new($false);" ^
  "  $eventData=ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd()) -ErrorAction Stop" ^
  "} catch {} };" ^
  "function LocalPath($v,$root) {" ^
  "  if ($v -isnot [string] -or [string]::IsNullOrWhiteSpace($v)) { return };" ^
  "  $v=$v.Replace('\','/');" ^
  "  if ($v -match '^/(?:cygdrive/|mnt/)?([A-Za-z])(?:/(.*))?$') { return $Matches[1]+':/'+$Matches[2] };" ^
  "  if ($v -match '^[A-Za-z]:/' -or $v -match '^//[^?./][^/]*/[^/]+(?:/|$)') { return $v };" ^
  "  try { if (-not [IO.Path]::IsPathRooted($v)) { return [IO.Path]::Combine($root,$v) } } catch {}" ^
  "}; $cwd=LocalPath $eventData.cwd ([Environment]::CurrentDirectory);" ^
  "if (-not $cwd) { $cwd=[Environment]::CurrentDirectory };" ^
  "$paths=@([Environment]::CurrentDirectory, $cwd, (LocalPath $eventData.tool_input.file_path $cwd), (LocalPath $eventData.tool_input.notebook_path $cwd));" ^
  "foreach ($path in $paths) { if ($path -isnot [string]) { continue };" ^
  "  $normal=$path.Replace('\','/');" ^
  "  if ($normal -notmatch '^[A-Za-z]:/' -and $normal -notmatch '^//[^?./][^/]*/[^/]+(?:/|$)') { continue };" ^
  "  try { $dir=[IO.DirectoryInfo]::new($path); while ($dir) {" ^
  "    if ([IO.File]::Exists([IO.Path]::Combine($dir.FullName, 'rotm_model.json'))) {" ^
  "      [Console]::Error.WriteLine('rule-of-thumb-model hook %handler%: could not run (%reason%); the action was let through.'); exit 1" ^
  "    }; $dir=$dir.Parent" ^
  "  } } catch {}" ^
  "}; exit 0"
exit /b %ERRORLEVEL%
