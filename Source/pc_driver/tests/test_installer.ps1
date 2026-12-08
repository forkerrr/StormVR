# Teste do instalador StormVR-Setup (Windows). Roda no GitHub Actions; pode rodar a mao num Windows de testes (ele cria e apaga chaves de registro).
# Uso: powershell -File test_installer.ps1 -Setup .\out\StormVR-Setup-dev.exe -Repo . -GateTest .\build\Release\driver_gate_test.exe
param([Parameter(Mandatory)][string]$Setup, [Parameter(Mandatory)][string]$Repo, [string]$GateTest = "")
$ErrorActionPreference = 'Stop'
$script:fail = 0
function Check([string]$name, $ok) { if ($ok) { Write-Host "PASS  $name" } else { Write-Host "FAIL  $name"; $script:fail++ } }
function Q([string]$p) { return '"' + $p + '"' }
function RunSetup([string[]]$extra, [string]$log) {
    $a = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', "/LOG=$(Q $log)") + $extra
    return (Start-Process -FilePath $Setup -ArgumentList $a -Wait -PassThru).ExitCode
}
function WaitGone([string]$path, [int]$sec) { for ($i = 0; $i -lt $sec; $i++) { if (-not (Test-Path $path)) { return $true }; Start-Sleep 1 }; return -not (Test-Path $path) }

$base = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { $env:TEMP }
$tmp = Join-Path $base 'stormvr_inst'
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $tmp | Out-Null
$appId = '{5A808CF5-1E17-451C-A091-248087F8E45C}_is1'
$uninstKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\$appId"
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$startMenu = Join-Path ([Environment]::GetFolderPath('CommonPrograms')) 'StormVR'

# ============================================================ 1) instalacao silenciosa em um "SteamVR" de mentira
$fake1 = Join-Path $tmp 'fake1\SteamVR'
New-Item -ItemType Directory -Force "$fake1\drivers\keyboardtouch", "$fake1\drivers\outro" | Out-Null
Set-Content "$fake1\drivers\keyboardtouch\driver.vrdrivermanifest" '{}'          # driver ANTIGO: tem que ser apagado
Set-Content "$fake1\drivers\outro\x.txt" 'nao mexer'                                # driver de outra pessoa: tem que ficar
$rc = RunSetup @("/STEAMVR=$(Q $fake1)") "$tmp\install1.log"
Check "instalacao silenciosa termina com codigo 0" ($rc -eq 0)
$app = "$fake1\drivers\stormvr"
$must = 'bin\win64\driver_stormvr.dll', 'bin\win64\stormvr_config.exe', 'bin\win64\openvr_api.dll', 'driver.vrdrivermanifest',
        'resources\settings\default.vrsettings', 'web\stormvr_web.py', 'watcher\stormvr_tray.py', 'watcher\stormvr_watcher.py',
        'python\pythonw.exe', 'python\python.exe', 'python\python312.dll', 'gamepad\stormvr_gamepad.exe', 'stormvr.ico', 'LEIA-ME.txt'
$miss = @($must | Where-Object { -not (Test-Path "$app\$_") })
Check "todos os arquivos instalados (faltando: $($miss -join ', '))" ($miss.Count -eq 0)
Check "painel_python (tkinter) NAO vai no instalador" (-not (Test-Path "$app\painel_python"))
Check "driver antigo drivers\keyboardtouch foi APAGADO sozinho" (-not (Test-Path "$fake1\drivers\keyboardtouch"))
Check "driver de outra pessoa (drivers\outro) nao foi tocado" ((Get-Content "$fake1\drivers\outro\x.txt") -eq 'nao mexer')
$run = (Get-ItemProperty $runKey -Name StormVR -ErrorAction SilentlyContinue).StormVR
Check "inicio com o Windows ligado (chave Run) aponta para o Python embutido e a bandeja" ($run -and $run -like '*python\pythonw.exe*' -and $run -like '*stormvr_tray.py*')
$fwName = 'StormVR (bandeja e painel WEB)'
function FwRule { return ((netsh advfirewall firewall show rule name="$fwName" 2>&1 | Out-String) -match 'Rule Name|Nome da Regra') }
Check "regra de firewall criada para o Python embutido (a bandeja e o painel nao pedem permissao ao Windows)" (FwRule)
foreach ($n in 'StormVR (bandeja).lnk', 'StormVR Gamepad.lnk', 'Pasta do StormVR.lnk', 'LEIA-ME.lnk', 'Desinstalar o StormVR.lnk') {
    Check "atalho no Menu Iniciar: $n" (Test-Path "$startMenu\$n")
}
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut("$startMenu\StormVR (bandeja).lnk")
Check "atalho da bandeja executa o pythonw embutido com stormvr_tray.py" ($lnk.TargetPath -like '*python\pythonw.exe' -and $lnk.Arguments -like '*stormvr_tray.py*')
$u = Get-ItemProperty $uninstKey -ErrorAction SilentlyContinue
Check "aparece em Aplicativos e recursos (desinstalador registrado)" ($u -and $u.DisplayName -like 'StormVR*')
$unins = Join-Path $env:ProgramData 'StormVR\uninstall\unins000.exe'
Check "desinstalador fica fora da pasta do SteamVR" (Test-Path $unins)

# ============================================================ 2) o Python EMBUTIDO roda o nosso codigo (usuario nao precisa instalar Python)
$py = "$app\python\python.exe"
$o = (& $py -c "import ctypes, winreg, socket, json, http.server, threading, subprocess, urllib.request; print('stdlib-ok')" 2>&1 | Out-String)
Check "Python embutido tem tudo que a bandeja e o painel usam" ($o -match 'stdlib-ok')
& $py "$app\watcher\stormvr_watcher.py" --help *> $null
Check "watcher abre com o Python embutido (--help)" ($LASTEXITCODE -eq 0)
$o = (& $py -c "import sys; sys.path.insert(0, r'$app\watcher'); import stormvr_tray as T; print(T.autostart_command())" 2>&1 | Out-String)
Check "bandeja importa no Python embutido e monta o comando de inicio ($($o.Trim()))" ($o -like '*pythonw.exe*stormvr_tray.py*')
$wp = Start-Process -FilePath $py -ArgumentList (Q "$app\web\stormvr_web.py"), '--driver', '--port', '18787' -PassThru -WindowStyle Hidden
$code = 0
for ($i = 0; $i -lt 10 -and $code -ne 200; $i++) { Start-Sleep 1; try { $code = (Invoke-WebRequest 'http://127.0.0.1:18787/' -UseBasicParsing -TimeoutSec 3).StatusCode } catch { $code = 0 } }
Stop-Process -Id $wp.Id -Force -ErrorAction SilentlyContinue
Check "painel WEB sobe com o Python embutido (HTTP $code)" ($code -eq 200)
& $py "$Repo\Source\pc_driver\tests\test_watcher.py" *> "$tmp\tw.txt"
Check "teste do watcher passa rodando no Python embutido" ($LASTEXITCODE -eq 0)
& $py "$Repo\Source\pc_driver\tests\test_tray.py" *> "$tmp\tt.txt"
Check "teste da bandeja passa rodando no Python embutido" ($LASTEXITCODE -eq 0)
if ($GateTest -ne "") {
    foreach ($s in 1, 2) {
        & $GateTest $s "$app\bin\win64\driver_stormvr.dll" *> "$tmp\gate$s.txt"
        Check "driver INSTALADO passa no teste do SteamVR de mentira (cenario $s)" ($LASTEXITCODE -eq 0)
    }
}

# ============================================================ 3) atualizar por cima com bandeja e "SteamVR" abertos
$dummy = Start-Process -FilePath "$app\python\pythonw.exe" -ArgumentList '-c', '"import time; time.sleep(600)"' -PassThru
Copy-Item (Join-Path $env:SystemRoot 'System32\ping.exe') "$tmp\vrserver.exe"
$fakeVr = Start-Process -FilePath "$tmp\vrserver.exe" -ArgumentList '-n', '300', '127.0.0.1' -PassThru -WindowStyle Hidden
Start-Sleep 2
Check "(preparo) processo da bandeja e 'SteamVR' abertos" ((Get-Process -Id $dummy.Id -ErrorAction SilentlyContinue) -and (Get-Process -Id $fakeVr.Id -ErrorAction SilentlyContinue))
$rc = RunSetup @("/STEAMVR=$(Q $fake1)") "$tmp\install2.log"
Check "atualizacao por cima termina com codigo 0" ($rc -eq 0)
Check "o instalador fechou o processo da bandeja que estava aberto" (-not (Get-Process -Id $dummy.Id -ErrorAction SilentlyContinue))
Check "o instalador fechou o 'SteamVR' (vrserver.exe) que estava aberto" (-not (Get-Process -Id $fakeVr.Id -ErrorAction SilentlyContinue))
$miss = @($must | Where-Object { -not (Test-Path "$app\$_") })
Check "arquivos continuam todos la apos atualizar" ($miss.Count -eq 0)

# ============================================================ 4) SteamVR nao encontrado: falha limpa e nada instalado
$rc = RunSetup @("/STEAMVR=$(Q "$tmp\nao\existe")") "$tmp\install3.log"
Check "SteamVR inexistente: instalador silencioso falha (codigo $rc)" ($rc -ne 0)
Check "SteamVR inexistente: nada foi criado" (-not (Test-Path "$tmp\nao"))

# ============================================================ 5) detectar o SteamVR sozinho, em OUTRA biblioteca do Steam
$steam = Join-Path $tmp 'steam'; $lib2 = Join-Path $tmp 'lib2'
New-Item -ItemType Directory -Force "$steam\steamapps", "$lib2\steamapps\common\SteamVR\drivers" | Out-Null
$e1 = $steam.Replace('\', '\\'); $e2 = $lib2.Replace('\', '\\')
$vdf = "`"libraryfolders`"`r`n{`r`n`t`"0`"`r`n`t{`r`n`t`t`"path`"`t`t`"$e1`"`r`n`t}`r`n`t`"1`"`r`n`t{`r`n`t`t`"path`"`t`t`"$e2`"`r`n`t}`r`n}`r`n"
[IO.File]::WriteAllText("$steam\steamapps\libraryfolders.vdf", $vdf)
$steamKey = 'HKCU:\Software\Valve\Steam'
$hadKey = Test-Path $steamKey; $oldPath = if ($hadKey) { (Get-ItemProperty $steamKey -ErrorAction SilentlyContinue).SteamPath } else { $null }
New-Item -Path $steamKey -Force | Out-Null
Set-ItemProperty -Path $steamKey -Name SteamPath -Value ($steam.Replace('\', '/'))    # o Steam grava com barras normais
$rc = RunSetup @() "$tmp\install4.log"
$app2 = "$lib2\steamapps\common\SteamVR\drivers\stormvr"
Check "deteccao automatica: instalou na biblioteca certa do Steam (codigo $rc)" ($rc -eq 0 -and (Test-Path "$app2\bin\win64\driver_stormvr.dll"))

# ============================================================ 6) desinstalar: tudo some
$rc = (Start-Process -FilePath $unins -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$(Q "$tmp\uninstall.log")" -Wait -PassThru).ExitCode
Check "desinstalador termina com codigo 0" ($rc -eq 0)
Check "pasta do driver foi apagada por inteiro (inclusive o Python embutido)" (WaitGone $app2 60)
Check "drivers\stormvr foi apagado, SteamVR\drivers continua" ((-not (Test-Path $app2)) -and (Test-Path "$lib2\steamapps\common\SteamVR\drivers"))
Check "atalhos do Menu Iniciar removidos" (WaitGone $startMenu 20)
Check "inicio com o Windows removido (chave Run)" (-not (Get-ItemProperty $runKey -Name StormVR -ErrorAction SilentlyContinue))
Check "removido de Aplicativos e recursos" (-not (Test-Path $uninstKey))
Check "regra de firewall removida ao desinstalar" (-not (FwRule))

# ------------------------------------------------------------ limpeza do que o teste criou fora da pasta temporaria
if ($hadKey) { if ($oldPath) { Set-ItemProperty -Path $steamKey -Name SteamPath -Value $oldPath } } else { Remove-Item $steamKey -Recurse -Force -ErrorAction SilentlyContinue }
Remove-Item "$fake1" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host ""
Write-Host ("RESULTADO: " + $(if ($script:fail -eq 0) { 'TUDO OK' } else { "$($script:fail) FALHA(S)" }))
foreach ($f in 'install1.log', 'install4.log') {
    if (Test-Path "$tmp\$f") { Write-Host "--- $f (linhas com SteamVR/StormVR/Erro) ---"; Select-String -Path "$tmp\$f" -Pattern 'SteamVR|keyboardtouch|StormVR|Exception|Erro|Failed' | Select-Object -First 12 | ForEach-Object { Write-Host $_.Line } }
}
if ($script:fail -ne 0) { foreach ($f in 'tw.txt', 'tt.txt') { if (Test-Path "$tmp\$f") { Write-Host "--- $f (fim) ---"; Get-Content "$tmp\$f" -Tail 12 } } }
exit $(if ($script:fail -eq 0) { 0 } else { 1 })
