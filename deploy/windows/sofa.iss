; Sofa for Windows: the installer (Inno Setup 6). Built on GitHub's Windows machines by .github/workflows/windows.yml:
;
;     python tools\windows-build.py                         (build\windows\Sofa: Sofa's code, vendor\python, vendor\ffmpeg;
;                                                           build\windows\LICENSE.txt: the licence as the wizard shows it)
;     iscc /DAppVersion=1.5.9 deploy\windows\sofa.iss       (build\windows\sofa-1.5.9-windows-x64-setup.exe)
;
; Sofa is installed for the person installing it, with no administrator needed, in %LOCALAPPDATA%\Programs\Sofa:
; Sofa updates its own code in place (Server -> Updates, sofa/updater.py), so its folder has to be theirs. Two things
; are Windows' own settings and need an administrator's yes, asked once, together: the firewall rules (explained on
; their own page) and, when ticked, long paths. Signing: deploy/windows/README.md.
;
; Silent installs (an IT person, the workflow's own check): /VERYSILENT /SUPPRESSMSGBOXES, and
;     /LIBRARY="D:\Media"    where the library goes on a first install (default: %USERPROFILE%\Entertainment)
;     /NOFIREWALL            leave Windows Firewall as it is
;     /TASKS="startup,longpaths"   what to tick (startup is ticked by default)

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define Stage "..\..\build\windows\Sofa"
#define Python "{app}\vendor\python"
#define Tray "{app}\deploy\windows\sofa-tray.pyw"
#define RuleName "Sofa"

[Setup]
AppId={{61DF8341-AA47-4BAA-8C9B-F30F17A92050}
AppName=Sofa
AppVersion={#AppVersion}
AppVerName=Sofa {#AppVersion}
AppPublisher=EdgeVenture
AppPublisherURL=https://edgeventure.uk
AppSupportURL=https://github.com/krintoxi/sofa/issues
AppUpdatesURL=https://github.com/krintoxi/sofa/releases
AppCopyright=Copyright (c) 2026 EdgeVenture
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Sofa
VersionInfoDescription=Sofa, a home media server: setup
DefaultDirName={autopf}\Sofa
DisableDirPage=auto
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Windows 10 1809: Windows' own Bonjour (DNS-SD) and what Python 3.14 needs
MinVersion=10.0.17763
; dynamic: dark when Windows' apps are dark (Inno Setup 6.6 or newer)
WizardStyle=modern dynamic
SetupIconFile=sofa.ico
UninstallDisplayIcon={app}\deploy\windows\sofa.ico
UninstallDisplayName=Sofa
LicenseFile=..\..\build\windows\LICENSE.txt
WizardImageFile=wizard-100.bmp,wizard-200.bmp
WizardSmallImageFile=wizard-small-100.bmp,wizard-small-200.bmp
; (the same ones on dark pages, or Inno Setup shows its own box there)
WizardImageFileDynamicDark=wizard-100.bmp,wizard-200.bmp
WizardSmallImageFileDynamicDark=wizard-small-100.bmp,wizard-small-200.bmp
OutputDir=..\..\build\windows
OutputBaseFilename=sofa-{#AppVersion}-windows-x64-setup
Compression=lzma2/max
SolidCompression=yes
; Sofa is stopped by its own app before files change (PrepareToInstall), not by Windows' Restart Manager.
CloseApplications=no
RestartApplications=no
ShowLanguageDialog=no
#ifdef Sign
; iscc /DSign /Ssofa="signtool.exe sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 /f sofa.pfx /p ... $f"
SignTool=sofa
SignedUninstaller=yes
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
FinishedLabel=Sofa is installed. Its icon is by the clock, at first behind the ^ arrow there: drag it out to keep it in view.%n%nClick the icon to open Sofa. Right-click it for the address for phones and TVs, the Inbox folder and the rest.

[Tasks]
Name: "startup"; Description: "Start Sofa when I sign in to Windows (it waits by the clock)"
Name: "desktopicon"; Description: "A Sofa icon on the desktop"; Flags: unchecked
Name: "longpaths"; Description: "Allow file paths longer than 260 characters (for all of Windows, which asks for permission)"; Flags: unchecked

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\build\windows\installed-commit"; DestDir: "{app}\data"; Flags: ignoreversion uninsneveruninstall

[Icons]
Name: "{autoprograms}\Sofa"; Filename: "{#Python}\pythonw.exe"; Parameters: """{#Tray}"""; WorkingDir: "{app}"; IconFilename: "{app}\deploy\windows\sofa.ico"; Comment: "Your home media server"; AppUserModelID: "EdgeVenture.Sofa"
Name: "{autodesktop}\Sofa"; Filename: "{#Python}\pythonw.exe"; Parameters: """{#Tray}"""; WorkingDir: "{app}"; IconFilename: "{app}\deploy\windows\sofa.ico"; Comment: "Your home media server"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Sofa"; ValueData: """{#Python}\pythonw.exe"" ""{#Tray}"" --background"; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{#Python}\pythonw.exe"; Parameters: """{#Tray}"" --first-run"; WorkingDir: "{app}"; Description: "Start Sofa now (it opens in your browser after a few seconds)"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{#Python}\pythonw.exe"; Parameters: """{#Tray}"" --quit"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "QuitSofa"

[UninstallDelete]
; What an update may have added since (sofa/updater.py swaps these folders whole); data\ is asked about separately.
Type: filesandordirs; Name: "{app}\sofa"
Type: filesandordirs; Name: "{app}\client"
Type: filesandordirs; Name: "{app}\deploy"
Type: filesandordirs; Name: "{app}\tools"
Type: filesandordirs; Name: "{app}\docs"
Type: filesandordirs; Name: "{app}\integrations"
Type: filesandordirs; Name: "{app}\roku"
Type: filesandordirs; Name: "{app}\vendor"
Type: filesandordirs; Name: "{app}\.sofa-old"
Type: filesandordirs; Name: "{app}\.sofa-new"
Type: filesandordirs; Name: "{app}\.sofa-old-done"
Type: filesandordirs; Name: "{app}\.sofa-undone"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{app}\sofa.py"
Type: files; Name: "{app}\README.md"
Type: files; Name: "{app}\LICENSE"
Type: files; Name: "{app}\NOTICE"
Type: files; Name: "{app}\TRADEMARKS.md"
Type: files; Name: "{app}\.gitignore"

[Code]
var
  LibraryPage: TInputDirWizardPage;
  FirewallPage: TInputOptionWizardPage;
  WasRunning: Boolean;

function HasSwitch(Name: String): Boolean;
var
  i: Integer;
begin
  Result := False;
  for i := 1 to ParamCount do
    if CompareText(ParamStr(i), Name) = 0 then
      Result := True;
end;

function FirstInstall: Boolean;
begin
  Result := not FileExists(ExpandConstant('{app}\data\config.json'));
end;

function LibraryDir(Param: String): String;
begin
  if not FirstInstall then
    Result := ''
  else if WizardSilent then
  begin
    Result := ExpandConstant('{param:LIBRARY|}');
    if Result = '' then
      Result := ExpandConstant('{%USERPROFILE}\Entertainment');
  end
  else
    Result := LibraryPage.Values[0];
end;

function WantFirewall: Boolean;
begin
  if WizardSilent then
    Result := not HasSwitch('/NOFIREWALL')
  else
    Result := FirewallPage.Values[0];
end;

procedure InitializeWizard;
begin
  LibraryPage := CreateInputDirPage(wpSelectDir,
    'Your library',
    'Where should Sofa keep your shows, movies and music?',
    'Sofa makes these folders here: Shows, Movies, Music, Music Videos and an Inbox. Drop new things in the Inbox ' +
    'and Sofa names them and files them away. Your media stays there.' + #13#10#13#10 +
    'A big drive is a good place (D:\Media, say). Folders on other drives can be added later on Sofa''s Server ' +
    'page, under Storage.',
    False, '');
  LibraryPage.Add('Folder for your library:');
  LibraryPage.Values[0] := ExpandConstant('{%USERPROFILE}\Entertainment');

  FirewallPage := CreateInputOptionPage(LibraryPage.ID,
    'TVs and phones at home',
    'Should they be able to reach Sofa through Windows Firewall?',
    'Your TVs, phones and tablets open Sofa over your home network. Windows Firewall keeps them out until you ' +
    'allow it.' + #13#10#13#10 +
    'Ticked, Windows asks once whether "Network Command Shell" may make changes: that''s its own firewall tool, ' +
    'adding this for Sofa. Private (home) networks are let in. Public ones, such as a cafe''s Wi-Fi, never ' +
    'are.' + #13#10#13#10 +
    'Windows 11 starts every new network as Public. If yours is, Sofa''s icon says so and opens the setting ' +
    '(Settings, Network && internet, your network: Private).' + #13#10#13#10 +
    'Not ticked, only this computer can open Sofa, until you allow it when Windows asks about Python.',
    False, False);
  FirewallPage.Add('Allow Sofa on private (home) networks');
  FirewallPage.Values[0] := True;
end;

function CanMakeFolders(Dir: String): Boolean;
var
  probe: String;
begin
  // In Dir, or in the nearest folder above it that's there: a folder made and taken away again, so nothing is left
  // when another place is chosen after all.
  Result := False;
  Dir := RemoveBackslashUnlessRoot(Dir);
  while not DirExists(Dir) do
  begin
    if (Dir = '') or FileExists(Dir) or (ExtractFileDir(Dir) = Dir) then
      Exit;
    Dir := ExtractFileDir(Dir);
  end;
  probe := AddBackslash(Dir) + '.sofa-setup-check';
  RemoveDir(probe);
  Result := CreateDir(probe);
  RemoveDir(probe);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = LibraryPage.ID) and not WizardSilent and not CanMakeFolders(LibraryPage.Values[0]) then
  begin
    MsgBox('Sofa can''t make its folders in ' + LibraryPage.Values[0] + '.' + #13#10#13#10 +
           'Windows may not let you write there, or the drive may be full or gone. Choose another folder.',
           mbError, MB_OK);
    Result := False;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = LibraryPage.ID) and not FirstInstall;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo,
  MemoGroupInfo, MemoTasksInfo: String): String;
begin
  // What the wizard's own pages asked, with Inno Setup's: where Sofa goes, the library, the firewall, the boxes.
  Result := MemoDirInfo + NewLine + NewLine;
  if LibraryDir('') <> '' then
    Result := Result + 'Your library:' + NewLine + Space + LibraryDir('') + NewLine + Space +
              '(Shows, Movies, Music, Music Videos, Inbox)' + NewLine + NewLine;
  Result := Result + 'TVs and phones at home:' + NewLine + Space;
  if WantFirewall then
    Result := Result + 'allowed through Windows Firewall on private networks, never public ones (Windows asks)'
  else
    Result := Result + 'Windows Firewall left as it is';
  if MemoTasksInfo <> '' then
    Result := Result + NewLine + NewLine + MemoTasksInfo;
end;

function TrayCommand(Args: String; Wait: Boolean): Integer;
var
  rc: Integer;
  how: TExecWait;
begin
  Result := -1;
  if Wait then how := ewWaitUntilTerminated else how := ewNoWait;
  if FileExists(ExpandConstant('{#Python}\pythonw.exe')) and FileExists(ExpandConstant('{#Tray}')) then
    if Exec(ExpandConstant('{#Python}\pythonw.exe'), '"' + ExpandConstant('{#Tray}') + '" ' + Args,
            ExpandConstant('{app}'), SW_HIDE, how, rc) then
      Result := rc;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  // An update over a running Sofa: its app stops it (cleanly) and leaves, so its files can be replaced.
  WasRunning := TrayCommand('--status', True) = 0;
  TrayCommand('--quit', True);
  Result := '';
end;

function FirewallRuleExists: Boolean;
var
  rc: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall show rule name="{#RuleName}"', '',
                 SW_HIDE, ewWaitUntilTerminated, rc) and (rc = 0);
end;

function RunElevated(Exe, Params: String): Boolean;
var
  rc: Integer;
begin
  // One "Do you want to allow..." from Windows for everything that needs an administrator.
  Result := ShellExec('runas', Exe, Params, '', SW_HIDE, ewWaitUntilTerminated, rc) and (rc = 0);
  Log('Elevated: ' + Exe + ' ' + Params + ' -> ' + IntToStr(rc));
end;

function FirewallScript(Py: String): String;
begin
  // For netsh -f. Every inbound rule for Sofa's Python goes first: the two below from an earlier install, and the
  // "python.exe" ones Windows makes itself when its own question about Python is answered (a Cancel there blocks,
  // and a block wins over an allow). Then: private (home) networks may reach Sofa; public ones may not, and say so
  // to Windows, so it doesn't ask about Python on a cafe's Wi-Fi, or on a home network Windows has as Public (Sofa's
  // icon says that one and opens the setting).
  Result := 'advfirewall firewall delete rule name=all dir=in program="' + Py + '"' + #13#10 +
            'advfirewall firewall add rule name="{#RuleName}" dir=in action=allow enable=yes profile=private ' +
            'program="' + Py + '" description="Sofa, the home media server: TVs, phones and the Sofa apps at home ' +
            'reach it (added by Sofa''s installer)"' + #13#10 +
            'advfirewall firewall add rule name="{#RuleName}" dir=in action=block enable=yes profile=public ' +
            'program="' + Py + '" description="Sofa stays closed on public networks, a cafe''s Wi-Fi say ' +
            '(added by Sofa''s installer)"' + #13#10;
end;

function SofaFirewallRules: Boolean;
var
  rc: Integer;
begin
  // Any inbound rule for Sofa's Python, Sofa's own or Windows' (read without an administrator).
  Result := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
                 '-NoProfile -NonInteractive -Command "if (Get-NetFirewallApplicationFilter -Program ''' +
                 ExpandConstant('{#Python}\python.exe') + ''' -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"',
                 '', SW_HIDE, ewWaitUntilTerminated, rc) and (rc = 0);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  py, script, netsh, longpaths, library: String;
begin
  if CurStep = ssPostInstall then
  begin
    library := LibraryDir('');
    if library <> '' then                            // a first install: the library's folders where they were asked for
    begin
      TrayCommand('--set-library "' + AddBackslash(library) + '."', True);            // (no \" at the end of D:\)
      if not DirExists(AddBackslash(library) + 'Inbox') and not WizardSilent then
        MsgBox('Sofa couldn''t make its folders in ' + library + ', so your library is in ' +
               ExpandConstant('{%USERPROFILE}\Entertainment') + ' for now.' + #13#10#13#10 +
               'Folders on other drives can be added on Sofa''s Server page, under Storage.', mbError, MB_OK);
    end;
    if not WizardIsTaskSelected('startup') then
      RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Sofa');
    py := ExpandConstant('{#Python}\python.exe');
    script := ExpandConstant('{tmp}\sofa-firewall.txt');
    netsh := ExpandConstant('{sys}\netsh.exe');
    longpaths := 'reg add "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled /t REG_DWORD /d 1 /f';
    if WantFirewall then
      SaveStringToFile(script, FirewallScript(py), False);
    // Windows names what asks: "Network Command Shell" for the firewall alone (the usual case), "Windows Command
    // Processor" when long paths are ticked too (both in one question).
    if WantFirewall and WizardIsTaskSelected('longpaths') then
      RunElevated(ExpandConstant('{cmd}'), '/s /c ""' + netsh + '" -f "' + script + '" & ' + longpaths + '"')
    else if WantFirewall then
      RunElevated(netsh, '-f "' + script + '"')
    else if WizardIsTaskSelected('longpaths') then
      RunElevated(ExpandConstant('{cmd}'), '/s /c "' + longpaths + '"');
    if WantFirewall and not FirewallRuleExists and not WizardSilent then
      MsgBox('Windows Firewall wasn''t changed, so only this computer can open Sofa for now.' + #13#10#13#10 +
             'To let TVs and phones in, run this installer again and answer Yes when Windows asks about "Network ' +
             'Command Shell", or allow Python if Windows asks about it.', mbInformation, MB_OK);
    if WizardSilent and WasRunning then
      TrayCommand('--background', False);          // an update done quietly: Sofa back as it was
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  rc: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Sofa');     // (also when the menu set it)
    // Sofa's two rules and any Windows made for its Python, in one "Network Command Shell" question.
    if FirewallRuleExists or SofaFirewallRules then
      ShellExec('runas', ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall delete rule name=all dir=in program="' +
                ExpandConstant('{#Python}\python.exe') + '"', '', SW_HIDE, ewWaitUntilTerminated, rc);
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    if DirExists(ExpandConstant('{app}\data')) and not UninstallSilent then
      if MsgBox('Also delete Sofa''s own data on this computer: accounts, watch history, settings, artwork and ' +
                'backups (' + ExpandConstant('{app}\data') + ')?' + #13#10#13#10 +
                'Your shows, movies and music are not touched either way. Keep it to pick up where you left off ' +
                'if you install Sofa again.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(ExpandConstant('{app}\data'), True, True, True);
    RemoveDir(ExpandConstant('{app}'));
  end;
end;
