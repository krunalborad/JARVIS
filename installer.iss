; Inno Setup script (https://jrsoftware.org/isinfo.php) - run build_exe.bat first
[Setup]
AppName=Jarvis AI Assistant
AppVersion=2.0
DefaultDirName={autopf}\Jarvis
DefaultGroupName=Jarvis
OutputBaseFilename=Jarvis-Setup
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\Jarvis\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{group}\Jarvis"; Filename: "{app}\Jarvis.exe"
Name: "{autodesktop}\Jarvis"; Filename: "{app}\Jarvis.exe"

[Run]
Filename: "{app}\Jarvis.exe"; Description: "Launch Jarvis"; Flags: nowait postinstall skipifsilent
