; StormVR - instalador (Inno Setup 6).
; Compilar:  ISCC /DAppVersion=0.4-fork.1 /DPackDir=C:\pack /OC:\saida installer\StormVR.iss
; PackDir precisa ter: stormvr\ (driver + web + watcher), python\ (Python embutivel), gamepad\, stormvr.ico, LEIA-ME.txt
#ifndef AppVersion
  #define AppVersion "dev"
#endif
#ifndef PackDir
  #define PackDir "..\pack"
#endif

[Setup]
AppId={{5A808CF5-1E17-451C-A091-248087F8E45C}
AppName=StormVR
AppVersion={#AppVersion}
AppVerName=StormVR {#AppVersion}
AppPublisher=StormVR (fork forkerrr)
AppPublisherURL=https://github.com/forkerrr/StormVR
AppSupportURL=https://github.com/forkerrr/StormVR/issues
; O driver vai para SteamVR\drivers\stormvr; a pasta do SteamVR e descoberta sozinha (veja [Code]).
DefaultDirName={code:GetDriverDir}
UsePreviousAppDir=no
DisableDirPage=yes
DisableProgramGroupPage=yes
DefaultGroupName=StormVR
PrivilegesRequired=admin
; Admin e preciso para escrever em Program Files\Steam. A chave "iniciar com o Windows" vai para o usuario que instala; se for outro admin
; (UAC com outra conta), o botao "Iniciar com o Windows" do menu da bandeja escreve na conta certa.
UsedUserAreasWarning=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=StormVR-Setup-{#AppVersion}
SetupIconFile={#PackDir}\stormvr.ico
UninstallDisplayIcon={app}\stormvr.ico
UninstallFilesDir={commonappdata}\StormVR\uninstall
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
SetupLogging=yes
VersionInfoVersion=0.4.0.1
VersionInfoDescription=Instalador do StormVR

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "autostart"; Description: "Iniciar o StormVR (bandeja) junto com o Windows"; GroupDescription: "Opções:"
Name: "desktopicon"; Description: "Criar um atalho na Área de Trabalho"; GroupDescription: "Opções:"; Flags: unchecked

[Files]
Source: "{#PackDir}\stormvr\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PackDir}\python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PackDir}\gamepad\*"; DestDir: "{app}\gamepad"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PackDir}\stormvr.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PackDir}\LEIA-ME.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\StormVR (bandeja)"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\watcher\stormvr_tray.py"""; WorkingDir: "{app}\watcher"; IconFilename: "{app}\stormvr.ico"
Name: "{group}\StormVR Gamepad"; Filename: "{app}\gamepad\stormvr_gamepad.exe"; WorkingDir: "{app}\gamepad"
Name: "{group}\Pasta do StormVR"; Filename: "{app}"
Name: "{group}\LEIA-ME"; Filename: "{app}\LEIA-ME.txt"
Name: "{group}\Desinstalar o StormVR"; Filename: "{uninstallexe}"
Name: "{autodesktop}\StormVR"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\watcher\stormvr_tray.py"""; WorkingDir: "{app}\watcher"; IconFilename: "{app}\stormvr.ico"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "StormVR"; ValueData: """{app}\python\pythonw.exe"" ""{app}\watcher\stormvr_tray.py"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
; Firewall: libera a bandeja/Python embutido so em redes privadas e de dominio (descoberta do PC pelo celular e painel WEB). Sem isso o Windows pergunta.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""StormVR (bandeja e painel WEB)"""; Flags: runhidden; StatusMsg: "Configurando o firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""StormVR (bandeja e painel WEB)"" dir=in action=allow program=""{app}\python\pythonw.exe"" enable=yes profile=private,domain"; Flags: runhidden
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\watcher\stormvr_tray.py"""; WorkingDir: "{app}\watcher"; Description: "Abrir o StormVR agora"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""StormVR (bandeja e painel WEB)"""; Flags: runhidden; RunOnceId: "RemoverRegraFirewall"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
Type: filesandordirs; Name: "{localappdata}\StormVR"

[Code]
var
  SteamVRDir: String;               // pasta do SteamVR (a que contem "drivers")
  PickPage: TInputDirWizardPage;    // so aparece se nao achar o SteamVR sozinho

// ---------------------------------------------------------------------------------------------- achar o SteamVR
function SteamRoot: String;
begin
  Result := '';
  if not RegQueryStringValue(HKCU, 'Software\Valve\Steam', 'SteamPath', Result) then
    if not RegQueryStringValue(HKLM32, 'SOFTWARE\Valve\Steam', 'InstallPath', Result) then
      Result := '';
  StringChangeEx(Result, '/', '\', True);
end;

// extrai X de uma linha do libraryfolders.vdf:   "path"    "D:\\Biblioteca"
function VdfPathValue(Line: String): String;
var
  S: String;
  P: Integer;
begin
  Result := '';
  S := Trim(Line);
  if Copy(S, 1, 6) <> '"path"' then Exit;
  Delete(S, 1, 6);
  P := Pos('"', S);
  if P = 0 then Exit;
  Delete(S, 1, P);
  P := Pos('"', S);
  if P = 0 then Exit;
  Result := Copy(S, 1, P - 1);
  StringChangeEx(Result, '\\', '\', True);
end;

function TrySteamVR(Base: String): String;
begin
  Result := '';
  if Base = '' then Exit;
  if DirExists(Base + '\steamapps\common\SteamVR\drivers') then
    Result := Base + '\steamapps\common\SteamVR';
end;

function DetectSteamVR: String;
var
  Root, Cand: String;
  Lines: TArrayOfString;
  I: Integer;
  Loaded: Boolean;
begin
  Result := ExpandConstant('{param:STEAMVR|}');      // para testes/uso avancado: /STEAMVR="D:\...\SteamVR"
  if Result <> '' then Exit;
  Root := SteamRoot;
  Cand := TrySteamVR(Root);
  if Cand <> '' then begin Result := Cand; Exit; end;
  if Root <> '' then begin
    Loaded := LoadStringsFromFile(Root + '\steamapps\libraryfolders.vdf', Lines);
    if not Loaded then Loaded := LoadStringsFromFile(Root + '\config\libraryfolders.vdf', Lines);
    if Loaded then
      for I := 0 to GetArrayLength(Lines) - 1 do
      begin
        Cand := TrySteamVR(VdfPathValue(Lines[I]));
        if Cand <> '' then begin Result := Cand; Exit; end;
      end;
  end;
  Cand := TrySteamVR(ExpandConstant('{commonpf32}') + '\Steam');
  if Cand <> '' then Result := Cand;
end;

function GetDriverDir(Param: String): String;
begin
  if SteamVRDir <> '' then
    Result := SteamVRDir + '\drivers\stormvr'
  else
    Result := ExpandConstant('{commonpf32}') + '\Steam\steamapps\common\SteamVR\drivers\stormvr';
end;

// ---------------------------------------------------------------------------------------------- fechar o que esta em uso
function SteamVRRunning: Boolean;
var
  RC: Integer;
begin
  Result := Exec(ExpandConstant('{cmd}'), '/C tasklist /FI "IMAGENAME eq vrserver.exe" 2>nul | find /I "vrserver.exe" >nul', '', SW_HIDE, ewWaitUntilTerminated, RC) and (RC = 0);
end;

function StopSteamVR: Boolean;
var
  RC, I: Integer;
begin
  Result := True;
  if not SteamVRRunning then Exit;
  Log('SteamVR aberto: pedindo para fechar');
  Exec(ExpandConstant('{cmd}'), '/C taskkill /IM vrmonitor.exe >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, RC);
  for I := 1 to 10 do
  begin
    if not SteamVRRunning then Break;
    Sleep(1000);
  end;
  if SteamVRRunning then
  begin
    Log('SteamVR nao fechou sozinho: forcando');
    Exec(ExpandConstant('{cmd}'), '/C taskkill /F /IM vrserver.exe /IM vrcompositor.exe /IM vrmonitor.exe /IM vrdashboard.exe /IM vrwebhelper.exe >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, RC);
    Sleep(1500);
  end;
  Result := not SteamVRRunning;
end;

// encerra qualquer processo cujo .exe esteja dentro da pasta do StormVR (bandeja, painel WEB, app de config, gamepad)
procedure KillProcessesUnder(Dir: String);
var
  RC: Integer;
  Cmd: String;
begin
  if Dir = '' then Exit;
  StringChangeEx(Dir, '''', '''''', True);
  Cmd := '-NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith(''' + Dir + '\'', [StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"';
  Exec('powershell.exe', Cmd, '', SW_HIDE, ewWaitUntilTerminated, RC);
end;

// ---------------------------------------------------------------------------------------------- assistente
function InitializeSetup: Boolean;
begin
  Result := True;
  SteamVRDir := DetectSteamVR;
  if (SteamVRDir <> '') and (not DirExists(SteamVRDir + '\drivers')) then
  begin
    Log('Pasta informada nao tem "drivers": ' + SteamVRDir);
    SteamVRDir := '';
  end;
  if (SteamVRDir = '') and WizardSilent then
  begin
    Log('SteamVR nao encontrado (instalacao silenciosa): use /STEAMVR="caminho"');
    Result := False;
  end;
  if SteamVRDir <> '' then Log('SteamVR: ' + SteamVRDir);
end;

procedure InitializeWizard;
begin
  PickPage := CreateInputDirPage(wpWelcome, 'Localizar o SteamVR', 'Não encontrei o SteamVR automaticamente.',
    'Selecione a pasta do SteamVR (a que contém a pasta "drivers"), por exemplo D:\Steam\steamapps\common\SteamVR', False, '');
  PickPage.Add('');
  PickPage.Values[0] := ExpandConstant('{commonpf32}') + '\Steam\steamapps\common\SteamVR';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = PickPage.ID) and (SteamVRDir <> '');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = PickPage.ID then
  begin
    if DirExists(PickPage.Values[0] + '\drivers') then
    begin
      SteamVRDir := PickPage.Values[0];
      WizardForm.DirEdit.Text := GetDriverDir('');
    end
    else
    begin
      MsgBox('Essa pasta não contém a pasta "drivers". Escolha a pasta do SteamVR (steamapps\common\SteamVR).', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := 'SteamVR encontrado em:' + NewLine + Space + SteamVRDir + NewLine + NewLine +
            'O StormVR será instalado em:' + NewLine + Space + GetDriverDir('') + NewLine + NewLine +
            'Antes de instalar, o instalador vai:' + NewLine +
            Space + '- fechar o SteamVR, se estiver aberto;' + NewLine +
            Space + '- apagar a pasta antiga drivers\keyboardtouch, se existir (causaria controles duplicados).' + NewLine;
  if MemoTasksInfo <> '' then Result := Result + NewLine + MemoTasksInfo + NewLine;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  RC: Integer;
begin
  Result := '';
  KillProcessesUnder(GetDriverDir(''));
  if not StopSteamVR then
  begin
    Result := 'Não consegui fechar o SteamVR. Feche-o e tente de novo.';
    Exit;
  end;
  if DirExists(SteamVRDir + '\drivers\keyboardtouch') then
  begin
    Log('Apagando driver antigo: ' + SteamVRDir + '\drivers\keyboardtouch');
    DelTree(SteamVRDir + '\drivers\keyboardtouch', True, True, True);
  end;
  Exec(ExpandConstant('{cmd}'), '/C schtasks /delete /tn "StormVR Watcher" /f >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, RC);   // tarefa das versoes antigas
end;

// ---------------------------------------------------------------------------------------------- desinstalar
function InitializeUninstall: Boolean;
begin
  Result := True;
  KillProcessesUnder(ExpandConstant('{app}'));
  if not StopSteamVR then
  begin
    MsgBox('Não consegui fechar o SteamVR. Feche-o e tente desinstalar de novo.', mbError, MB_OK);
    Result := False;
  end;
end;
