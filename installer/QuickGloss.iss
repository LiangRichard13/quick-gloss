; QuickGloss installer script for Inno Setup 6
; Build from the repository root:
;   "C:\Users\<user>\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer\QuickGloss.iss

#define MyAppName "QuickGloss"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "QuickGloss"
#define MyAppURL "https://github.com/LiangRichard13/quick-gloss"
#define MyAppExeName "WordTranslator.exe"
#define MySourceDir "..\dist\WordTranslator"

[Setup]
AppId={{ea95980a-bdfb-4c79-ab4a-1a3c5ce29c1c}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCopyright=Copyright (C) 2026 QuickGloss
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=QuickGloss-v{#MyAppVersion}-win64-setup
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
AllowNoIcons=yes
RestartIfNeededByRun=no
UsePreviousAppDir=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Comment: "QuickGloss translation assistant"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function StopQuickGloss(): Boolean;
var
  ResultCode: Integer;
begin
  // 结束正在运行的 QuickGloss，确保文件可被覆盖/卸载（用户配置保留在 %APPDATA%\WordTranslator）
  Exec('taskkill.exe', '/IM WordTranslator.exe /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopQuickGloss();
  Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  StopQuickGloss();
  Result := True;
end;
