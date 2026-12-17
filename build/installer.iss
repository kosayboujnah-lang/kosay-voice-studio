; Kosay Voice Studio installer (Inno Setup 6). Per-user install: no admin rights needed.
#define AppName "Kosay Voice Studio"
#define AppVersion "2.1.0"
[Setup]
AppId={{6B2C7F4E-3E0A-4C3B-9C55-4B1F0A7D2C11}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Kosay Studio
AppPublisherURL=https://kosay-studio.vercel.app/voice
AppSupportURL=https://kosay-studio.vercel.app/voice
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=Kosay Studio
VersionInfoDescription={#AppName} Setup
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=out
OutputBaseFilename=KosayVoiceStudio-Setup-{#AppVersion}
SetupIconFile=stage\kvs.ico
UninstallDisplayIcon={app}\Kosay Voice Studio.exe
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardSmallImageFile=stage\kvs-logo-256.png
Compression=lzma2/max
LZMAUseSeparateProcess=yes
LZMADictionarySize=65536
SolidCompression=yes
LZMANumBlockThreads=2
LicenseFile=LICENSES.txt

[Languages]
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\Kosay Voice Studio.exe"; IconFilename: "{app}\kvs.ico"; AppUserModelID: "KosayStudio.KosayVoiceStudio"; Comment: "حوّل النص إلى صوت: مجاني وبدون إعلانات"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Kosay Voice Studio.exe"; IconFilename: "{app}\kvs.ico"; AppUserModelID: "KosayStudio.KosayVoiceStudio"; Tasks: desktopicon

[Run]
Filename: "{app}\Kosay Voice Studio.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function WebView2Installed(): Boolean;
var v: String;
begin
  Result := RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) and (v <> '') and (v <> '0.0.0.0');
  if not Result then
    Result := RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) and (v <> '') and (v <> '0.0.0.0');
end;

procedure CurStepChanged(CurStep: TSetupStep);
var code: Integer;
begin
  if (CurStep = ssPostInstall) and (not WebView2Installed()) then
    if MsgBox('يحتاج البرنامج إلى Microsoft WebView2 Runtime (مجاني من Microsoft). هل تريد فتح صفحة تنزيله الآن؟', mbConfirmation, MB_YESNO) = IDYES then
      ShellExec('open', 'https://go.microsoft.com/fwlink/p/?LinkId=2124703', '', '', SW_SHOWNORMAL, ewNoWait, code);
end;
