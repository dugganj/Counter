; SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
; SPDX-License-Identifier: Apache-2.0
; Counter's installer (step 10). Built by Build.bat with Inno Setup 6, which passes:
;   AppVersion   the version, from main.py's VERSION
;   AppDir       the program folder PyInstaller built (dist\Counter)
;   OutputDir    where the installer goes
;   LicencePage  the licence page BuildApp.py wrote
;   SignedUninstallerDir  only for a signed installer: where the signed uninstaller is
; Install from the command line, as the install test does:
;   Counter-Setup-<version>.exe /VERYSILENT /SUPPRESSMSGBOXES /DIR="<folder>" [/INSTALLTO=usb] [/TASKS="desktopicon,startmenu"]

#ifndef AppVersion
  #error Build with Build.bat, which passes AppVersion
#endif

; The install test (TestInstaller.py) builds with TestInstall defined: another AppId and name, so it never touches a real install's Installed apps entry or shortcuts (S10.26).
#ifdef TestInstall
  #define AppGuid "{{2E8F3B61-7C1D-4E0A-9B5F-3A6D2C9E8F14}"
  #define AppName "Counter Install Test"
#else
  #define AppGuid "{{6C403DAF-DDED-42EC-B29B-A9C36C56C4F2}"
  #define AppName "Counter"
#endif
#define DataFolder "Counter"
#define AppPublisher "SAV Innovations, Inc."
#define AppUserModelId "SAVInnovations.Counter"
#define RunningMutex "SAVInnovations.Counter.Running"
; #54 (10.0.2): Counter no longer carries Microsoft's WebView2 installer; when WebView2 is missing, Setup opens Microsoft's download page.
#define WebView2Page "https://developer.microsoft.com/microsoft-edge/webview2/#download"
#define UsbMarker "Counter-USB.txt"

[Setup]
AppId={#AppGuid}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppCopyright=Copyright (c) 2026 {#AppPublisher}
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} installer
; S10.5: per user, never elevated. {autopf} is then %LOCALAPPDATA%\Programs (S10.7).
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DefaultGroupName={#AppName}
UsePreviousAppDir=yes
; Inno Setup's default hides the folder page when Counter is already installed. The USB choice needs it: without it, the folder could be blank or a drive nobody chose.
DisableDirPage=no
UsePreviousTasks=yes
DirExistsWarning=no
; S10.16: a USB install writes nothing to the computer: no uninstaller and no Installed apps entry.
Uninstallable=not IsUsbInstall
CreateUninstallRegKey=not IsUsbInstall
UninstallDisplayName={#AppName}
; Also signs the temporary copy of itself that Setup runs, which Smart App Control could otherwise block.
#ifdef SignedUninstallerDir
SignedUninstaller=yes
SignedUninstallerDir={#SignedUninstallerDir}
#endif
UninstallDisplayIcon={app}\Counter.exe
; S10.9: a running Counter may have unsaved counts. Setup asks for it to be closed and never closes it.
; The second name is 1.0.0's, so an update still notices a 1.0.0 that is running.
AppMutex={#RunningMutex},TetraSoft.Counter.Running
CloseApplications=no
RestartApplications=no
LicenseFile={#LicencePage}
SetupIconFile=Counter.ico
WizardStyle=modern
OutputDir={#OutputDir}
OutputBaseFilename=Counter-Setup-{#AppVersion}
#ifdef TestInstall
Compression=zip/1
#else
Compression=lzma2
SolidCompression=yes
#endif
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[CustomMessages]
KindCaption=Where to install
KindDescription=Install Counter on this computer, or on a USB drive to carry from one computer to another.
KindPrompt=Where do you want to install Counter?
KindComputer=On this computer, for you
KindUsb=On a USB drive, to run Counter from the drive on any computer
NotRemovable=%1 isn't on a USB drive.%n%nA USB install keeps everything in its folder and writes nothing to the computer it's on. Install there anyway?
NoUsbDrive=No USB drive was found. Plug one in, then choose its drive and a folder on the next page.
OlderVersion=Counter %1 is already in %2, which is newer than the Counter %3 you're installing.%n%nInstall the older version over it? Your settings, profiles and data files aren't changed either way.
OlderStopped=Setup stopped: a newer Counter is already installed in this folder.
WebView2Offer=This computer doesn't have Microsoft Edge WebView2.%n%nWebView2 is a free part of Windows, made by Microsoft, that Counter uses to draw its window. Counter won't start without it.%n%nOpen Microsoft's WebView2 page in your browser to install it? On that page, under Evergreen Bootstrapper, choose Download, then run the file it downloads. It installs for you only and doesn't need an administrator.
WebView2Waiting=Install WebView2 from Microsoft's page, then choose Retry and Setup carries on.%n%nWith no internet connection on this computer, get Microsoft's Evergreen Standalone Installer on another computer, as the install instructions explain.%n%nCancel goes on without it.
WebView2NoBrowser=Setup couldn't open your browser. To install WebView2, go to this page in a browser:%n%n%1
WebView2Without=Counter won't start without WebView2. When Counter starts it offers Microsoft's WebView2 page again.%n%nInstall Counter anyway?
WebView2Stopped=Setup stopped, because Counter needs WebView2. Install it from Microsoft's WebView2 page, then run Setup again.
DesktopIcon=Create a &desktop shortcut
StartMenuIcon=Create a &Start menu entry
ShortcutsGroup=Shortcuts:
ShowPinning=Show me how to pin Counter to the taskbar
OpenFolder=Open Counter's folder, which holds a Counter shortcut you can pin to the taskbar
StartCounter=Start Counter
UsbFinished=Counter is installed on the drive, in %1.%n%nTo run it, on this or any other computer, open that folder and double-click Counter.exe. Counter's settings, profiles and journal stay in its CounterData folder on the drive.%n%nTo update it, run a newer installer and choose the same folder. To remove it, delete the folder, after copying anything in CounterData you want to keep.
UnsavedJournal=Counter's recovery journal holds counts that were never saved to a file:%n%n%1%n%nUninstalling doesn't delete them: if you install Counter again, it offers to recover them. To save them to a file now, choose No, start Counter, and save.%n%nUninstall anyway?
KeptFiles=Counter has been removed. Your work wasn't touched:%n%n- your settings, profiles, journal and log are still in %1%n- your data files are wherever you saved them%n%nIf you install Counter again, it uses them as before.

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; GroupDescription: "{cm:ShortcutsGroup}"; Check: not IsUsbInstall
Name: "startmenu"; Description: "{cm:StartMenuIcon}"; GroupDescription: "{cm:ShortcutsGroup}"; Check: not IsUsbInstall

[InstallDelete]
; An update replaces the program, so files of the older version can't be left behind. Nothing of the user's is in the program folder.
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\{#UsbMarker}"; Check: not IsUsbInstall
; A shortcut unticked in an update goes.
Type: files; Name: "{autodesktop}\{#AppName}.lnk"; Tasks: not desktopicon; Check: not IsUsbInstall
Type: files; Name: "{autoprograms}\{#AppName}.lnk"; Tasks: not startmenu; Check: not IsUsbInstall

[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#UsbMarker}"; DestDir: "{app}"; Flags: ignoreversion; Check: IsUsbInstall

[Icons]
; S10.14: every shortcut carries the window's app ID, so a pinned Counter and a running one are one taskbar button.
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\Counter.exe"; AppUserModelID: "{#AppUserModelId}"; Tasks: startmenu; Check: not IsUsbInstall
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Counter.exe"; AppUserModelID: "{#AppUserModelId}"; Tasks: desktopicon; Check: not IsUsbInstall
; S10.13: the install folder always holds a shortcut that can be pinned.
Name: "{app}\{#AppName}"; Filename: "{app}\Counter.exe"; AppUserModelID: "{#AppUserModelId}"; Check: not IsUsbInstall

[Run]
Filename: "{app}\Pinning.html"; Description: "{cm:ShowPinning}"; Flags: postinstall shellexec nowait skipifsilent; Check: not IsUsbInstall
Filename: "{app}"; Description: "{cm:OpenFolder}"; Flags: postinstall shellexec nowait skipifsilent; Check: NoShortcutChosen
Filename: "{app}\Counter.exe"; Description: "{cm:StartCounter}"; Flags: postinstall nowait skipifsilent unchecked

[Code]
const
  DRIVE_REMOVABLE = 2;
  MIN_WEBVIEW2 = '86.0.622.0';
  CHANGE_OPS = 'count,undo,redo,clear,finish,field,fileValue,target,columns,handEdit,cleanUp,outside';

var
  KindPage: TInputOptionWizardPage;
  ComputerDir: String;
  ShownUsb: Boolean;

function GetDriveType(lpRootPathName: String): Cardinal;
  external 'GetDriveTypeW@kernel32.dll stdcall';

function IsUsbInstall: Boolean;
begin
  if KindPage = nil then
    Result := CompareText(ExpandConstant('{param:INSTALLTO|computer}'), 'usb') = 0
  else
    Result := KindPage.Values[1];
end;

function NoShortcutChosen: Boolean;
begin
  Result := (not IsUsbInstall) and (not WizardIsTaskSelected('desktopicon')) and (not WizardIsTaskSelected('startmenu'));
end;

function VersionPart(var Text: String): Integer;
var
  Dot: Integer;
begin
  Dot := Pos('.', Text);
  if Dot = 0 then
  begin
    Result := StrToIntDef(Text, 0);
    Text := '';
  end
  else
  begin
    Result := StrToIntDef(Copy(Text, 1, Dot - 1), 0);
    Delete(Text, 1, Dot);
  end;
end;

function CompareVersions(A, B: String): Integer;
var
  I, X, Y: Integer;
begin
  Result := 0;
  for I := 1 to 4 do
  begin
    X := VersionPart(A);
    Y := VersionPart(B);
    if X <> Y then
    begin
      if X > Y then
        Result := 1
      else
        Result := -1;
      Exit;
    end;
  end;
end;

{ S10.3: the same check as Counter's (WebView2.py): a version of at least 86.0.622.0 in EdgeUpdate's keys, per user or per machine. }
function HasWebView2Key(Key: String): Boolean;
var
  Version: String;
begin
  Result := False;
  if RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + Key, 'pv', Version) and (CompareVersions(Version, MIN_WEBVIEW2) >= 0) then
    Result := True
  else if RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\' + Key, 'pv', Version) and (CompareVersions(Version, MIN_WEBVIEW2) >= 0) then
    Result := True
  else if RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + Key, 'pv', Version) and (CompareVersions(Version, MIN_WEBVIEW2) >= 0) then
    Result := True;
end;

function WebView2Installed: Boolean;
begin
  Result := HasWebView2Key('{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') or HasWebView2Key('{2CD8A007-E189-409D-A2C8-9AF4EF3C72AA}')
    or HasWebView2Key('{0D50BFEC-CD6A-4F9A-964C-C7416E3ACB10}') or HasWebView2Key('{65C35B14-6C1D-4122-AC46-7148CC9D6497}');
end;

function FirstUsbDir: String;
var
  Letter: Integer;
begin
  Result := '';
  for Letter := Ord('D') to Ord('Z') do
    if GetDriveType(Chr(Letter) + ':\') = DRIVE_REMOVABLE then
    begin
      Result := Chr(Letter) + ':\Counter';
      Exit;
    end;
end;

procedure InitializeWizard;
begin
  KindPage := CreateInputOptionPage(wpLicense, CustomMessage('KindCaption'), CustomMessage('KindDescription'), CustomMessage('KindPrompt'), True, False);
  KindPage.Add(CustomMessage('KindComputer'));
  KindPage.Add(CustomMessage('KindUsb'));
  KindPage.Values[0] := CompareText(ExpandConstant('{param:INSTALLTO|computer}'), 'usb') <> 0;
  KindPage.Values[1] := not KindPage.Values[0];
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Drive: String;
begin
  Result := True;
  { A silent install takes the folder it is given (/DIR) and asks nothing. }
  if WizardSilent then
    Exit;
  if CurPageID = KindPage.ID then
  begin
    if IsUsbInstall and not ShownUsb then
    begin
      ComputerDir := WizardForm.DirEdit.Text;
      WizardForm.DirEdit.Text := FirstUsbDir;
      if WizardForm.DirEdit.Text = '' then
        MsgBox(CustomMessage('NoUsbDrive'), mbInformation, MB_OK);
      ShownUsb := True;
    end
    else if not IsUsbInstall and ShownUsb then
    begin
      WizardForm.DirEdit.Text := ComputerDir;
      ShownUsb := False;
    end;
  end
  else if (CurPageID = wpSelectDir) and IsUsbInstall then
  begin
    Drive := ExtractFileDrive(WizardDirValue);
    if GetDriveType(AddBackslash(Drive)) <> DRIVE_REMOVABLE then
      Result := MsgBox(FmtMessage(CustomMessage('NotRemovable'), [WizardDirValue]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
  end;
end;

function OfferWebView2: String;
var
  Code: Integer;
begin
  Result := '';
  if WizardSilent then
  begin
    Log('WebView2 is missing; a silent install carries on, and Counter offers WebView2 when it starts');
    Exit;
  end;
  if MsgBox(CustomMessage('WebView2Offer'), mbConfirmation, MB_YESNO) = IDYES then
  begin
    { The browser opens Microsoft's page only because the user said yes. }
    if not ShellExec('open', '{#WebView2Page}', '', '', SW_SHOWNORMAL, ewNoWait, Code) then
      MsgBox(FmtMessage(CustomMessage('WebView2NoBrowser'), ['{#WebView2Page}']), mbError, MB_OK)
    else
      while MsgBox(CustomMessage('WebView2Waiting'), mbInformation, MB_RETRYCANCEL) = IDRETRY do
        if WebView2Installed then
        begin
          Log('WebView2 was installed from Microsoft''s page');
          Exit;
        end;
  end;
  if MsgBox(CustomMessage('WebView2Without'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDNO then
    Result := CustomMessage('WebView2Stopped');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Installed: String;
begin
  Result := '';
  { S10.9: installing an older version over a newer one warns first. }
  if GetVersionNumbersString(AddBackslash(WizardDirValue) + 'Counter.exe', Installed) and (CompareVersions(Installed, '{#AppVersion}') > 0) then
    if SuppressibleMsgBox(FmtMessage(CustomMessage('OlderVersion'), [Installed, WizardDirValue, '{#AppVersion}']), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) <> IDYES then
    begin
      Result := CustomMessage('OlderStopped');
      Exit;
    end;
  { S10.3: a USB install writes nothing to this computer, so WebView2 is offered by Counter on the computer it runs on (S10.21). }
  if IsUsbInstall or WebView2Installed then
    Exit;
  Result := OfferWebView2;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and IsUsbInstall then
    WizardForm.FinishedLabel.Caption := FmtMessage(CustomMessage('UsbFinished'), [WizardDirValue]);
end;

{ S10.10: the uninstaller removes the program only. It warns when the journal holds counts never saved to a file. }
function JournalHasChanges(Path: String): Boolean;
var
  Text: AnsiString;
  Ops: TStringList;
  I: Integer;
begin
  Result := False;
  if not LoadStringFromFile(Path, Text) then
    Exit;
  Ops := TStringList.Create;
  try
    Ops.CommaText := CHANGE_OPS;
    for I := 0 to Ops.Count - 1 do
      if Pos('"op": "' + Ops[I] + '"', Text) > 0 then
      begin
        Result := True;
        Exit;
      end;
  finally
    Ops.Free;
  end;
end;

function InitializeUninstall: Boolean;
var
  Journal: String;
begin
  Result := True;
  Journal := ExpandConstant('{userappdata}\{#DataFolder}\journal.jsonl');
  if JournalHasChanges(Journal) then
    Result := SuppressibleMsgBox(FmtMessage(CustomMessage('UnsavedJournal'), [Journal]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDYES) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    SuppressibleMsgBox(FmtMessage(CustomMessage('KeptFiles'), [ExpandConstant('{userappdata}\{#DataFolder}')]), mbInformation, MB_OK, IDOK);
end;
