; Inno Setup Script for Fantasia Academy CRP
; Tested with Inno Setup 6.x

#define MyAppName "Fantasia Academy CRP"
#define MyAppVersion "0.2.0"
#define MyAppPublisher "Fantasia Academy"
#define MyAppURL "https://github.com/amgad781/Fantansia-crp"
#define MyAppExeName "FantasiaCRP.exe"

[Setup]
; Unique AppId generated for Fantasia CRP
AppId={{6B5D7A9C-8E23-45B1-A3C9-9E2B512B47D1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\FantasiaCRP
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=Output
OutputBaseFilename=FantasiaCRP_Setup_v{#MyAppVersion}
SetupIconFile=assets\icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin

[Languages]
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
; Copy all binaries and assets from PyInstaller dist folder
Source: "dist\FantasiaCRP\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "START_FANTASIA.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "START_FANTASIA_SAFE_MODE.bat"; DestDir: "{app}"; Flags: ignoreversion
; Ensure empty data directory exists with write permissions for standard users
Source: "assets\icon.ico"; DestDir: "{app}\assets"; Flags: ignoreversion

[Dirs]
; Grant write permissions to the data and logs directory for standard Windows users
Name: "{app}\data"; Permissions: users-full
Name: "{app}\data\backups"; Permissions: users-full
Name: "{app}\data\exports"; Permissions: users-full
Name: "{app}\data\logs"; Permissions: users-full

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\icon.ico"
Name: "{group}\{#MyAppName} (Safe Mode - No GPU)"; Filename: "{app}\START_FANTASIA.bat"; IconFilename: "{app}\assets\icon.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\icon.ico"; Tasks: desktopicon
Name: "{autodesktop}\{#MyAppName} (Safe Mode - No GPU)"; Filename: "{app}\START_FANTASIA.bat"; IconFilename: "{app}\assets\icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
