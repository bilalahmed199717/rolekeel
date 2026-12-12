; Rolekeel installer (Inno Setup 6 or newer, https://jrsoftware.org). Built by scripts/build_desktop.py.
; Installs for the current user only, without administrator rights. Your data is never part of the installation:
; neither an update nor removal touches the data folder or the settings that name it.
#ifndef AppVersion
  #define AppVersion "0.0"
#endif
#ifdef TestBuild
  #define AppName "Rolekeel Test"
  #define AppGuid "{{6C2B1A0E-55D3-4C8C-9E0B-7E57B0000001}"
#else
  #define AppName "Rolekeel"
  #define AppGuid "{{9B7B2B52-3C1E-4E4B-9C55-2F3E0C6B7D41}"
#endif

; the identifier as the registry keys use it (AppGuid above doubles the opening brace for the [Setup] section)
#ifdef TestBuild
  #define AppGuidRaw "{6C2B1A0E-55D3-4C8C-9E0B-7E57B0000001}"
#else
  #define AppGuidRaw "{9B7B2B52-3C1E-4E4B-9C55-2F3E0C6B7D41}"
#endif

#ifndef MutexName
  #define MutexName "Rolekeel.Desktop"
#endif

[Setup]
AppId={#AppGuid}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Bilal Ahmed Khanzada
AppPublisherURL=https://github.com/bilalahmed199717/rolekeel
DefaultDirName={autopf}\{#AppName}
DisableDirPage=no
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; the DRAFT Rolekeel Community Licence 0.4-draft (one text), marked not legally reviewed and not in force:
; not for publication in this state
LicenseFile={#Source}\licences\Rolekeel.txt
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\Rolekeel.exe
SetupIconFile={#Source}\rolekeel.ico
AppMutex={#MutexName}
OutputDir={#Output}
OutputBaseFilename=Rolekeel-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"

[InstallDelete]
; files of the version being replaced
Type: filesandordirs; Name: "{app}\_internal"
; an earlier installation made by the script-based package: only when its marker file is there
Type: filesandordirs; Name: "{app}\runtime"; Check: OldScriptInstall
; its shortcuts point into the runtime folder removed here; they are made again below (the desktop one if chosen), so
; that there is exactly one of each. The names are the ones the old package used, which is the app's own name.
Type: files; Name: "{userprograms}\{#AppName}.lnk"; Check: OldScriptInstall
Type: files; Name: "{userdesktop}\{#AppName}.lnk"; Check: OldScriptInstall
Type: files; Name: "{app}\setup_rolekeel.py"; Check: OldScriptInstall
Type: files; Name: "{app}\Uninstall Rolekeel.cmd"; Check: OldScriptInstall
Type: files; Name: "{app}\READ ME FIRST.txt"; Check: OldScriptInstall
Type: files; Name: "{app}\rolekeel-install.txt"; Check: OldScriptInstall

[Messages]
ConfirmUninstall=Remove %1 from this computer?%n%nYour data folder and your settings are kept.%n%nOne more thing is removed with it: the saved copy of the previous program version that Rolekeel keeps so that you can go back after an upgrade. If there is one, you are asked next whether to keep it.

[Files]
; the helper that saves the program about to be replaced; used by the installer only, never installed
Source: "keep-previous-program.ps1"; DestDir: "{tmp}"; Flags: dontcopy
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\Rolekeel.exe"; AppUserModelID: "Rolekeel.Desktop"; Comment: "Rolekeel career manager"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\Rolekeel.exe"; AppUserModelID: "Rolekeel.Desktop"; Comment: "Rolekeel career manager"; Tasks: desktopicon

#ifndef TestBuild
[Registry]
; the name and icon Windows shows on Rolekeel's notifications
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\Rolekeel.Desktop"; ValueType: string; ValueName: "DisplayName"; ValueData: "Rolekeel"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\Rolekeel.Desktop"; ValueType: string; ValueName: "IconUri"; ValueData: "{app}\rolekeel.ico"
#endif

[Run]
Filename: "{app}\Rolekeel.exe"; Description: "Start {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; a daily task would otherwise keep pointing at a program that is gone
Filename: "{app}\rolekeel-cli.exe"; Parameters: "schedule remove"; Flags: runhidden; RunOnceId: "schedule"

#ifndef TestBuild
[UninstallDelete]
; the window's own cache; never the data folder
Type: filesandordirs; Name: "{localappdata}\Rolekeel\webview"
#endif

[Code]
var
  DataPage: TInputDirWizardPage;
  EarlierData: String;

function OldScriptInstall: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\rolekeel-install.txt'));
end;

function SettingsFile: String;
begin
  if GetEnv('ROLEKEEL_CONFIG_DIR') <> '' then  { the same override the program honours }
    Result := GetEnv('ROLEKEEL_CONFIG_DIR') + '\settings.json'
  else if GetEnv('ROLEKEEL_SANDBOX') <> '' then  { testers: as the program does in a sandbox }
    Result := GetEnv('ROLEKEEL_SANDBOX') + '\config\settings.json'
  else
    Result := ExpandConstant('{userappdata}\Rolekeel\settings.json');
end;

{ /DATA="D:\folder" chooses the data folder in a silent installation }
function RequestedData: String;
begin
  Result := ExpandConstant('{param:DATA|}');
end;

{ where the copy of the replaced program is kept: per user, outside the data folder and the documents; the program reads the same place }
function PreviousProgramFolder: String;
begin
  if GetEnv('ROLEKEEL_CONFIG_DIR') <> '' then
    Result := GetEnv('ROLEKEEL_CONFIG_DIR') + '\previous-program'
  else if GetEnv('ROLEKEEL_SANDBOX') <> '' then
    Result := GetEnv('ROLEKEEL_SANDBOX') + '\config\previous-program'
  else
    Result := ExpandConstant('{localappdata}\{#AppName}\previous-program');
end;

function InstalledVersion: String;
begin
  Result := '';
  if not RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#AppGuidRaw}_is1', 'DisplayVersion', Result) then
    Result := '';
end;

{ Before anything is replaced: ONE checked copy of the program that is about to be replaced (the 0.1 script package, or an
  installed app of another version), so that Rolekeel can go back. The same version installed again keeps the copy that is there.
  If the copy cannot be made and checked, nothing is replaced unless you say so. The data folder is never part of it. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
  Kind, Version, Old, Args: String;
begin
  Result := '';
  Old := RemoveBackslashUnlessRoot(ExpandConstant('{app}'));
  Version := '';
  if OldScriptInstall then
    Kind := 'script package'
  else if FileExists(Old + '\Rolekeel.exe') then
  begin
    Kind := 'app';
    Version := InstalledVersion;
    if Version = '{#AppVersion}' then
      exit;
  end
  else
    exit;
  ExtractTemporaryFile('keep-previous-program.ps1');
  Args := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + ExpandConstant('{tmp}\keep-previous-program.ps1') +
    '" -App "' + Old + '" -Dest "' + PreviousProgramFolder + '" -Version "' + Version + '" -Kind "' + Kind + '"';
  if (not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Args, '', SW_HIDE, ewWaitUntilTerminated, Code))
    or (Code <> 0) then
    if SuppressibleMsgBox('Rolekeel could not save a checked copy of the program it is about to replace, so going back to the ' +
      'previous version would not be possible afterwards. Your data is not affected.' + #13#10 + #13#10 +
      'Continue anyway?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) <> IDYES then
      Result := 'Nothing was replaced: the copy of the current program could not be saved. Your installation and your data are as they were.';
end;

{ Removal: the copy of the previous program goes too, unless you keep it (a silent removal removes it). Never the data folder. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Folder: String;
begin
  if CurUninstallStep <> usUninstall then
    exit;
  Folder := PreviousProgramFolder;
  if FileExists(Folder + '\previous-program.zip') or FileExists(Folder + '\previous-program.json') then
    if SuppressibleMsgBox('Rolekeel keeps a saved copy of the previous program version, so that you can go back after an upgrade:' + #13#10 +
      Folder + #13#10 + #13#10 + 'Remove it together with Rolekeel? Choose No to keep it. Your data is not touched either way.',
      mbConfirmation, MB_YESNO, IDYES) = IDYES then
    begin
      DeleteFile(Folder + '\previous-program.zip');
      DeleteFile(Folder + '\previous-program.json');
      DeleteFile(Folder + '\previous-program.zip.partial');
      DeleteFile(Folder + '\previous-program.json.partial');
      DeleteFile(Folder + '\previous-program.zip.old');
      DeleteFile(Folder + '\previous-program.json.old');
      RemoveDir(Folder);  { only when empty }
    end;
end;

function WebView2Present: Boolean;
var
  Version: String;
begin
  Result := (RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version)
    or RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version))
    and (Version <> '') and (Version <> '0.0.0.0');
end;

procedure InitializeWizard;
var
  Home: String;
begin
  Home := GetEnv('USERPROFILE') + '\.rolekeel';
  if FileExists(Home + '\workspace.json') then
    EarlierData := Home;
  DataPage := CreateInputDirPage(wpSelectDir, 'Where should your data be kept?',
    'Your profile, CVs, letters, vacancies and application history',
    'This folder is separate from the program. Updating or removing Rolekeel keeps it. ' +
    'You can move it later inside Rolekeel, under Your data.' + #13#10 + #13#10 +
    'Choose an empty or new folder, or a folder that already holds Rolekeel data.', False, 'Rolekeel data');
  DataPage.Add('Data folder:');
  if RequestedData <> '' then
    DataPage.Values[0] := RequestedData
  else if EarlierData <> '' then
    DataPage.Values[0] := EarlierData
  else
    DataPage.Values[0] := ExpandConstant('{userdocs}\Rolekeel data');
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { an installation that already has a chosen folder keeps it; it is changed inside the app }
  Result := (PageID = DataPage.ID) and FileExists(SettingsFile) and (RequestedData = '');
end;

function FolderIsEmpty(Path: String): Boolean;
var
  Found: TFindRec;
begin
  Result := True;
  if FindFirst(Path + '\*', Found) then
  try
    repeat
      if (Found.Name <> '.') and (Found.Name <> '..') then
        Result := False;
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

function DataFolderProblem(Path: String): String;
var
  Folder, Program_: String;
begin
  Result := '';
  Folder := RemoveBackslashUnlessRoot(Path);
  Program_ := RemoveBackslashUnlessRoot(WizardDirValue);
  if (Length(Folder) < 4) or ((Copy(Folder, 2, 2) <> ':\') and (Copy(Folder, 1, 2) <> '\\')) then
    Result := 'Choose a folder with its full path, not a whole drive.'
  else if Pos(Lowercase(Program_) + '\', Lowercase(Folder) + '\') = 1 then
    Result := 'Your data must not be inside the program folder.'
  else if FileExists(Folder) then
    Result := 'That is a file, not a folder.'
  else if DirExists(Folder) and (not FileExists(Folder + '\workspace.json')) and (not FolderIsEmpty(Folder)) then
    Result := 'That folder has other files in it. Choose an empty or new folder.';
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Problem, Target: String;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    Target := WizardDirValue;
    if DirExists(Target) and (not FolderIsEmpty(Target)) and (not FileExists(Target + '\Rolekeel.exe'))
      and (not FileExists(Target + '\rolekeel-install.txt')) then
    begin
      SuppressibleMsgBox('That folder has other files in it. Choose an empty or new folder for the program.',
        mbError, MB_OK, IDOK);
      Result := False;
    end;
  end;
  if CurPageID = DataPage.ID then
  begin
    Problem := DataFolderProblem(DataPage.Values[0]);
    if Problem <> '' then
    begin
      SuppressibleMsgBox(Problem, mbError, MB_OK, IDOK);
      Result := False;
    end
    else if (RequestedData = '') and (EarlierData <> '') and (CompareText(RemoveBackslashUnlessRoot(DataPage.Values[0]), EarlierData) <> 0) then
      Result := SuppressibleMsgBox('Data from an earlier version of Rolekeel is in ' + EarlierData + '.' + #13#10 + #13#10 +
        'It stays there and is not copied. To move it with a preview and a check, keep that folder here and use ' +
        'Your data inside Rolekeel.' + #13#10 + #13#10 + 'Use the other folder anyway?',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Cli: String;
begin
  if CurStep <> ssPostInstall then
    exit;
  Cli := ExpandConstant('{app}\rolekeel-cli.exe');
  if (not FileExists(SettingsFile)) or (RequestedData <> '') then
    if (not Exec(Cli, 'data --use "' + RemoveBackslashUnlessRoot(DataPage.Values[0]) + '"', '', SW_HIDE,
      ewWaitUntilTerminated, Code)) or (Code <> 0) then
      SuppressibleMsgBox('The data folder could not be set up. Rolekeel is installed; choose the folder inside it, ' +
        'under Your data.', mbError, MB_OK, IDOK);
  Exec(Cli, 'schedule refresh', '', SW_HIDE, ewWaitUntilTerminated, Code);
  if not WebView2Present then
    SuppressibleMsgBox('Microsoft Edge WebView2 was not found. Rolekeel will open in a browser window instead. ' +
      'Installing "WebView2 Runtime" from Microsoft gives it its own window.', mbInformation, MB_OK, IDOK);
end;
