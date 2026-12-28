#define AppName "CipherVeil"
#define AppVersion "1.0.0"

[Setup]
AppId={{8F502558-02D1-45AB-B236-CC5E7C017D41}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\CipherVeil
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\CipherVeil.exe
SetupIconFile=..\assets\app.ico
OutputDir=..\dist
OutputBaseFilename=CipherVeil-Setup
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: checkedonce

[Files]
Source: "..\dist\CipherVeil.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\SHA256SUMS.txt"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\CipherVeil"; Filename: "{app}\CipherVeil.exe"
Name: "{autodesktop}\CipherVeil"; Filename: "{app}\CipherVeil.exe"; Tasks: desktopicon
