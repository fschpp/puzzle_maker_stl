; Instalador por usuario (sin permisos de administrador). Desde la raíz del repo, con dist\PuzzleMaker ya armado:
;   ISCC.exe /DVersion=x.y.z packaging\windows\instalador.iss
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
; no cambiar el AppId: es lo que permite actualizar sobre una instalación anterior
AppId={{F9E77DB5-9C25-4B24-8C8D-E33F88BC2DA0}
AppName=Puzzle Maker
AppVersion={#Version}
AppPublisherURL=https://github.com/fschpp/puzzle_maker_stl
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\PuzzleMaker
DefaultGroupName=Puzzle Maker
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19045
LicenseFile=..\..\LICENSE
SetupIconFile=puzzle.ico
UninstallDisplayIcon={app}\PuzzleMaker.exe
OutputDir=..\..\salida-instalador
OutputBaseFilename=PuzzleMaker-Setup-x86_64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "escritorio"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; al actualizar, no dejar bibliotecas de la versión anterior
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\PuzzleMaker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Puzzle Maker"; Filename: "{app}\PuzzleMaker.exe"
Name: "{autodesktop}\Puzzle Maker"; Filename: "{app}\PuzzleMaker.exe"; Tasks: escritorio

[Run]
Filename: "{app}\PuzzleMaker.exe"; Description: "{cm:LaunchProgram,Puzzle Maker}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; solo el registro de errores; los proyectos y el idioma elegido quedan
Type: filesandordirs; Name: "{localappdata}\PuzzleMaker"
