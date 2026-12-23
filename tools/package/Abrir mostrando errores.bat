@echo off
rem The same program with its messages in this window, which stays open at the end (to see why it does not start).
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" goto missing
"runtime\python.exe" "run_editor.py" %*
echo.
echo  El editor se cerro. Si hubo un error, sale arriba y tambien en vtoy_editor.log.
pause
exit /b 0
:missing
echo  Falta la carpeta "runtime": descomprimi la carpeta ENTERA del .zip.
pause
exit /b 1
