# Counter

Counter is a Windows app for classifying cells while you look down a microscope. You press one key for each cell. Counter keeps the count for each category, works out totals and percentages, and tells you when you reach your target.

- **Your own keys, categories and calculated columns,** kept in profiles that can be shared as files.
- **Excel or CSV files,** one row per set of counts, with details such as the operator and the date kept with them.
- **Made not to lose work:** finished records are saved automatically, and a recovery journal brings back unsaved counts after a crash.
- **Runs without admin rights,** installed on a computer or on a USB drive.

The [user guide](counter/docs/UserGuide.md) covers everything, and the [Quick start](counter/docs/QuickStart.md) gets you counting.

## Installing

The [install guide](counter/docs/Install.md) explains the installer, `Counter-Setup-<version>.exe`, which is on this repository's **Releases** page once a release is published. Counter needs Windows 10 or 11.

## Running from source

You need Windows, and Miniconda in `%USERPROFILE%\miniconda3`. In a command prompt in this folder:

```
%USERPROFILE%\miniconda3\Scripts\conda.exe env create -f environment.yml
RunCounter.bat
```

`RunTests.bat` runs the tests. Add `windows` for the tests that open Counter's window, and `install` for the test that builds and installs Counter into test folders.

## Building the installer

`Build.bat` builds an **unsigned** installer, `dist\Counter-Setup-<version>.exe`. It needs the conda environment above and [Inno Setup 6](https://jrsoftware.org/isdl.php), and says what's missing.

## Making a release

1. Set `VERSION` in `counter/main.py`, and add that version's heading and notes to `CHANGELOG.md`.
2. Open a pull request. Every change to `main` goes through one, reviewed by the repository's owner.
3. Once it's merged, the owner pushes a tag on `main`, such as `v1.0.0`. Nobody else can push a release tag.
4. The **Release** workflow tests Counter, installs and uninstalls a test copy, builds the installer and attaches the installer to a **draft** release. Check the draft, then publish it by hand.

Releases are unsigned until signing is set up, and say so. The [Code signing policy](#code-signing-policy) says how signing will work.

## Codes in the comments

Codes in comments such as `S10.26`, `D8.2` and `#35`, and "step 8", refer to the requirements, decisions, issues and steps of Counter's development before it was public. They aren't issues in this repository. Version numbers in comments, such as `10.0.2`, are from that time too: the numbering started again at 1.0.0 with the first public release.

## Code signing policy

Releases aren't signed yet. Counter is meant to use SignPath Foundation's free code signing for open source projects. Once SignPath Foundation has accepted it, this will apply to every release:

> Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org)

- **Committers and reviewers:** [dugganj](https://github.com/dugganj), who reviews every change to `main`. [TSdugganj](https://github.com/TSdugganj) proposes changes as pull requests.
- **Approver:** [dugganj](https://github.com/dugganj), who approves each signing by hand.
- **What is signed:** `Counter.exe` and the installer, built from this repository by its release workflow on GitHub's machines. The libraries Counter carries come from their own projects and are never signed as Counter's.
- **Privacy:** This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. See [Privacy](#privacy).

## Privacy

Counter sends nothing anywhere. It doesn't collect or send information about its users or their work, checks for no updates, and makes no network connection of its own. When WebView2, the part of Windows that draws Counter's window, is missing and the user says yes, Counter or its installer opens Microsoft's download page in the browser. WebView2 itself includes Microsoft Defender SmartScreen, described in [Microsoft's Privacy Statement](https://aka.ms/privacy).

## Licence

Counter is under the [Apache License, Version 2.0](LICENSE). Copyright 2026 Tetra Soft. See [`LICENSES.md`](LICENSES.md) for the software the installer includes, and [`CONTRIBUTING.md`](CONTRIBUTING.md) to contribute.
