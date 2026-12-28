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
from typing import NamedTuple, Optional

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


def member(folder, name):
    """Match Windows filenames on Proton hosts without guessing between aliases."""
    key = name.casefold()
    matches = [p for p in folder.iterdir() if p.name.casefold() == key]
    check(len(matches) <= 1, f"Ambiguous {name} in {folder}. Resolve duplicate names first.")
    return matches[0] if matches else folder / name


def locations(root):
    check(plain(root, directory=True), f"Missing runner folder {root}")
    plugins = member(root, "plugins")
    check(plain(plugins, directory=True), "Install VISE first. Missing plugins folder.")
    target = member(plugins, PLUGIN)
    vault = member(root, ".ifruit-companion")
    receipt = member(vault, "receipt.json") if plain(vault, directory=True) else vault / "receipt.json"
    return target, vault, receipt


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
    check(not plain(member(root, "victory.exe")),
          "Unsupported victory.exe. VIvidia hit a GPU timeout in testing. See INSTALL.md.")
    matches = [path for path in (member(root, name) for name in RUNNERS) if plain(path)]
    check(len(matches) == 1, "Choose a folder containing exactly one of " + ", ".join(RUNNERS))
    bundle = json.loads(read(member(root, "vise-bundle.json")))
    version = bundle.get("version", "") if isinstance(bundle, dict) else ""
    check(isinstance(version, str) and re.fullmatch(r"0\.\d+\.\d+", version)
          and tuple(map(int, version.split("."))) >= (0, 9, 8)
          and bundle.get("target_build") == "1.0.2.1"
          and bundle.get("platform") == "windows-x64"
          and bundle.get("entry_proxy") == "xinput1_4.dll"
          and bundle.get("core_library") == "vise_core.dll",
          "Use the x64 VISE 0.9.8 bundle for retail 1.0.2.1 with the XInput proxy.")
    x64(matches[0])
    for name in ("SDL3.dll", "vise_core.dll", "xinput1_4.dll"):
        x64(member(root, name))
    profiles = member(root, "profiles")
    check(plain(profiles, directory=True), "Missing VISE profiles directory.")
    for prefix, schema in (("", "vise.profile.v1"), ("natives.", "vise.native_map.v1")):
        path = member(profiles, prefix + "1.0.2.1.json")
        profile = json.loads(read(path))
        check(isinstance(profile, dict) and profile.get("schema") == schema
              and profile.get("build") == "1.0.2.1", f"Wrong VISE profile at {path}")
        if not prefix:
            check(profile.get("pe_image_size") == 184995840
                  and str(profile.get("coff_timestamp")).lower() == "0x6af783d4",
                  f"Unsupported retail image in {path}")
    for name in ("plugins", "scripts", "mods"):
        folder = member(root, name)
        if plain(folder, directory=True):
            for file in folder.iterdir():
                if file.name.casefold() == PLUGIN and name == "plugins":
                    continue
                stem = re.sub("[^a-z0-9]", "", file.stem.lower())
                check(not stem.startswith(("ifruit", "phone2d", "fruitbowl")),
                      f"Move the potential conflicting mod outside the runner first: {file}")
    if matches[0].name.casefold() == "victory-amd.exe":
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


class Receipt(NamedTuple):
    installed: Optional[str]
    previous: Optional[str]
    pending: Optional[str] = None
    operation: Optional[str] = None


def state(receipt, current):
    if not plain(receipt):
        check(current is None, "Unmanaged plugin found. Back it up outside plugins before installing.")
        return Receipt(None, None)
    record = json.loads(read(receipt))
    check(isinstance(record, dict) and set(record) in (
        {"installed", "previous"}, {"installed", "previous", "pending"},
        {"installed", "previous", "pending", "operation"}
    ) and all(v is None or isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
              for key, v in record.items() if key != "operation"), "Invalid installer receipt.")
    if "pending" in record:
        # Old receipts stored only hashes. If the destination equals the
        # backup, never interpret a retry as a request to reverse that restore.
        dest = record["pending"]
        if "operation" not in record:
            record["operation"] = ("remove" if dest is None else
                                   "rollback" if dest == record["previous"] else "install")
        action = record["operation"]
        check(dest != record["installed"] and action in ("install", "remove", "rollback")
              and (dest is None) == (action == "remove")
              and (action != "rollback" or dest == record["previous"]), "Invalid pending action.")
        if current == dest:
            return Receipt(**record)
    check(current == record["installed"], "Plugin changed outside the installer. No files replaced.")
    return Receipt(**record)


def verified_backup(vault, previous):
    check(previous, "No prior managed version to restore.")
    payload = read(member(vault, previous + ".bak"))
    check(digest(payload) == previous, "Backup checksum mismatch. No files replaced.")
    return payload


def guide(target, current, previous, resume):
    choices = {}
    if current != EXPECTED:
        choices["install"] = "Use the plugin in this package."
    if previous:
        choices["rollback"] = "Restore the previous managed plugin."
    if current is not None:
        choices["remove"] = "Remove the managed plugin and keep a backup."
    if resume:
        choices[resume] = "Finish the interrupted operation. Only the receipt will change."

    print(f"Runner folder: {target.parent.parent}")
    for name, description in choices.items():
        print(f"  {name:<10} {description}")
    action = input("Choose an action or press Enter to quit: ").strip().lower()
    if not action:
        return None
    check(action in choices, "That action is unavailable. No files changed.")
    print(f"Selected {action} for {target}")
    if input("Is the game closed and do you want to continue? Type yes: ").strip().lower() == "yes":
        return action
    return None


def manage(action, root):
    check(action in ("status", "setup", "install", "remove", "rollback"), "Unknown action.")
    target, vault, receipt = locations(root)
    old = read(target) if plain(target) else None
    current = digest(old) if old is not None else None
    record = state(receipt, current)

    def recheck():
        check(locations(root) == (target, vault, receipt)
              and (read(target) if plain(target) else None) == old
              and state(receipt, current) == record, "Installation changed. Try again.")

    applied = record.operation is not None and current == record.pending
    previous = record.previous
    if applied:
        previous = None if record.operation == "rollback" else record.installed
    resume = record.operation if applied else None
    if resume == "install" and current != EXPECTED:
        resume = None
    if action != "remove":
        preflight(root)
    if action in ("install", "status", "setup"):
        payload = read(Path(__file__).parent / "plugins" / PLUGIN)
        check(digest(payload) == EXPECTED, "Package mismatch. Extract a fresh copy of the VISE ZIP.")
    if action in ("status", "setup"):
        if record.operation:
            phase = "file change complete" if applied else "file change pending"
            print(f"Interrupted {record.operation} ({phase}). Repeat that command with the same package.")
        if previous:
            verified_backup(vault, previous)
        print("Plugin:", "absent" if current is None else
              "matches this package" if current == EXPECTED else "different managed build")
        if action == "status":
            print("Managed SHA-256:", current or "absent")
            print("Package SHA-256:", EXPECTED)
            print("Verified backup SHA-256:", previous or "none")
            return
        action = guide(target, current, previous, resume)
        if not action:
            print("No files changed.")
            return
        # The runner or another installer may have changed while waiting
        # for input. Never apply a stale choice to a different installation.
        recheck()
        if action != "remove":
            preflight(root)

    finish = action == resume
    if action == "install":
        if current == EXPECTED and not finish:
            print("Already installed.")
            return
    elif action == "rollback":
        if not finish:
            payload = verified_backup(vault, previous)
    else:
        if current is None and not finish:
            print("Already removed.")
            return
        payload = None

    vault.mkdir(exist_ok=True)
    lock = member(vault, "setup.lock")
    plain(lock)
    with lock.open("a+b") as guard:
        if os.name == "nt":
            import msvcrt
            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        recheck()
        if finish:
            write(receipt, json.dumps(dict(installed=current, previous=previous)).encode())
            print(f"Completed interrupted {action}. Plugin already matched the requested state.")
            return
        replace(target, vault, receipt, old, current, previous, payload, action)
    print(f"Verified {action} at {target}. Backups and receipt in {vault}.")


def replace(target, vault, receipt, old, current, previous, payload, action):
    if old is not None:
        backup = member(vault, current + ".bak")
        if not plain(backup):
            write(backup, old)
        check(read(backup) == old, "Backup verification failed. No files replaced.")
    new = digest(payload) if payload is not None else None

    def save(**fields):
        write(receipt, json.dumps(fields).encode())

    save(installed=current, previous=previous, pending=new, operation=action)
    if payload is None:
        target.unlink()
    else:
        write(target, payload)
        check(read(target) == payload, "Installed plugin verification failed.")
    # An undo consumes the previous version. Keep its backup on disk, but
    # never turn a second rollback into an upgrade.
    save(installed=new, previous=None if action == "rollback" else current)


if __name__ == "__main__":
    # Redirected Windows logs can use a code page that cannot represent the
    # runner's name. Keep the real path intact and escape only log output.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__, epilog="Run with no arguments for guided setup.")
    parser.add_argument("action", choices=("status", "install", "rollback", "remove"))
    parser.add_argument("folder", type=Path, help="Folder containing the runner EXE and VISE")
    try:
        if len(sys.argv) == 1:
            print("iFruit Companion for VISE")
            print("Close the game. Choose the folder containing vodka.exe or victory-amd.exe.")
            folder = input("Runner folder (Enter to quit): ").strip()
            if len(folder) >= 2 and folder[0] == folder[-1] and folder[0] in ("'", '"'):
                folder = folder[1:-1]
            if folder:
                manage("setup", Path(folder).expanduser().absolute())
        else:
            args = parser.parse_args()
            manage(args.action, args.folder.absolute())
    except EOFError:
        print("Setup cancelled. No files changed.")
    except KeyboardInterrupt:
        sys.exit("Setup cancelled. If a file change was underway, run status before retrying.")
    except (OSError, ValueError) as error:
        sys.exit(f"iFruit setup stopped: {error}")
