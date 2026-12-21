[Setup]
AppId=TFTLab.Desktop
AppName=TFTLab 云顶实验室
AppVersion=0.2.1
AppPublisher=L0ner111
AppPublisherURL=https://github.com/L0ner111/TFTLab
VersionInfoVersion=0.2.1.0
SetupIconFile=app.ico
UninstallDisplayIcon={app}\TFTLab.exe
DefaultDirName={localappdata}\Programs\TFTLab
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
OutputDir=release
OutputBaseFilename=TFTLab-Setup-v0.2.1-x64
Compression=lzma2/fast
SolidCompression=yes
AppMutex=TFTLabRunning010
[Messages]
SetupAppRunningError=请先在 TFTLab 左下角点击“退出程序”。如果已隐藏到托盘，请先打开主窗口。退出后点击确定继续安装。
UninstallAppRunningError=请先退出 TFTLab 再卸载。若已隐藏到托盘，请点击托盘图标打开主窗口，选择左下角“退出程序”，然后点击确定继续。
[Files]
Source: "dist\TFTLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[InstallDelete]
Type: files; Name: "{app}\ready-plugin.js"
[Icons]
Name: "{userdesktop}\TFTLab"; Filename: "{app}\TFTLab.exe"; WorkingDir: "{app}"
Name: "{userprograms}\TFTLab"; Filename: "{app}\TFTLab.exe"; WorkingDir: "{app}"
[UninstallDelete]
Type: files; Name: "{app}\metatft_comps.json"
Type: files; Name: "{app}\metatft_stats.json"
Type: files; Name: "{app}\rank_details_cache.json"
Type: files; Name: "{app}\rank_stats_cache.json"
Type: files; Name: "{app}\comps.previous.json"
[Registry]
Root: HKCU; Subkey: "Software\TFTLab\Desk"; Flags: dontcreatekey uninsdeletekey
Root: HKCU; Subkey: "Software\TFTLab"; Flags: dontcreatekey uninsdeletekeyifempty
