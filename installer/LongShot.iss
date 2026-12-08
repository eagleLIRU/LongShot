[Setup]
AppId=LongShot.Windows
AppName=LongShot
AppVersion=1.4.0
DefaultDirName={localappdata}\Programs\LongShot
DefaultGroupName=LongShot
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=LongShot-Setup
Compression=lzma2
SolidCompression=yes
CloseApplications=force
RestartApplications=no
UninstallDisplayIcon={app}\LongShot.exe
AppPublisher=LongShot contributors
AppPublisherURL=https://github.com/eagleLIRU/LongShot
VersionInfoProductName=LongShot
VersionInfoVersion={#SetupSetting("AppVersion")}
[Files]
Source: "com.longshot.host.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\LongShot\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\LongShot"; Filename: "{app}\LongShot.exe"
[Run]
Filename: "{app}\LongShot.exe"; Description: "Launch LongShot"; Flags: nowait postinstall skipifsilent
Filename: "{app}\LongShot.exe"; Flags: nowait; Check: IsUpdate
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "LongShot"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Google\Chrome\NativeMessagingHosts\com.longshot.host"; ValueType: string; ValueName: ""; ValueData: "{app}\com.longshot.host.json"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Microsoft\Edge\NativeMessagingHosts\com.longshot.host"; ValueType: string; ValueName: ""; ValueData: "{app}\com.longshot.host.json"; Flags: uninsdeletekey
[Code]
function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;
