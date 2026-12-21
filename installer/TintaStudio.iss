; ============================================================
;  Instalador de Tinta Studio (Inno Setup 6.3 o superior)
;  Se genera con:  scripts\build_windows.ps1
;  o a mano:       ISCC.exe /DMyAppVersion=1.0.0 installer\TintaStudio.iss
;  Requiere haber compilado antes con PyInstaller (dist\Tinta Studio\).
; ============================================================

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#define MyAppName      "Tinta Studio"
#define MyAppPublisher "nar-ran"
#define MyAppURL       "https://nar-ran.github.io/tinta-studio/"
#define MyAppExeName   "Tinta Studio.exe"
#define MyProgId       "TintaStudio.Libro"

[Setup]
; AppId NO debe cambiar nunca: así las versiones nuevas se instalan encima de la anterior.
AppId={{8810BFC2-F1B3-46FE-B362-984B2299488D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL=https://github.com/nar-ran/tinta-studio/issues
AppUpdatesURL=https://github.com/nar-ran/tinta-studio/releases
AppCopyright=© 2026 nar-ran (Nikol)
VersionInfoVersion={#MyAppVersion}
VersionInfoDescription=Instalador de {#MyAppName}

; Instalación por usuario y sin pedir permisos de administrador (se puede elegir "para todos").
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
UsedUserAreasWarning=no

ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

LicenseFile=..\LICENSE
SetupIconFile=..\assets\icons\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
WizardStyle=modern

OutputDir=..\dist\instalador
OutputBaseFilename=TintaStudio-{#MyAppVersion}-Setup
Compression=lzma2/normal
SolidCompression=yes

; Cierra Tinta Studio si está abierto al actualizar o desinstalar.
CloseApplications=yes
RestartApplications=no
ChangesAssociations=yes

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked
Name: "asociar"; Description: "Abrir los archivos .tinta con Tinta Studio"; GroupDescription: "Archivos:"

[InstallDelete]
; Al actualizar, borra las librerías de la versión anterior para que no queden mezcladas.
; Solo toca la carpeta del programa: los libros y los ajustes de la usuaria NO están aquí.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Tinta Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: escritorio

[Registry]
; Asociación de archivos .tinta (HKA = usuario actual o todos, según el modo de instalación).
Root: HKA; Subkey: "Software\Classes\.tinta"; ValueType: string; ValueName: ""; ValueData: "{#MyProgId}"; Flags: uninsdeletevalue; Tasks: asociar
Root: HKA; Subkey: "Software\Classes\.tinta\OpenWithProgids"; ValueType: string; ValueName: "{#MyProgId}"; ValueData: ""; Flags: uninsdeletevalue; Tasks: asociar
Root: HKA; Subkey: "Software\Classes\{#MyProgId}"; ValueType: string; ValueName: ""; ValueData: "Libro de Tinta Studio"; Flags: uninsdeletekey; Tasks: asociar
Root: HKA; Subkey: "Software\Classes\{#MyProgId}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"; Tasks: asociar
Root: HKA; Subkey: "Software\Classes\{#MyProgId}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: asociar
Root: HKA; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".tinta"; ValueData: ""; Flags: uninsdeletekey

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent

; Nota: la desinstalación NO borra los libros (.tinta), los respaldos ni ~/.tinta_studio
; (temas importados y preferencias). Es intencional.
