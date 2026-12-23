@echo off
rem Opens VToyEditor Plus+ (portable version) with the Python of the "runtime" folder: nothing has to be installed.
setlocal
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" goto missing
if not exist "run_editor.py" goto missing
start "" "runtime\pythonw.exe" "run_editor.py" %*
exit /b 0
:missing
echo.
echo  Faltan archivos del editor: descomprimi la carpeta ENTERA del .zip y abri este archivo desde ahi.
echo  (No se puede abrir desde adentro del .zip.)
echo.
echo  Files are missing: extract the WHOLE folder of the .zip first, then open this file from there.
echo.
pause
exit /b 1
