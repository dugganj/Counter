# Installing Counter

These instructions are for the person installing Counter. You can install it on a computer, or on a USB drive to carry from one computer to another.

## Before you start

- **Windows 10 or Windows 11.**
- **No admin rights needed.** Counter installs for you only, and never asks for an administrator.
- **The installer:** `Counter-Setup-1.0.2.exe`, or a later version. Nothing else needs installing first: Counter brings its own copy of Python, kept to itself, which doesn't touch any other Python on the computer.

## WebView2

Counter draws its window with **Microsoft Edge WebView2**, a free part of Windows made by Microsoft. Windows 11 has it, and so does nearly every Windows 10 computer.

Counter doesn't include WebView2 or its installer. When it's missing, Counter's installer and Counter itself send you to Microsoft's WebView2 page, <https://developer.microsoft.com/microsoft-edge/webview2/#download>:

- **When the installer finds it missing,** it explains, and offers to open Microsoft's page in your browser. Choose **Yes**. On the page, under **Evergreen Bootstrapper**, choose **Download**, accept Microsoft's terms, and run the file it downloads, `MicrosoftEdgeWebview2Setup.exe`. It needs an internet connection, installs for you only, and doesn't need an administrator. Then choose **Retry** in Counter's installer, and it carries on.
- **If you choose No or Cancel,** the installer asks whether to install Counter anyway. Counter won't start until WebView2 is installed.
- **When Counter finds it missing** as it starts, which can happen when a USB install is used on another computer, Counter shows the same explanation and offers the same page. Install WebView2 from it, then choose **Retry**, and Counter starts.
- **With no internet connection:** on a computer that has one, open the same page and download the **Evergreen Standalone Installer** (x64). Copy it to the computer, run it, then install or start Counter again.

WebView2 includes Microsoft Defender SmartScreen, which sends information to Microsoft as described in Microsoft's Privacy Statement (<https://aka.ms/privacy>). Microsoft's terms for WebView2 are on its download page.

## Privacy

Counter sends nothing anywhere. It doesn't collect or send information about you or your work, checks for no updates, and makes no network connection of its own: your counts, files, settings and profiles stay on your computer or your USB drive.

The one exception is WebView2. When WebView2 is missing and you say **Yes**, Counter or its installer opens Microsoft's WebView2 page in your browser. WebView2 itself, which is part of Windows and not of Counter, includes Microsoft Defender SmartScreen, as above.

## The SmartScreen warning

When you run the installer, Windows may show **"Windows protected your PC"**. This appears because the installer isn't code-signed, so Windows doesn't recognise who made it. It doesn't mean anything was found wrong with it.

1. Click **More info**.
2. Check that the app is `Counter-Setup-1.0.2.exe`.
3. Click **Run anyway**.

**If Windows says "Smart App Control blocked an app that may be unsafe"** instead, there is no **Run anyway**. Smart App Control (in **Windows Security → App & browser control**) blocks unsigned apps it doesn't yet know. Ask whoever looks after the computer: Counter can be installed only once Smart App Control is turned off, or on a computer where it is off. Turning it off can't be undone without reinstalling Windows, so it's their decision.

## Installing on this computer

Run `Counter-Setup-1.0.2.exe`, then:

1. **Licence:** read it, choose **I accept the agreement**, and click **Next**. It covers Counter, the software it includes, and Microsoft's terms for WebView2.
2. **Where to install:** choose **On this computer, for you**.
3. **Folder:** the default is `%LOCALAPPDATA%\Programs\Counter`, for example `C:\Users\Dummy.User\AppData\Local\Programs\Counter`. Click **Browse…** to choose another.
4. **Shortcuts:** two tick boxes, both ticked to start with:
   - **Create a desktop shortcut** puts a Counter icon on your desktop.
   - **Create a Start menu entry** puts Counter in the Start menu's list of apps.
5. **Install**, then **Finish**. The last page offers:
   - **Show me how to pin Counter to the taskbar**, ticked, which opens the pinning instructions below.
   - **Open Counter's folder**, when you ticked neither shortcut. The folder holds a `Counter` shortcut you can pin.
   - **Start Counter**.

Counter appears in **Settings → Apps → Installed apps**, where it can be uninstalled.

## Pinning Counter to the taskbar

Windows doesn't let an installer pin an app to the taskbar, so you pin it yourself. A pinned Counter and a running Counter share one taskbar button.

In **Windows 11**:
- **From the Start menu:** open Start, select **All** (or **All apps**), right-click **Counter**, and choose **Pin to taskbar**.
- **From the desktop shortcut:** right-click it, choose **Show more options**, then **Pin to taskbar**.

In **Windows 10**:
- **From the Start menu or the desktop:** right-click Counter, and choose **Pin to taskbar**. In the Start menu it may be under **More**.
- **By dragging:** drag the desktop shortcut onto the taskbar.

On **either**, while Counter is running: right-click its taskbar button and choose **Pin to taskbar**.

If you didn't make either shortcut, open Counter's folder (`%LOCALAPPDATA%\Programs\Counter` unless you chose another) and pin the `Counter` shortcut there the same way.

**To unpin:** right-click Counter's taskbar button and choose **Unpin from taskbar**.

## Installing on a USB drive

A USB install keeps Counter and everything it uses on the drive, so you can carry it to another computer and run it there.

1. Plug in the USB drive and run `Counter-Setup-1.0.2.exe`.
2. **Where to install:** choose **On a USB drive**.
3. **Folder:** the installer suggests `Counter` on the first USB drive it finds, for example `E:\Counter`. Click **Browse…** to choose another drive or folder.
4. **Install**, then **Finish**. The installer asks no shortcut questions, and writes nothing to the computer: no Start menu entry, no desktop shortcut, no Installed apps entry.

**To run it,** on this or another computer, open the folder on the drive and double-click `Counter.exe`. The drive letter can differ from one computer to the next; Counter finds its own files either way.

What stays on the drive:

| Where | What |
|---|---|
| `E:\Counter` | Counter itself, its own Python, and `Counter-USB.txt`, which tells Counter it's a USB install. Don't delete it. |
| `E:\Counter\CounterData` | Counter's settings, profiles, recovery journal and log. |
| `E:\Counter files` | Where the first Save dialog starts. You can save anywhere else, on the drive or on the computer. |

Counter writes nothing else to the computer it runs on, except the files you save there. Windows itself may remember the last folder used in a Save or Open dialog.

**Don't take the drive out while Counter is running.** What was already saved stays saved. If the drive is pulled out, Counter can't write to it, and may stop: counts not yet saved are then lost. Close Counter first, then remove the drive the usual way.

**On a computer without WebView2,** Counter offers Microsoft's WebView2 page when it starts (see [WebView2](#webview2)). WebView2 is then installed on that computer, for you.

## Updating and uninstalling

**To update,** run the newer installer:
- **On this computer:** it suggests the folder Counter is already in. Keep that folder, and it installs over the old version and keeps your shortcut choices. Settings, profiles, the journal and your data files aren't touched.
- **On a USB drive:** choose **On a USB drive** and the same folder on the drive.
- **If Counter is running,** the installer asks you to close it first. It never closes Counter itself, because Counter may have counts not yet saved.
- **Installing an older version over a newer one** warns first.

**To uninstall from this computer:** open **Settings → Apps → Installed apps**, find **Counter**, choose **⋯** then **Uninstall**. This removes the program only. If Counter's recovery journal holds counts never saved to a file, the uninstaller warns first. When it's done it says where your files are still kept.

**To remove a USB install:** delete its folder on the drive. Copy anything in `CounterData` you want to keep first, such as your profiles, and anything in `Counter files`.

Where Counter keeps your files:

| Install | Settings, profiles, journal, log | Data files |
|---|---|---|
| On this computer | `%APPDATA%\Counter`, for example `C:\Users\Dummy.User\AppData\Roaming\Counter` | Wherever you save them. The first Save dialog starts in **Documents**. |
| On a USB drive | `CounterData`, in Counter's folder on the drive | Wherever you save them. The first Save dialog starts in `Counter files` on the drive. |

None of these is removed by an update or an uninstall.

## Installing without the installer (temporary)

Use this only while the installer can't run, for example when Windows Smart App Control blocks it because it isn't code-signed yet. It will be removed once Counter is signed.

This isn't a way round Smart App Control. Windows also checks `Counter.exe` and its files each time Counter starts, so if it blocks `Counter.exe` as well, copying the files by hand won't help.

You need Counter's program folder: the `Counter` folder from a build (`dist\Counter`, made by `Build.bat`), or a copy of the folder from a computer where Counter is installed. It holds `Counter.exe`, `_internal`, `licenses`, `Install.html` and `Pinning.html`.

### Updating an installed Counter by hand

When Counter was installed with the installer, this puts a newer version in its place and keeps the shortcuts and the taskbar pin:

1. Close Counter, and wait a few seconds for it to finish closing.
2. Open `%LOCALAPPDATA%\Programs\Counter` in File Explorer.
3. Delete its `_internal` folder, so no files of the old version are left behind.
4. Copy everything inside the new `Counter` folder into it, replacing what's there. Leave `unins000.exe`, `unins000.dat` and the `Counter` shortcut as they are.
5. Start Counter as usual. Its title bar shows the new version.

Settings, profiles, the journal and data files aren't touched. **Installed apps** still shows the old version number. If you uninstall Counter later, delete `%LOCALAPPDATA%\Programs\Counter` afterwards in case any newer files were left behind. If the taskbar pin shows the old icon, unpin Counter and pin it again.

### A new install by hand

1. Copy the `Counter` folder to `%LOCALAPPDATA%\Programs\Counter`, for example `C:\Users\Dummy.User\AppData\Local\Programs\Counter`.
2. **Desktop shortcut:** right-click `Counter.exe`, choose **Show more options** (Windows 11), then **Send to → Desktop (create shortcut)**. Rename the shortcut **Counter**.
3. **Start menu entry:** copy that shortcut into `%APPDATA%\Microsoft\Windows\Start Menu\Programs`.
4. **Taskbar:** start Counter, right-click its taskbar button, and choose **Pin to taskbar**.

Compared with the installer:
- Shortcuts made by hand don't carry Counter's app ID, so a pinned shortcut and the running Counter may show as two taskbar buttons. Pinning from the running Counter's button (step 4) avoids that.
- Counter isn't listed in **Installed apps**. To remove it, delete the folder and the shortcuts. Your settings, profiles and journal stay in `%APPDATA%\Counter`.
- Nothing checks for WebView2 beforehand, but Counter still checks when it starts (see [WebView2](#webview2)).

### A USB install by hand

1. Copy the `Counter` folder to the drive, for example `E:\Counter`.
2. Create a file called `Counter-USB.txt` in that folder, beside `Counter.exe`. What's in it doesn't matter; the installer writes a short note saying what it's for. While it's there, Counter keeps its settings, profiles, journal and log in `E:\Counter\CounterData` and writes nothing to the computer except the files you save.
3. Run `E:\Counter\Counter.exe`.

## Moving profiles

Profiles made with a Counter run from source (`RunCounter.bat`), or on another computer or USB drive, aren't copied into a new install. To bring them across:

1. In the Counter that has them, open the **Keys and profiles** tab, choose the profile, and use **Export…** to save it as a file, for example `Dummy-Lab.counterprofile.json`.
2. In the new Counter, on the **Keys and profiles** tab, use **Import…**, choose that file, choose **A new profile**, type its name and click **Import**.

The user guide's section **Sharing profiles** has the details.
