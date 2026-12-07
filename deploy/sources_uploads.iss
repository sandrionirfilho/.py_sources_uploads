; Instalador Inno Setup do Sources Uploads.

#ifndef MyAppVersion
#define MyAppVersion "0.0.1"
#endif

#define MyAppName "Sources Uploads"
#define MyAppPublisher "Bom Futuro Energia"
#define MyAppExeName "SourcesUploads.exe"

[Setup]
AppId={{B8E4F2C5-6E39-4A1B-8D7F-3C9E5A82F014}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppComments=Automação
DefaultDirName={autopf}\Bom Futuro Energia\Automação\Sources Uploads
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=SourcesUploads-v{#MyAppVersion}-Setup
SetupIconFile=..\app\static\logo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
CloseApplications=force
RestartApplications=no
RestartIfNeededByRun=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
[Dirs]
Name: "{app}"; Permissions: users-modify
Name: "{app}\dados"; Permissions: users-modify; Flags: uninsneveruninstall

[Files]
Source: "..\dist\SourcesUploads\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar o Sources Uploads"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""Sources Uploads"""; Flags: runhidden

[Code]
function ExecutavelEmUso: Boolean;
var
  ResultCode, I: Integer;
  Arquivo: String;
  Linhas: TArrayOfString;
begin
  Arquivo := ExpandConstant('{tmp}\uploads-processos.txt');
  Exec(ExpandConstant('{cmd}'),
    '/C tasklist /FI "IMAGENAME eq {#MyAppExeName}" /NH > "' + Arquivo + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := False;
  if not LoadStringsFromFile(Arquivo, Linhas) then
    Exit;
  for I := 0 to GetArrayLength(Linhas) - 1 do
    if Pos('{#MyAppExeName}', Linhas[I]) > 0 then
    begin
      Result := True;
      Break;
    end;
end;

procedure EncerrarAplicativo;
var
  ResultCode, I: Integer;
begin
  Exec(ExpandConstant('{sys}\sc.exe'), 'failure SourcesUploads reset= 0 actions= ""', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\sc.exe'), 'config SourcesUploads start= disabled', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\sc.exe'), 'stop SourcesUploads', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  for I := 1 to 30 do
  begin
    if not ExecutavelEmUso then
      Break;
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#MyAppExeName}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Sleep(500);
  end;
end;

procedure InstalarServico;
var
  ResultCode: Integer;
  Exe, Parametros: String;
begin
  if not IsAdminInstallMode then
  begin
    MsgBox('Sem permissão de administrador o serviço do Windows não foi registrado.', mbInformation, MB_OK);
    Exit;
  end;
  Exe := ExpandConstant('{app}\{#MyAppExeName}');
  Parametros := 'config SourcesUploads binPath= "\"' + Exe + '\" --servico" start= auto DisplayName= "Sources Uploads"';
  if (not Exec(ExpandConstant('{sys}\sc.exe'), Parametros, '', SW_HIDE, ewWaitUntilTerminated, ResultCode)) or (ResultCode <> 0) then
  begin
    Parametros := 'create SourcesUploads binPath= "\"' + Exe + '\" --servico" start= auto DisplayName= "Sources Uploads"';
    if (not Exec(ExpandConstant('{sys}\sc.exe'), Parametros, '', SW_HIDE, ewWaitUntilTerminated, ResultCode)) or (ResultCode <> 0) then
    begin
      MsgBox('Não foi possível registrar o serviço do Windows.', mbError, MB_OK);
      Exit;
    end;
  end;
  Exec(ExpandConstant('{sys}\sc.exe'), 'description SourcesUploads "Escuta dos instaladores publicados."', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\sc.exe'), 'failure SourcesUploads reset= 86400 actions= restart/5000/restart/5000/restart/5000', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\sc.exe'), 'config SourcesUploads depend= Tcpip', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\sc.exe'), 'start SourcesUploads', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssInstall then
    EncerrarAplicativo;
  if CurStep = ssPostInstall then
  begin
    if IsAdminInstallMode then
    begin
      Exec('netsh', 'advfirewall firewall delete rule name="Sources Uploads"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Exec('netsh', 'advfirewall firewall add rule name="Sources Uploads" dir=in action=allow protocol=TCP localport=51515', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Exec('netsh', 'advfirewall firewall delete rule name="Sources Uploads comando"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    end;
    ForceDirectories(ExpandConstant('{app}\dados'));
    SaveStringToFile(ExpandConstant('{app}\dados\reabrir.janela'), 'reabrir', False);
    InstalarServico;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    EncerrarAplicativo;
    Exec(ExpandConstant('{sys}\sc.exe'), 'delete SourcesUploads', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Exec('netsh', 'advfirewall firewall delete rule name="Sources Uploads"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Exec('netsh', 'advfirewall firewall delete rule name="Sources Uploads comando"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;
