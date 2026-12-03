@echo off
REM Remove o inicio automatico do StormVR Watcher.
schtasks /delete /tn "StormVR Watcher" /f
echo Inicio automatico removido. Se o watcher ainda estiver ativo agora, encerre "pythonw.exe" (ou "pyw.exe") no Gerenciador de Tarefas ou reinicie o PC.
pause
