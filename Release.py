# SPDX-FileCopyrightText: 2026 Tetra Soft
# SPDX-License-Identifier: Apache-2.0
import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

# The release workflow's own steps, runnable locally too: the tag-and-version check, the release notes, and the signature checks.
VERSION = "1.0.0"
LOG_PREFIX_FMT = "%(asctime)s %(process)d %(thread)d"
LOG_DATEFMT = "%Y-%m-%dT%H:%M:%S%z"
REPO_DIR = Path(__file__).resolve().parent
VERSION_FILE = "counter/main.py"
CHANGELOG = "CHANGELOG.md"
VERSION_LINE = re.compile(r'^VERSION = "(\d+\.\d+\.\d+)"$', re.M)
TAG = re.compile(r"v(\d+\.\d+\.\d+)")
SIGNABLE_SUFFIXES = (".exe", ".dll", ".pyd")
# The program files built from this repository. SignPath Foundation's terms allow signing only a project's own files: the libraries Counter carries stay as their own projects published them.
OWN_FILES = ("Counter.exe",)
SIGNED_NOTE = "Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org). See the [Code signing policy]({policy})."
INSTALL_GUIDE = "counter/docs/Install.md"
UNSIGNED_NOTE = "**This installer is unsigned.** Windows may warn about it, and with Smart App Control on it may refuse to run it. The install guide explains what to do."
SIGNATURE_SCRIPT = """
$ErrorActionPreference = "Stop"
Import-Module Microsoft.PowerShell.Security
$paths = Get-Content -LiteralPath $args[0] -Encoding UTF8 | ConvertFrom-Json
$rows = foreach ($p in $paths) {
    $s = Get-AuthenticodeSignature -LiteralPath $p
    [pscustomobject]@{ path = $p; status = [string]$s.Status; signer = [string]$s.SignerCertificate.Subject }
}
ConvertTo-Json -InputObject @($rows) -Compress
"""


class ReleaseError(Exception):
    pass


def codeVersion(repoDir):
    found = VERSION_LINE.search((repoDir / VERSION_FILE).read_text(encoding="utf-8"))
    if not found:
        raise ReleaseError(f"{VERSION_FILE} has no VERSION line")
    ret = found.group(1)
    return ret


def versionSection(changelog, version):
    lines = changelog.splitlines()
    heading = f"## {version}"
    if heading not in lines:
        raise ReleaseError(f"{CHANGELOG} has no {heading} heading")
    start = lines.index(heading) + 1
    ends = list(filter(lambda x: lines[x].startswith("## "), range(start, len(lines))))
    end = ends[0] if ends else len(lines)
    ret = "\n".join(lines[start:end]).strip()
    if not ret:
        raise ReleaseError(f"{CHANGELOG}'s {heading} section is empty")
    return ret


def checkTag(tag, repoDir=REPO_DIR):
    found = TAG.fullmatch(tag)
    if not found:
        raise ReleaseError(f"the tag {tag} isn't a version tag: release tags look like v1.0.0")
    version = codeVersion(repoDir)
    if found.group(1) != version:
        raise ReleaseError(f"the tag {tag} doesn't match Counter's version, {version}, in {VERSION_FILE}. Tag v{version}, or change VERSION and the {CHANGELOG} heading first")
    versionSection((repoDir / CHANGELOG).read_text(encoding="utf-8"), version)
    ret = version
    return ret


def releaseTitle(version, signed):
    ret = f"Counter {version}"
    if not signed:
        ret = f"{ret} (unsigned)"
    return ret


def releaseNotes(repoDir, version, repo, tag, signed):
    section = versionSection((repoDir / CHANGELOG).read_text(encoding="utf-8"), version)
    guide = f"https://github.com/{repo}/blob/{tag}/{INSTALL_GUIDE}"
    parts = [f"## What's new in Counter {version}", section, "## Installing", f"Download `Counter-Setup-{version}.exe` below and run it. The [install guide]({guide}) explains each question."]
    parts.append(SIGNED_NOTE.format(policy=f"https://github.com/{repo}#code-signing-policy") if signed else UNSIGNED_NOTE)
    ret = "\n\n".join(parts) + "\n"
    return ret


def signableFiles(folder):
    ret = sorted(filter(lambda x: x.is_file() and x.suffix.lower() in SIGNABLE_SUFFIXES, folder.rglob("*")))
    return ret


def signatures(paths):
    paths = list(map(lambda x: str(Path(x).resolve()), paths))
    if not paths:
        return pd.DataFrame(columns=["path", "status", "signer"])
    with tempfile.TemporaryDirectory() as work:
        listFile = Path(work) / "paths.json"
        listFile.write_text(json.dumps(paths), encoding="utf-8")
        scriptFile = Path(work) / "Signatures.ps1"
        scriptFile.write_text(SIGNATURE_SCRIPT, encoding="utf-8-sig")
        # Started from PowerShell 7, as on GitHub, Windows PowerShell would inherit PowerShell 7's module path and fail to load Get-AuthenticodeSignature.
        env = dict(filter(lambda x: x[0].upper() != "PSMODULEPATH", os.environ.items()))
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(scriptFile), str(listFile)], capture_output=True, text=True, encoding="utf-8", env=env)
    if result.returncode != 0:
        raise ReleaseError(f"the signature check couldn't run: {result.stderr.strip()}")
    ret = pd.DataFrame(json.loads(result.stdout), columns=["path", "status", "signer"])
    unread = ret[ret["status"].fillna("") == ""]
    if len(unread) or len(ret) != len(paths):
        raise ReleaseError(f"the signature check couldn't read the signatures of {len(unread) or len(paths) - len(ret)} files: {result.stderr.strip()}")
    return ret


def signedBy(subject):
    found = re.search(r"CN=(\"[^\"]*\"|[^,]*)", subject or "")
    ret = found.group(1).strip('"') if found else ""
    return ret


def ownFiles(folder):
    ret = list(map(lambda x: folder / x, OWN_FILES))
    missing = list(filter(lambda x: not x.is_file(), ret))
    if missing:
        raise ReleaseError(f"{missing[0].name} isn't in {folder}")
    return ret


def copyOwn(folder, target):
    # What SignPath is asked to sign: only Counter's own files, at their places in the folder.
    files = ownFiles(folder)
    for path in files:
        destination = target / path.relative_to(folder)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    ret = files
    return ret


def putBack(signedDir, folder):
    files = list(filter(lambda x: x.is_file(), signedDir.rglob("*")))
    for path in files:
        destination = folder / path.relative_to(signedDir)
        if not destination.exists():
            raise ReleaseError(f"SignPath returned {path.relative_to(signedDir)}, which isn't in the program folder")
        shutil.copy2(path, destination)
    ret = files
    return ret


def checkSignatures(folder, files):
    # Counter's own files and the installer must be signed. A library may be unsigned, as its project published it, but a signature that doesn't hold stops the release.
    own = set(map(lambda x: str(Path(x).resolve()), [*ownFiles(folder), *files]))
    table = signatures([*signableFiles(folder), *files]).assign(signer=lambda x: x["signer"].map(signedBy), own=lambda x: x["path"].isin(own))
    for row in table[table["status"] == "Valid"].itertuples():
        logging.info(f"signed by {row.signer}: {row.path}")
    for row in table[~table["own"] & (table["status"] == "NotSigned")].itertuples():
        logging.info(f"a library its project didn't sign: {row.path}")
    bad = table[(table["status"] != "Valid") & (table["own"] | (table["status"] != "NotSigned"))]
    for row in bad.itertuples():
        logging.error(f"not validly signed ({row.status}): {row.path}")
    ret = table
    if len(bad):
        raise ReleaseError(f"{len(bad)} of {len(table)} files aren't signed as they must be; the release stops")
    return ret


def reportError(message):
    logging.error(message)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::error::{message}", flush=True)


def parseArgs(argv):
    parser = argparse.ArgumentParser(description="The release workflow's steps")
    commands = parser.add_subparsers(dest="command", required=True)
    tag = commands.add_parser("check-tag", help="check the tag against the version in the code; print the version")
    tag.add_argument("tag")
    notes = commands.add_parser("notes", help="write the release notes; print the release title")
    notes.add_argument("--tag", required=True)
    notes.add_argument("--repo", required=True, help="owner/name on GitHub")
    notes.add_argument("--out", required=True)
    notes.add_argument("--unsigned", action="store_true")
    own = commands.add_parser("copy-own", help="copy Counter's own program files, keeping their places")
    own.add_argument("folder")
    own.add_argument("target")
    back = commands.add_parser("put-back", help="copy signed files back into the program folder")
    back.add_argument("signed")
    back.add_argument("folder")
    check = commands.add_parser("check-signatures", help="check Counter's own files and the installer are validly signed")
    check.add_argument("--folder", required=True)
    check.add_argument("--file", action="append", default=[])
    ret = parser.parse_args(argv)
    return ret


def run(args):
    if args.command == "check-tag":
        version = checkTag(args.tag)
        logging.info(f"the tag {args.tag} matches Counter {version}")
        print(version)
    elif args.command == "notes":
        version = checkTag(args.tag)
        signed = not args.unsigned
        Path(args.out).write_text(releaseNotes(REPO_DIR, version, args.repo, args.tag, signed), encoding="utf-8")
        print(releaseTitle(version, signed))
    elif args.command == "copy-own":
        files = copyOwn(Path(args.folder).resolve(), Path(args.target).resolve())
        logging.info(f"{len(files)} files to sign, copied to {args.target}")
    elif args.command == "put-back":
        files = putBack(Path(args.signed).resolve(), Path(args.folder).resolve())
        logging.info(f"{len(files)} signed files put back in {args.folder}")
    else:
        table = checkSignatures(Path(args.folder).resolve(), list(map(Path, args.file)))
        logging.info(f"all {int(table['own'].sum())} of Counter's own files are validly signed")


def main():
    logging.basicConfig(level=logging.INFO, format=f"{LOG_PREFIX_FMT} %(levelname)s %(message)s", datefmt=LOG_DATEFMT)
    try:
        run(parseArgs(sys.argv[1:]))
    except ReleaseError as error:
        reportError(str(error))
        sys.exit(1)


if __name__ == "__main__":
    main()
