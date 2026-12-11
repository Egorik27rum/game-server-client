[Setup]
AppId=Egorik27rum.GameServerClient
AppName=Game Server Client
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\Game Server Client
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0.17763
DisableProgramGroupPage=yes
SetupIconFile=modes\zomboid\mc_client\assets\app.ico
CloseApplications=yes
RestartApplications=no
OutputBaseFilename=GameServerClient-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern dark includetitlebar

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "dist\GameServerClient\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Game Server Client"; Filename: "{app}\GameServerClient.exe"
Name: "{autoprograms}\Game Server Client Setup"; Filename: "{app}\GameServerClient.exe"; Parameters: "--setup"

[Run]
Filename: "{app}\GameServerClient.exe"; Description: "{cm:LaunchProgram,Game Server Client}"; Flags: nowait postinstall skipifsilent
