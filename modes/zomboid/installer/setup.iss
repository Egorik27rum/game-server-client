#ifndef AppVersion
  #error AppVersion must be passed to ISCC
#endif

[Setup]
AppId=ProjectZomboidServerClientQt
AppName=Project Zomboid Server Client
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Project Zomboid Server Client
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0.17763
DisableProgramGroupPage=yes
DisableDirPage=yes
SetupIconFile=..\mc_client\assets\app.ico
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\ProjectZomboidServerClientQt.exe
OutputDir=..\dist
OutputBaseFilename=ProjectZomboidServerClient-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern dark includetitlebar
WizardBackColor=#0e1524
WizardImageBackColor=#142139
WizardSmallImageBackColor=#0e1524
WizardImageFile=..\dist\setup-sidebar.bmp
WizardSmallImageFile=..\dist\setup-header.bmp
DisableWelcomePage=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "..\dist\ProjectZomboidServerClientQt\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Project Zomboid Server Client"; Filename: "{app}\ProjectZomboidServerClientQt.exe"; WorkingDir: "{app}"
Name: "{autoprograms}\Project Zomboid Server Client (Demo)"; Filename: "{app}\ProjectZomboidServerClientQt.exe"; Parameters: "--demo"; WorkingDir: "{app}"
Name: "{autoprograms}\Project Zomboid Server Client Setup"; Filename: "{app}\ProjectZomboidServerClientQt.exe"; Parameters: "--setup"
Name: "{autodesktop}\Project Zomboid Server Client"; Filename: "{app}\ProjectZomboidServerClientQt.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\ProjectZomboidServerClientQt.exe"; Description: "{cm:LaunchProgram,Project Zomboid Server Client}"; Flags: nowait postinstall skipifsilent

[Messages]
english.WelcomeLabel1=Project Zomboid Server Client
english.WelcomeLabel2=Install or update the client for managing a remote Project Zomboid server.%n%nYour saved server settings are kept.
russian.WelcomeLabel1=Project Zomboid Server Client
russian.WelcomeLabel2=Установка и обновление клиента для управления удалённым сервером Project Zomboid.%n%nНастройки сервера сохраняются.
