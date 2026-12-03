@echo off
REM Faz o StormVR Watcher iniciar sozinho quando voce entra no Windows (tarefa agendada do seu usuario, sem admin).
schtasks /create /tn "StormVR Watcher" /sc onlogon /rl limited /f /tr "\"%~dp0iniciar_watcher.bat\""
if %errorlevel%==0 (echo Pronto: o watcher vai iniciar com o Windows.) else (echo Nao foi possivel criar a tarefa.)
call "%~dp0iniciar_watcher.bat"
pause
