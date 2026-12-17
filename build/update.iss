; Kosay Voice Studio update installer (Inno Setup 6): installs only the files that changed since the previous
; release (out\patch, made by make_update.py) into the existing installation. User data is not touched.
; If copying fails, Inno Setup restores the files it already replaced.
#define AppName "Kosay Voice Studio"
#ifndef AppVersion
  #define AppVersion "2.2.1"
#endif
#define MinVersion "2.1.0"
#define UninstallKey "Software\Microsoft\Windows\CurrentVersion\Uninstall\{6B2C7F4E-3E0A-4C3B-9C55-4B1F0A7D2C11}_is1"
#define RegKey "Software\Microsoft\Windows\CurrentVersion\Uninstall\{{6B2C7F4E-3E0A-4C3B-9C55-4B1F0A7D2C11}_is1"

[Setup]
AppId={{6B2C7F4E-3E0A-4C3B-9C55-4B1F0A7D2C11}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Kosay Studio
AppPublisherURL=https://kosay-studio.vercel.app/voice
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=Kosay Studio
VersionInfoDescription={#AppName} Update
DefaultDirName={localappdata}\Programs\{#AppName}
UsePreviousAppDir=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=out
OutputBaseFilename=KosayVoiceStudio-Update-{#AppVersion}
SetupIconFile=stage\kvs.ico
Uninstallable=no
WizardStyle=modern
WizardSmallImageFile=stage\kvs-logo-256.png
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "out\patch\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

#include "common.iss"

[Code]
const
  UninstallKey = '{#UninstallKey}';

// keep a desktop shortcut only where there was one
function DesktopIconWanted(): Boolean;
begin
  Result := FileExists(ExpandConstant('{autodesktop}\{#AppName}.lnk'));
end;

function VersionToInt(V: String): Integer;
var
  I, Part, N: Integer;
begin
  Result := 0; Part := 0; N := 0;
  for I := 1 to Length(V) do
  begin
    if V[I] = '.' then begin Result := Result * 1000 + Part; Part := 0; N := N + 1; end
    else if (V[I] >= '0') and (V[I] <= '9') then Part := Part * 10 + Ord(V[I]) - Ord('0');
  end;
  Result := Result * 1000 + Part;
  while N < 2 do begin Result := Result * 1000; N := N + 1; end;
end;

function InitializeSetup(): Boolean;
var
  Installed, Location: String;
begin
  Result := False;
  if not RegQueryStringValue(HKCU, UninstallKey, 'DisplayVersion', Installed) or
     not RegQueryStringValue(HKCU, UninstallKey, 'InstallLocation', Location) or
     not FileExists(AddBackslash(Location) + 'desktop.py') then
  begin
    MsgBox('Kosay Voice Studio is not installed on this computer. Download the full installer from kosay-studio.vercel.app/voice.' + #13#10 +
           'Kosay Voice Studio غير مثبّت على هذا الجهاز. نزّل المثبّت الكامل من الموقع.', mbError, MB_OK);
    exit;
  end;
  if VersionToInt(Installed) < VersionToInt('{#MinVersion}') then
  begin
    MsgBox('This update needs version {#MinVersion} or newer (installed: ' + Installed + '). Download the full installer.' + #13#10 +
           'هذا التحديث يحتاج الإصدار {#MinVersion} أو أحدث. نزّل المثبّت الكامل.', mbError, MB_OK);
    exit;
  end;
  if VersionToInt(Installed) >= VersionToInt('{#AppVersion}') then
  begin
    MsgBox('Version ' + Installed + ' is already installed.' + #13#10 + 'الإصدار ' + Installed + ' مثبّت مسبقًا.', mbInformation, MB_OK);
    exit;
  end;
  Result := True;
end;
