@echo off
rem Opens VToyEditor Plus+ with the Python installed on this PC (3.10 - 3.13, 64-bit).
rem The first time it installs what the editor uses (requirements.txt).
setlocal
cd /d "%~dp0"
if not exist "vtoy\app\__main__.py" goto missing
set PY=
call :try py -3.13
call :try py -3.12
call :try py -3.11
call :try py -3.10
call :try python3
call :try python
if not defined PY goto nopython
%PY% tools\package\check_deps.py >nul 2>nul
if not errorlevel 1 goto open
echo  Instalando lo que usa el editor (solo la primera vez)...
echo  Installing what the editor uses (first time only)...
echo.
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto nopip
rem (optional: plays the .ogg music inside the editor)
%PY% -m pip install -r requirements-audio.txt
%PY% tools\package\check_deps.py
if errorlevel 1 goto nopip
:open
set PYW=
for /f "delims=" %%p in ('%PY% tools\package\check_deps.py --pythonw') do set "PYW=%%p"
if not defined PYW goto console
start "" "%PYW%" "run_editor.py" %*
exit /b 0
:console
%PY% run_editor.py %*
if errorlevel 1 pause
exit /b 0
:nopython
echo.
echo  No se encontro Python 3.10 - 3.13 de 64 bits.
echo  Instala Python 3.13 desde https://www.python.org/downloads/ (tilda "Add python.exe to PATH")
echo  y volve a abrir este archivo. O baja la version portable, que no necesita Python.
echo.
echo  Python 3.10 - 3.13 (64-bit) was not found. Install Python 3.13 from https://www.python.org/downloads/
echo  (tick "Add python.exe to PATH") and open this file again. Or get the portable version: it needs no Python.
echo.
pause
exit /b 1
:nopip
echo.
echo  No se pudo instalar lo que falta: el motivo sale arriba.
echo  Could not install what is missing: see the message above.
echo.
pause
exit /b 1
:missing
echo  Faltan archivos: descomprimi la carpeta ENTERA. / Files are missing: extract the WHOLE folder.
pause
exit /b 1

:try
if defined PY exit /b 0
%* -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) and sys.maxsize > 2**32 else 1)" >nul 2>nul
if not errorlevel 1 set PY=%*
exit /b 0
