@echo off
setlocal
set "PYTHON=python"
python --version >nul 2>&1
if errorlevel 1 set "PYTHON=py -3"
%PYTHON% --version >nul 2>&1
if errorlevel 1 (
    echo Se requiere Python para ejecutar la demo.
    pause
    exit /b 2
)

echo === Importador de referencia ===
%PYTHON% -X utf8 "%~dp0harness.py" suite
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    pause
    exit /b %RESULT%
)

echo.
echo === Importador por lineas ^(fallo esperado^) ===
%PYTHON% -X utf8 "%~dp0harness.py" suite --demo --case campo-multilinea
set "RESULT=%ERRORLEVEL%"
if "%RESULT%"=="1" (
    echo.
    echo Demo completada. El harness detecto el fallo esperado.
    set "RESULT=0"
) else if "%RESULT%"=="0" (
    echo.
    echo Error de la demo. Se esperaba un fallo en campo-multilinea.
    set "RESULT=2"
)
if not "%RESULT%"=="0" goto end
echo.
echo === Comparacion de versiones y reduccion del CSV ===
pushd "%~dp0"
%PYTHON% -X utf8 "%~dp0harness.py" demo
set "RESULT=%ERRORLEVEL%"
popd
:end
pause
exit /b %RESULT%
