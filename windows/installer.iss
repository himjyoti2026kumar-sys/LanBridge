; Inno Setup 6 Script — LanBridge (HIM Production)
; Builds setup_out\LanBridge-Setup.exe with clean in-place upgrade support

#ifndef MyAppVersion
  #define MyAppVersion "1.1.0"
#endif

[Setup]
AppId={{B48C1712-8D9C-4E1E-9C41-8A7E290F5D21}
AppName=LanBridge
AppVersion={#MyAppVersion}
AppVerName=LanBridge {#MyAppVersion}
AppPublisher=HIM Production
DefaultDirName={localappdata}\Programs\HIM Production\LanBridge
DefaultGroupName=HIM Production
AllowNoIcons=yes
SetupIconFile=assets\app_icon.ico
UninstallDisplayName=LanBridge
UninstallDisplayIcon={app}\_internal\assets\app_icon.ico
OutputDir=setup_out
OutputBaseFilename=LanBridge-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=Global\HIM_LanBridge_SingleInstance_v1
CloseApplications=yes
CloseApplicationsFilter=LanBridge.exe
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\LanBridge\*"; DestDir: "{app}"; Excludes: "UninstallLanBridge.exe"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\LanBridge"; Filename: "{app}\LanBridge.exe"; WorkingDir: "{app}"; IconFilename: "{app}\_internal\assets\app_icon.ico"; Comment: "LanBridge by HIM Production"
Name: "{autodesktop}\LanBridge"; Filename: "{app}\LanBridge.exe"; WorkingDir: "{app}"; IconFilename: "{app}\_internal\assets\app_icon.ico"; Comment: "LanBridge by HIM Production"; Tasks: desktopicon

[Run]
Filename: "{app}\LanBridge.exe"; Description: "{cm:LaunchProgram,LanBridge}"; Flags: nowait postinstall skipifsilent
