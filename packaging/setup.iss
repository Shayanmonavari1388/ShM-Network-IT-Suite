; Sh.M Network & IT Suite - Inno Setup 6

#define MyAppName "Sh.M Network & IT Suite"
#define MyAppVersion "3.4.0"
#define MyAppPublisher "Shayan Monavari"
#define MyAppURL "https://shayanmonavari.ir"
#define MyAppExeName "ShM-Network-IT-Suite.exe"
#define MyAppCopyright "Copyright (C) 2026 Shayan Monavari"

[Setup]
AppId={{A8F3C2D1-9E4B-4F7A-8C1D-2B5E6F9A0D3C}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AppCopyright={#MyAppCopyright}
DefaultDirName={localappdata}\Programs\ShM Network IT Suite
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=LICENSE-FA-EN.txt
InfoBeforeFile=INFO-FA-EN.txt
OutputDir=..\dist
OutputBaseFilename=ShM-Network-IT-Suite-Setup
SetupIconFile=..\resources\icons\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#MyAppName}
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoCopyright={#MyAppCopyright}
VersionInfoDescription={#MyAppName}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
ShowLanguageDialog=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\plugins\*"; DestDir: "{app}\plugins"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\config.json"; DestDir: "{app}"; Flags: ignoreversion onlyifdoesntexist
Source: "LICENSE-FA-EN.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "INFO-FA-EN.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\resources\icons\app.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Sh.M Products"; Filename: "https://shm.shayanmonavari.ir"
Name: "{group}\Website"; Filename: "{#MyAppURL}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
Filename: "https://shm.shayanmonavari.ir"; Description: "Open Sh.M products website / مشاهده محصولات Sh.M"; Flags: nowait postinstall skipifsilent unchecked shellexec
