#!/usr/bin/env python3
"""Install the extracted VISE package into a stopped runner. Python 3.9+."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

EXPECTED = "@ASI_SHA256@"
PLUGIN = "ifruit-companion.asi"
RUNNERS = ("vodka.exe", "victory-amd.exe")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def plain(path, directory=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    valid = stat.S_ISDIR if directory else stat.S_ISREG
    check(valid(info.st_mode) and not getattr(info, "st_file_attributes", 0)
          & stat.FILE_ATTRIBUTE_REPARSE_POINT, f"Unexpected file type or link at {path}")
    return True


def read(path):
    check(plain(path), f"Missing {path}")
    return path.read_bytes()


def x64(path):
    check(plain(path), f"Missing {path}")
    with path.open("rb") as file:
        header = file.read(64)
        check(len(header) == 64 and header.startswith(b"MZ"), f"Invalid PE file {path}")
        file.seek(int.from_bytes(header[60:64], "little"))
        check(file.read(6) == b"PE\x00\x00\x64\x86", f"Expected Windows x64 at {path}")


def preflight(root):
    check(not plain(root / "victory.exe"),
          "Unsupported victory.exe. VIvidia hit a GPU timeout in testing. See INSTALL.md.")
    matches = [root / name for name in RUNNERS if plain(root / name)]
    check(len(matches) == 1, "Choose a folder containing exactly one of " + ", ".join(RUNNERS))
    bundle = json.loads(read(root / "vise-bundle.json"))
    version = bundle.get("version", "") if isinstance(bundle, dict) else ""
    check(isinstance(version, str) and re.fullmatch(r"0\.\d+\.\d+", version)
          and tuple(map(int, version.split("."))) >= (0, 9, 8)
          and bundle.get("target_build") == "1.0.2.1"
          and bundle.get("platform") == "windows-x64"
          and bundle.get("entry_proxy") == "xinput1_4.dll"
          and bundle.get("core_library") == "vise_core.dll",
          "Use the x64 VISE 0.9.8 bundle for retail 1.0.2.1 with the XInput proxy.")
    for file in [matches[0], root / "SDL3.dll", root / "vise_core.dll", root / "xinput1_4.dll"]:
        x64(file)
    profiles = root / "profiles"
    check(plain(profiles, directory=True), "Missing VISE profiles directory.")
    for prefix, schema in (("", "vise.profile.v1"), ("natives.", "vise.native_map.v1")):
        path = profiles / (prefix + "1.0.2.1.json")
        profile = json.loads(read(path))
        check(isinstance(profile, dict) and profile.get("schema") == schema
              and profile.get("build") == "1.0.2.1", f"Wrong VISE profile at {path}")
        if not prefix:
            check(profile.get("pe_image_size") == 184995840
                  and str(profile.get("coff_timestamp")).lower() == "0x6af783d4",
                  f"Unsupported retail image in {path}")
    for name in ("plugins", "scripts", "mods"):
        folder = root / name
        if plain(folder, directory=True):
            for file in folder.iterdir():
                if file.name == PLUGIN and name == "plugins":
                    continue
                stem = re.sub("[^a-z0-9]", "", file.stem.lower())
                check(not stem.startswith(("ifruit", "phone2d", "fruitbowl")),
                      f"Move the potential conflicting mod outside the runner first: {file}")
    if matches[0].name == "victory-amd.exe":
        print("Experimental Bogdy profile. See INSTALL.md for tested build and limits.")
    print(f"Found {matches[0].name} and VISE {version}. Runtime compatibility requires a game test.")


def write(path, data):
    # Always stage beside the destination. A half-written plugin must never load.
    file = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(file.name)
    try:
        with file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def state(receipt, current):
    if not plain(receipt):
        check(current is None, "Unmanaged plugin found. Back it up outside plugins before installing.")
        return None
    record = json.loads(read(receipt))
    check(isinstance(record, dict) and set(record) in (
        {"installed", "previous"}, {"installed", "previous", "pending"}
    ) and all(v is None or isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
              for v in record.values()), "Invalid installer receipt.")
    # Resolve an interrupted upgrade by the bytes actually on disk.
    if "pending" in record and current == record["pending"]:
        return record["installed"]
    check(current == record["installed"], "Plugin changed outside the installer. No files replaced.")
    return record["previous"]


def manage(action, root):
    check(plain(root, directory=True), f"Missing runner folder {root}")
    plugins = root / "plugins"
    check(plain(plugins, directory=True), "Install VISE first. Missing plugins folder.")
    target = plugins / PLUGIN
    vault = root / ".ifruit-companion"
    plain(vault, directory=True)
    receipt = vault / "receipt.json"
    old = read(target) if plain(target) else None
    current = digest(old) if old is not None else None
    previous = state(receipt, current)
    if action != "remove":
        preflight(root)
    if action in ("install", "status"):
        payload = read(Path(__file__).parent / "plugins" / PLUGIN)
        check(digest(payload) == EXPECTED, "Package mismatch. Extract a fresh copy of the VISE ZIP.")
        if action == "status":
            print("Managed SHA-256:", current or "absent")
            print("Package SHA-256:", EXPECTED)
            print("Backup SHA-256:", previous or "none")
            return
        if current == EXPECTED:
            print("Already installed.")
            return
    elif action == "rollback":
        check(previous, "No prior managed version to restore.")
        payload = read(vault / (previous + ".bak"))
        check(digest(payload) == previous, "Backup checksum mismatch. No files replaced.")
    else:
        if current is None:
            print("Already removed.")
            return
        payload = None

    vault.mkdir(exist_ok=True)
    lock = vault / "setup.lock"
    plain(lock)
    with lock.open("a+b") as guard:
        if os.name == "nt":
            import msvcrt
            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check((read(target) if plain(target) else None) == old
              and state(receipt, current) == previous, "Installation changed. Try again.")
        replace(target, vault, receipt, old, current, previous, payload)
    print(f"Verified {action} at {target}. Backups and receipt in {vault}.")


def replace(target, vault, receipt, old, current, previous, payload):
    if old is not None:
        backup = vault / (current + ".bak")
        if not plain(backup):
            write(backup, old)
        check(read(backup) == old, "Backup verification failed. No files replaced.")
    new = digest(payload) if payload is not None else None

    def save(**fields):
        write(receipt, json.dumps(fields).encode())

    save(installed=current, previous=previous, pending=new)
    if payload is None:
        target.unlink()
    else:
        write(target, payload)
        check(read(target) == payload, "Installed plugin verification failed.")
    save(installed=new, previous=current)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "install", "rollback", "remove"))
    parser.add_argument("folder", type=Path, help="Folder containing the runner EXE and VISE")
    args = parser.parse_args()
    try:
        manage(args.action, args.folder.absolute())
    except (OSError, ValueError) as error:
        sys.exit(f"iFruit setup stopped: {error}")
