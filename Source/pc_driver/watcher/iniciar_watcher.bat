@echo off
REM Inicia o StormVR na bandeja do Windows (sem janela): icone + menu, e abre o SteamVR so quando o celular comeca a transmitir a pose.
REM Precisa do Python 3 (o mesmo do painel WEB). O log fica em %LOCALAPPDATA%\StormVR\watcher.log (o menu da bandeja abre a pasta)
where pyw >nul 2>&1
if %errorlevel%==0 goto :usepyw
where pythonw >nul 2>&1
if %errorlevel%==0 goto :usepythonw
echo Python 3 nao encontrado. Instale em python.org (marque "py launcher") e tente de novo.
pause
exit /b 1
:usepyw
start "" pyw -3 "%~dp0stormvr_tray.py"
exit /b 0
:usepythonw
start "" pythonw "%~dp0stormvr_tray.py"
exit /b 0
