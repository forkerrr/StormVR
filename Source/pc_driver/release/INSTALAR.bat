@echo off
setlocal
REM StormVR - instalador. Copia a pasta "stormvr" deste zip para SteamVR\drivers.
REM Uso: duplo clique, ou  INSTALAR.bat "D:\Steam\steamapps\common\SteamVR"   (feche o SteamVR antes)
set "STEAMVR=%~1"
if not "%STEAMVR%"=="" goto :check
for /f "tokens=2*" %%A in ('reg query "HKCU\Software\Valve\Steam" /v SteamPath 2^>nul') do set "STEAMROOT=%%B"
if defined STEAMROOT set "STEAMVR=%STEAMROOT:/=\%\steamapps\common\SteamVR"
if exist "%STEAMVR%\drivers" goto :check
set "STEAMVR=C:\Program Files (x86)\Steam\steamapps\common\SteamVR"
if exist "%STEAMVR%\drivers" goto :check
echo Nao achei o SteamVR automaticamente.
set /p "STEAMVR=Cole aqui o caminho da pasta do SteamVR (ex.: D:\Steam\steamapps\common\SteamVR): "
:check
set "STEAMVR=%STEAMVR:"=%"
if not exist "%STEAMVR%\drivers" goto :nosteam
if not exist "%~dp0stormvr\bin\win64\driver_stormvr.dll" goto :nopkg
tasklist /FI "IMAGENAME eq vrserver.exe" 2>nul | find /I "vrserver.exe" >nul
if %errorlevel%==0 goto :running
echo Instalando em "%STEAMVR%\drivers\stormvr" ...
xcopy /E /I /Y /Q "%~dp0stormvr" "%STEAMVR%\drivers\stormvr" >nul
if errorlevel 1 goto :fail
echo.
echo Pronto! StormVR instalado em "%STEAMVR%\drivers\stormvr"
echo.
echo  - Se existir a pasta antiga drivers\keyboardtouch, APAGUE-A (senao aparecem controles duplicados).
echo  - Para o VR so abrir quando o celular conectar, rode UMA vez:
echo    "%STEAMVR%\drivers\stormvr\watcher\watcher_autostart_ligar.bat"
echo  - A bandeja e o painel WEB precisam do Python 3 (python.org, marque "py launcher").
echo  - Leia o LEIA-ME.txt para o resto.
if "%~1"=="" pause
exit /b 0
:nosteam
echo Pasta do SteamVR nao encontrada: "%STEAMVR%"
echo Uso: INSTALAR.bat "D:\Steam\steamapps\common\SteamVR"
if "%~1"=="" pause
exit /b 1
:nopkg
echo Nao encontrei a pasta "stormvr" ao lado deste arquivo. Extraia o zip inteiro antes de instalar.
if "%~1"=="" pause
exit /b 1
:running
echo O SteamVR esta aberto. Feche-o (pelo icone da bandeja ou pela janelinha do SteamVR) e rode de novo.
if "%~1"=="" pause
exit /b 1
:fail
echo Falha ao copiar os arquivos. Feche o SteamVR e tente de novo.
if "%~1"=="" pause
exit /b 1
