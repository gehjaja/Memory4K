#ifdef Verify
#define Name "记忆只有 4KB 验证版"
#define Profile "Memory4KInstallerTest"
#else
#define Name "记忆只有 4KB"
#define Profile "Memory4K"
#endif
[Setup]
AppId={#Profile}
AppName={#Name}
AppVersion=2.0.0
VersionInfoVersion=2.0.0.0
VersionInfoDescription={#Name} 安装程序
DefaultDirName={localappdata}\Programs\{#Profile}
DefaultGroupName={#Name}
DisableProgramGroupPage=yes
DisableDirPage=no
DisableWelcomePage=no
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
SetupIconFile=build\memory.ico
UninstallDisplayIcon={app}\Memory4K.exe
AppMutex=Local\{#Profile}Running
CloseApplications=no
RestartApplications=no
UsePreviousTasks=no
OutputDir=..
OutputBaseFilename=Memory4K-2.0.0-Setup{#Suffix}

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
[Messages]
WelcomeLabel1=欢迎安装{#Name}
WelcomeLabel2=内含运行环境和局域网传输组件，不含模型权重。%n%n首次使用可选择下载千问、启用 GPU 或只用云端 API。要沿用便携版，请将安装程序放在旧版启动脚本旁运行。%n%n升级前请从应用右上角的问号菜单关闭本地服务。
SetupAppRunningError=请在{#Name}右上角点问号，选择「关闭本地服务」，然后重试。
UninstallAppRunningError=请在{#Name}右上角点问号，选择「关闭本地服务」，然后重试。

[Tasks]
Name: desktopicon; Description: "创建桌面快捷方式"; GroupDescription: "快捷方式"
Name: reuse; Description: "复用旁边的千问模型（请保留原文件）"; GroupDescription: "检测到便携版"; Check: HasModel
Name: archive; Description: "复制旧档案、聊天记录与 API 配置（请确认来源可信）"; GroupDescription: "检测到便携版"; Flags: unchecked; Check: HasArchive

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs
[Icons]
Name: "{userdesktop}\{#Name}"; Filename: "{app}\Memory4K.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userprograms}\{#Name}"; Filename: "{app}\Memory4K.exe"; WorkingDir: "{app}"
Name: "{userprograms}\{#Name} 使用说明"; Filename: "{app}\安装与升级.txt"
Name: "{userprograms}\{#Name} 告别实验手记"; Filename: "{app}\告别之后.html"
Name: "{userprograms}\{#Name} 五路实验手记"; Filename: "{app}\五路同行.html"
Name: "{userprograms}\{#Name} 遗忘实验指南"; Filename: "{app}\遗忘实验指南.txt"
[Run]
Filename: "{app}\Memory4K.exe"; Description: "打开{#Name}"; Flags: postinstall skipifsilent nowait

[Code]
function HasModel: Boolean;
begin
  Result := FileExists(ExpandConstant('{src}\runtime\qwen3.gguf')) and
    not FileExists(ExpandConstant('{localappdata}\{#Profile}\runtime\qwen3.gguf'));
end;

function HasArchive: Boolean;
begin
  Result := FileExists(ExpandConstant('{src}\data\lab.sqlite3')) and
    not FileExists(ExpandConstant('{localappdata}\{#Profile}\data\lab.sqlite3'));
end;

procedure Migrate(Kind, Title: String);
var
  ExitCode: Integer;
  Base: String;
begin
  Base := ExpandConstant('{app}\app');
  WizardForm.StatusLabel.Caption := Title + '…';
  if (not Exec(Base + '\pythonw.exe', '-B -X utf8 desktop_main.py --'+Kind+' "'+ExpandConstant('{src}\.')+'"',
       Base, SW_HIDE, ewWaitUntilTerminated, ExitCode)) or (ExitCode <> 0) then
    SuppressibleMsgBox(Title+'失败，请检查文件和磁盘空间。原文件已保留。', mbError, MB_OK, IDOK);
end;

procedure CurStepChanged(Step: TSetupStep);
begin
  if Step = ssPostInstall then begin
    if WizardIsTaskSelected('reuse') and HasModel then Migrate('model','校验并关联本地模型');
    if WizardIsTaskSelected('archive') and HasArchive then Migrate('archive','复制便携版档案');
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Base: String;
begin
  if (Step <> usPostUninstall) or UninstallSilent then Exit;
  Base := ExpandConstant('{localappdata}\{#Profile}\');
  if DirExists(Base+'data') and (MsgBox('是否永久删除安装版的档案、聊天记录和 API 配置？选择「否」保留。', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then begin
    DeleteFile(Base+'data\lab.sqlite3');
    DeleteFile(Base+'data\lab.sqlite3-wal');
    DeleteFile(Base+'data\lab.sqlite3-shm');
    DeleteFile(Base+'data\lab.sqlite3-journal');
    DeleteFile(Base+'data\lab.sqlite3.device.json');
    RemoveDir(Base+'data');
  end;
  if DirExists(Base+'runtime') and (MsgBox('是否删除安装版下载的模型和推理组件？选择「否」保留。便携版的原模型不受影响。', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then begin
    DeleteFile(Base+'runtime\portable.json');
    DeleteFile(Base+'runtime\qwen3.gguf');
    DelTree(Base+'runtime\llama',True,True,True);
    DelTree(Base+'runtime\vulkan',True,True,True);
    RemoveDir(Base+'runtime');
  end;
  RemoveDir(Base);
end;
