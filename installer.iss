#define AppName "Graph Maker"
#define AppVersion "0.1.0-beta"
#define AppDisplayName "Graph Maker Beta 0.1.0"
#define AppExeName "Graph Maker Beta 0.1.0.exe"
#define AppSourceDir "dist_installer\Graph Maker Beta 0.1.0"

[Setup]
AppId={{B8A1EAE7-6702-4A36-B42E-B241DE17B98C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppDisplayName}
AppPublisher=Beomjun Choi
DefaultDirName={localappdata}\Programs\Graph Maker
DefaultGroupName={#AppDisplayName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=Graph Maker Beta 0.1.0 Setup
SetupIconFile=assets\GraphMaker.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ChangesAssociations=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "바탕화면 바로가기 만들기"; GroupDescription: "추가 바로가기:"; Flags: unchecked

[Files]
Source: "{#AppSourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppDisplayName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppDisplayName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Graph Maker"; ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\.cbj"; ValueType: string; ValueData: "GraphMaker.Project"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\GraphMaker.Project"; ValueType: string; ValueData: "Graph Maker project"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\GraphMaker.Project\DefaultIcon"; ValueType: string; ValueData: "{app}\{#AppExeName},0"
Root: HKCU; Subkey: "Software\Classes\GraphMaker.Project\shell\open\command"; ValueType: string; ValueData: """{app}\{#AppExeName}"" ""%1"""

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{#AppDisplayName} 실행"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
var
  InstallPath: String;
  Uninstaller: String;
  ResultCode: Integer;
begin
  Result := True;
  if RegQueryStringValue(HKCU, 'Software\Graph Maker', 'InstallPath', InstallPath) then
  begin
    Uninstaller := AddBackslash(InstallPath) + 'unins000.exe';
    if FileExists(Uninstaller) then
    begin
      if MsgBox(
        'Graph Maker Beta 0.1.0이 이미 설치되어 있습니다.' + #13#10 +
        '설치된 프로그램을 제거하시겠습니까?',
        mbConfirmation, MB_YESNO) = IDYES then
      begin
        Exec(Uninstaller, '', '', SW_SHOWNORMAL, ewNoWait, ResultCode);
      end;
      Result := False;
    end;
  end;
end;
