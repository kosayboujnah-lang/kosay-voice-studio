; Shared by installer.iss and update.iss. No Inno uninstaller (unins000.exe is generated at compile time and could
; not be signed): Windows "Apps" runs uninstall.py with the bundled, signed pythonw.exe instead. Shortcuts start
; the app the same way, so no unsigned program of ours runs under Smart App Control.

[InstallDelete]
Type: files; Name: "{app}\unins000.exe"
Type: files; Name: "{app}\unins000.dat"
Type: files; Name: "{app}\unins000.msg"

[Registry]
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "DisplayName"; ValueData: "{#AppName}"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "DisplayVersion"; ValueData: "{#AppVersion}"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "Publisher"; ValueData: "Kosay Studio"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "URLInfoAbout"; ValueData: "https://kosay-studio.vercel.app/voice"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "DisplayIcon"; ValueData: "{app}\kvs.ico"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "InstallLocation"; ValueData: "{app}\"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "Inno Setup: App Path"; ValueData: "{app}"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "UninstallString"; ValueData: """{app}\python\pythonw.exe"" ""{app}\uninstall.py"""
Root: HKCU; Subkey: "{#RegKey}"; ValueType: string; ValueName: "QuietUninstallString"; ValueData: """{app}\python\pythonw.exe"" ""{app}\uninstall.py"" --silent"
Root: HKCU; Subkey: "{#RegKey}"; ValueType: dword; ValueName: "NoModify"; ValueData: 1
Root: HKCU; Subkey: "{#RegKey}"; ValueType: dword; ValueName: "NoRepair"; ValueData: 1
Root: HKCU; Subkey: "{#RegKey}"; ValueType: dword; ValueName: "EstimatedSize"; ValueData: 1400000

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\desktop.py"""; WorkingDir: "{app}"; IconFilename: "{app}\kvs.ico"; AppUserModelID: "KosayStudio.KosayVoiceStudio"; Comment: "حوّل النص إلى صوت: مجاني وبدون إعلانات"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\desktop.py"""; WorkingDir: "{app}"; IconFilename: "{app}\kvs.ico"; AppUserModelID: "KosayStudio.KosayVoiceStudio"; Check: DesktopIconWanted

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\desktop.py"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; console tools and 32-bit DLLs removed in 2.2.1 (never used by the app)
[InstallDelete]
Type: filesandordirs; Name: "{app}\runtime\bin"
Type: filesandordirs; Name: "{app}\webview_lib\bin"
Type: filesandordirs; Name: "{app}\webview_lib\clr_loader\ffi\dlls\x86"
Type: files; Name: "{app}\webview_lib\webview\lib\WebBrowserInterop.x86.dll"
