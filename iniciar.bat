@echo off
rem Inicia DocuConsulta. Revisa los requisitos e instala lo que falte.
rem   iniciar.bat            revisa, instala y abre la aplicacion
rem   iniciar.bat --revisar  solo informa, sin instalar ni iniciar nada
setlocal EnableExtensions
cd /d "%~dp0"
title DocuConsulta
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
chcp 65001 >nul

echo.
echo  DocuConsulta - revision de requisitos
echo  -------------------------------------

if not exist "%PY%" goto sin_entorno
"%PY%" -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto preparar
echo  [..] El entorno de Python no funciona. Se vuelve a crear.

:sin_entorno
call :buscar_python
if defined BASE goto con_python
if /i "%~1"=="--revisar" (
    echo  [--] Python 3.11 o superior: falta
    exit /b 1
)
echo  [..] Instalando Python 3.12
where winget >nul 2>&1
if errorlevel 1 (
    echo  [XX] Falta Python y no hay winget. Instalalo desde https://www.python.org/downloads/
    goto error
)
winget install --id Python.Python.3.12 --exact --scope user --accept-source-agreements --accept-package-agreements
call :buscar_python
if not defined BASE goto error

:con_python
if /i "%~1"=="--revisar" (
    echo  [OK] Python
    echo  [--] Entorno virtual: falta. Ejecuta iniciar.bat para crearlo.
    exit /b 1
)
echo  [..] Creando el entorno virtual
%BASE% -m venv --clear .venv
if errorlevel 1 goto error

:preparar
echo  [OK] Python
"%PY%" herramientas\preparar.py %*
if errorlevel 1 goto error
if /i "%~1"=="--revisar" exit /b 0

echo.
echo  Iniciando. Para cerrar la aplicacion, cierra esta ventana o pulsa Ctrl+C.
"%PY%" -m docuconsulta servir --abrir
if errorlevel 1 goto error
exit /b 0

:error
echo.
echo  No se pudo completar. Revisa los mensajes anteriores.
if /i not "%~1"=="--revisar" if not defined CI pause
exit /b 1

:buscar_python
set "BASE="
for %%V in (3.12 3.11 3.13) do (
    if not defined BASE py -%%V -c "import venv" >nul 2>&1 && set "BASE=py -%%V"
)
if defined BASE exit /b 0
python -c "import sys, venv; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))" >nul 2>&1 && set "BASE=python"
if defined BASE exit /b 0
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set BASE="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
exit /b 0
