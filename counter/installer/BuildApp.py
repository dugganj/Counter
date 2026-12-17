# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import argparse
import importlib.metadata
import json
import logging
import re
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__
from packaging.requirements import Requirement

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

import Help as hp
import main as mn
import Utils as ut

# Builds Counter as a folder with PyInstaller (S10.1), then adds what the installer carries beside it: the licences (S10.6) and the install instructions as web pages (S10.13). From 10.0.2 (#54) it carries no Microsoft WebView2 installer.
INSTALLER_DIR = Path(__file__).resolve().parent
REPO_DIR = APP_DIR.parent
APP_NAME = "Counter"
PUBLISHER = "SAV Innovations, Inc."
DESCRIPTION = "Counter, a cell counter for the microscope"
ICON_FILE = INSTALLER_DIR / "Counter.ico"
COUNTER_LICENCE = REPO_DIR / "LICENSE"
COUNTER_NOTICE = REPO_DIR / "NOTICE"
INSTALL_GUIDE = APP_DIR / "docs" / "Install.md"
PINNING_HEADING = "Pinning Counter to the taskbar"
DATA_FILES = ["ui", "docs", "Strings.json", "HelpPlaces.json", "ExampleProfiles.json"]
EXCLUDED_MODULES = ["tkinter", "_tkinter"]
RUNTIME_PACKAGES = ["pywebview", "pandas", "XlsxWriter", "openpyxl"]
BINARY_SUFFIXES = (".dll", ".pyd", ".exe")
LICENCE_NAME = re.compile(r"(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
PAGE_STYLE = """
body { font-family: "Segoe UI", sans-serif; max-width: 46em; margin: 2em auto; padding: 0 1em; line-height: 1.5; color: #1d2733; background: #ffffff; }
h1, h2, h3 { color: #0f6e74; }
code { background: #eef2f5; padding: 0 .25em; border-radius: 3px; }
table { border-collapse: collapse; } td, th { border: 1px solid #c9d2da; padding: .3em .6em; text-align: left; }
"""
PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{style}</style></head>
<body>{body}</body></html>
"""


def versionInfo(version):
    numbers = tuple(map(int, version.split("."))) + (0,)
    ret = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{PUBLISHER}'),
      StringStruct('FileDescription', '{APP_NAME}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{APP_NAME}'),
      StringStruct('LegalCopyright', 'Copyright (c) 2026 {PUBLISHER}. Apache License 2.0.'),
      StringStruct('OriginalFilename', '{APP_NAME}.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    return ret


def runPyInstaller(buildDir, distDir):
    versionFile = buildDir / "version-info.txt"
    versionFile.write_text(versionInfo(mn.VERSION), encoding="utf-8")
    args = [
        str(APP_DIR / "main.py"),
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onedir",
        f"--name={APP_NAME}",
        f"--icon={ICON_FILE}",
        f"--version-file={versionFile}",
        f"--distpath={distDir}",
        f"--workpath={buildDir / 'pyinstaller'}",
        f"--specpath={buildDir}",
        *map(lambda x: f"--add-data={APP_DIR / x};{Path(x).parent if Path(x).suffix else x}", DATA_FILES),
        *map(lambda x: f"--exclude-module={x}", EXCLUDED_MODULES),
    ]
    logging.info(f"PyInstaller {' '.join(args)}")
    PyInstaller.__main__.run(args)


def requirementApplies(text):
    requirement = Requirement(text)
    ret = requirement.marker is None or requirement.marker.evaluate({"extra": ""})
    return ret


def runtimeDistributions():
    # The packages Counter runs with: the four it imports and everything they need in turn.
    found = {}
    waiting = list(RUNTIME_PACKAGES)
    while waiting:
        name = waiting.pop()
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            logging.info(f"licences: {name} isn't installed, so it isn't bundled")
            continue
        key = distribution.metadata["Name"].lower()
        if key in found:
            continue
        found[key] = distribution
        needs = filter(requirementApplies, distribution.requires or [])
        waiting.extend(map(lambda x: Requirement(x).name, needs))
    ret = list(map(lambda x: found[x], sorted(found)))
    return ret


def licenceFiles(distribution):
    files = distribution.files or []
    ret = list(filter(lambda x: LICENCE_NAME.search(x.name) and ".dist-info" in str(x), files))
    return ret


def licenceOf(distribution):
    metadata = distribution.metadata
    classifiers = list(filter(lambda x: x.startswith("License ::"), metadata.get_all("Classifier") or []))
    ret = metadata.get("License-Expression") or (classifiers[-1].split("::")[-1].strip() if classifiers else None) or (metadata.get("License") or "see the licence file").splitlines()[0]
    return ret


def copyPipLicences(distribution, target):
    folder = target / f"{distribution.metadata['Name']}"
    folder.mkdir(parents=True, exist_ok=True)
    for path in licenceFiles(distribution):
        source = Path(distribution.locate_file(path))
        shutil.copyfile(source, folder / source.name)
    ret = f"{distribution.metadata['Name']} {distribution.version}: {licenceOf(distribution)}"
    return ret


def condaPackages():
    meta = Path(sys.prefix) / "conda-meta"
    ret = list(map(lambda x: json.loads(x.read_text(encoding="utf-8")), sorted(meta.glob("*.json"))))
    return ret


def bundledNames(appDir):
    # A conda package is bundled when one of its DLLs or extension modules is: names like __init__.py are shared by too many packages to tell.
    ret = set(map(lambda x: x.name.lower(), filter(lambda x: x.is_file() and x.suffix.lower() in BINARY_SUFFIXES, appDir.rglob("*"))))
    return ret


def copyCondaLicences(package, target):
    folder = Path(package.get("extracted_package_dir", "")) / "info" / "licenses"
    destination = target / f"conda-{package['name']}"
    destination.mkdir(parents=True, exist_ok=True)
    if folder.is_dir():
        shutil.copytree(folder, destination, dirs_exist_ok=True)
    else:
        logging.error(f"licences: {package['name']} has no licence folder at {folder}")
    ret = f"{package['name']} {package['version']} (the Python runtime and its libraries): {package.get('license', 'see the licence file')}"
    return ret


def copyLicences(appDir):
    target = appDir / "licenses"
    target.mkdir(exist_ok=True)
    shutil.copyfile(COUNTER_LICENCE, target / "Counter.txt")
    shutil.copyfile(COUNTER_NOTICE, target / "Counter-NOTICE.txt")
    lines = [f"Counter {mn.VERSION}: Apache License 2.0, Copyright 2026 {PUBLISHER} (Counter.txt and Counter-NOTICE.txt)"]
    pyinstaller = importlib.metadata.distribution("pyinstaller")
    lines.append(copyPipLicences(pyinstaller, target).replace(": ", " (its bootloader starts Counter.exe): ", 1))
    lines.extend(map(lambda x: copyPipLicences(x, target), runtimeDistributions()))
    bundled = bundledNames(appDir)
    used = filter(lambda x: x["name"] == "python" or bundled & set(map(lambda y: Path(y).name.lower(), x.get("files", []))), condaPackages())
    lines.extend(map(lambda x: copyCondaLicences(x, target), used))
    index = "Counter and the software it includes\n\nEach folder here holds the licence of one part of Counter.\n\n" + "\n".join(map(lambda x: f"- {x}", lines)) + "\n"
    (target / "README.txt").write_text(index, encoding="utf-8")
    logging.info(f"licences: {len(lines)} parts in {target}")
    return index


def sectionOf(markdown, heading):
    lines = markdown.splitlines()
    start = lines.index(f"## {heading}")
    rest = list(filter(lambda x: lines[x].startswith("## "), range(start + 1, len(lines))))
    end = rest[0] if rest else len(lines)
    ret = "\n".join(lines[start:end])
    return ret


def writePages(appDir):
    markdown = INSTALL_GUIDE.read_text(encoding="utf-8")
    page = PAGE.format(title="Installing Counter", style=PAGE_STYLE, body=hp.renderMarkdown(markdown))
    (appDir / "Install.html").write_text(page, encoding="utf-8")
    pinning = sectionOf(markdown, PINNING_HEADING)
    page = PAGE.format(title="Pinning Counter to the taskbar", style=PAGE_STYLE, body=hp.renderMarkdown(f"# Counter\n\n{pinning}"))
    (appDir / "Pinning.html").write_text(page, encoding="utf-8")


def writeLicencePage(buildDir, index):
    # The installer's licence page: Counter's licence, the software it includes, and Microsoft's SmartScreen notice for apps that use WebView2.
    parts = [
        COUNTER_LICENCE.read_text(encoding="utf-8"),
        "Counter includes other software, each under its own licence. The licences are in the licenses folder in Counter's folder:\n\n" + index.split("\n\n", 2)[2],
        "Counter draws its window with Microsoft Edge WebView2, a part of Windows made by Microsoft, which Counter doesn't include: when a computer doesn't have it, Counter offers to open Microsoft's WebView2 page, where you accept Microsoft's terms for it. WebView2 includes Microsoft Defender SmartScreen, which collects and sends information to Microsoft as described in Microsoft's Privacy Statement (https://aka.ms/privacy) and the Microsoft Edge Privacy Whitepaper (https://learn.microsoft.com/en-us/microsoft-edge/privacy-whitepaper#smartscreen).",
    ]
    ret = buildDir / "LicencePage.txt"
    ret.write_text("\n\n----------------------------------------\n\n".join(parts), encoding="utf-8-sig")
    return ret


def main():
    ut.setUpLogging()
    parser = argparse.ArgumentParser(description="Build Counter's program folder with PyInstaller")
    parser.add_argument("--build", required=True, help="the build folder")
    parser.add_argument("--dist", required=True, help="the output folder")
    args = parser.parse_args()
    buildDir = Path(args.build).resolve()
    distDir = Path(args.dist).resolve()
    buildDir.mkdir(parents=True, exist_ok=True)
    runPyInstaller(buildDir, distDir)
    appDir = distDir / APP_NAME
    index = copyLicences(appDir)
    writePages(appDir)
    writeLicencePage(buildDir, index)
    (buildDir / "version.txt").write_text(mn.VERSION, encoding="utf-8")
    logging.info(f"built {appDir}")


if __name__ == "__main__":
    main()
