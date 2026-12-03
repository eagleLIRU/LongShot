[Setup]
AppId=LongShot.Windows
AppName=LongShot
AppVersion=1.2.1
DefaultDirName={localappdata}\Programs\LongShot
DefaultGroupName=LongShot
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=LongShot-Setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\LongShot.exe
[Files]
Source: "..\dist\LongShot\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\LongShot"; Filename: "{app}\LongShot.exe"
[Run]
Filename: "{app}\LongShot.exe"; Description: "Launch LongShot"; Flags: nowait postinstall skipifsilent
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "LongShot"; Flags: uninsdeletevalue
