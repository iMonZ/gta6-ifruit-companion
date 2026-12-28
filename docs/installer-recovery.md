# VISE guided setup and recovery

Close the game. Verify and extract the VISE ZIP outside the runner folder. From that extracted folder, run `python3 install.py` on Linux or `py -3 install.py` on Windows. Paste the runner folder, check the detected host and choose an action. Enter cancels. Only typing `yes` at the final prompt accepts a change. [Setup, prerequisites and removal](../vodka/asi/INSTALL.md)

## After an interruption

1. Keep the game closed. Use the **same extracted package**. Run `python3 install.py status "/path/to/runner"` to check the files without changing them.
2. If status reports an interrupted action, repeat that action. If the file already changed, the installer can finish the receipt without replacing the plugin again. If status reports an unexpected file or a bad checksum, preserve the folder and your backups. Resolve the mismatch before continuing.
3. Run status again. After a successful rollback, the previous managed version is active and the undo step is spent. Backups remain on disk. To upgrade again, run install from the newer package.

## Checks on December 28, 2026

The previous ZIP could reverse a rollback on retry. In a copied stock Vodka folder we stopped the installer after it restored the old plugin but before its final receipt update. Repeating rollback silently reinstalled the newer plugin. The updated installer records the action during a change and verifies the available rollback backup when checking status.

We repeated the process with the new ZIP on separate Linux copies of stock Vodka and Bogdy VIctory AMD with VISE 0.9.8. Both had a managed 1.0.0 plugin starting with SHA-256 `09510d0a`. The package contained `8c968f195ef51c0a3b4e077e40d8504f9eb2f91e3499a274bfb7162da740d379`.

- Installed the new plugin and forced process exit before the final receipt rename during rollback, upgrade and removal. Used guided setup to finish each operation. A second rollback after the first recovery left the older plugin intact. Restoring after removal matched the ZIP byte for byte.
- All 158 checked files in each copied data and user profile matched their original hashes after these operations. After gameplay we made a new hash list for the Bogdy copy. All 158 files matched after removal and again after restoring the packaged plugin. The separate source check matched all 83 files across the original game data and save locations.
- [Installer regression tests](../vodka/asi/tests/installer.py) also cover interrupted legacy receipts, changed files, conflicting plugins and cancellation. Run `python3 vodka/asi/tests/installer.py`. Native Windows, third-party managers and power loss remain untested.

## Recording in Bogdy

The [experimental Bogdy build](compatibility.md#bogdy) ran under Proton with frame generation off. The first launch showed a white window for about 37 seconds without plugin startup or relay listeners. The last observed engine log entry mentioned `XMemVirtualAlloc`. We stopped the attempt. The cause is unknown. A retry in the same copied profile reached gameplay and logged positional touch, `iFruit 1.0.0 ready` and a virtual SDL3 gamepad.

Both phones ran separate build 38 previews paired with the packaged embedded relay through desktop setup. The harness supplied the QR payload directly. We checked Wi-Fi routes, both active connections and empty ADB forward and reverse lists. Fold7 used wireless ADB and REDMAGIC used USB for instrumentation.

Both phones recorded the same moving game camera during two 54-second horizontal sweeps at JPEG quality 62. The first used the Record button and the second used Android Volume Down events injected through ADB. Optical QR scanning and a physical button press still need separate checks.

| Phone | Gaps over 250 ms in two originals | Gaps over 250 ms in two PC copies | Longest original gap | Longest copy gap |
| --- | ---: | ---: | ---: | ---: |
| Fold7 | 38 | 1 | 555.64 ms | 263.88 ms |
| REDMAGIC | 47 | 1 | 493.09 ms | 263.88 ms |

All eight silent 512 × 512 H.264 files matched handset hashes, decoded completely and showed motion. The optional [PC copy](camera-stop.md) captured the game feed before delivery to the phone. Both copies had a 263.88 ms gap in the second sweep. These paired observations share a source. They measure recording cadence and cannot establish a change in live display latency or identify the cause of a stall.

[Per-file measurements](bogdy-install.csv) use [the clip checker](../scripts/benchmark/clips.py) with `--motion`. Motion counts adjacent 32 × 32 grayscale thumbnails with mean absolute change over three levels. The availability column gives seconds from the end of the stop commands until polling saw the file, with roughly one second of polling uncertainty. The final column gives the relay time recovered at the end of each copy in microseconds. The preview apps and temporary handset videos were removed after verification.

## Windows names and redirected output

**December 28, 2026 · local 1.0.0 preview, Android build 46.** The VISE ZIP contains an updated installer and instructions. Its ASI is byte-identical to the earlier build 46 package.

If setup reports an **ambiguous** name, close the game and inspect the folder named in the message. On Linux, `Plugins` and `plugins` can coexist. Back up both outside the runner. Check the launcher’s active folder before moving an extra copy. Keep the installer receipt with its backups. Run **status** again before making a change. A single mixed-case folder needs no renaming.

The earlier installer on Linux missed `Scripts/ifruit_companion_helper.luau` in both test profiles. The same ZIP caught the conflict under Windows Python on Wine. The updated installer uses the on-disk spelling of each unique match, including profiles, plugin, installer receipt, lock and backups. It checks again after confirmation and under the installer lock. The check applies to installer-controlled paths within the folder you select. You still need to select the correct runner directory.

A separate test redirected Windows output using code page 1252. In a folder named `Тест игры`, the earlier installer reported a character encoding failure **after** installing the ASI. If that happened to you, run **status** before retrying. The updated installer escapes unprintable log characters and keeps the original path for file operations. Status, rollback, install, removal and restore completed in that folder.

### Extracted package checks

We used four new folders with copies of the two [documented runner builds](compatibility.md#local-build-identities-at-commit-1e890ab), their existing managed plugins, VISE 0.9.8 and copied data. The Windows interpreter ran in its own Wine 11.23 prefix. No runner was launched for this installer test.

| Interpreter | Runner copy | Conflict detected | Interrupted changes resumed | Data and settings verified |
| --- | --- | --- | ---: | ---: |
| Linux Python | Stock Vodka | Yes | 3/3 | 158/158 |
| Linux Python | Bogdy VIctory AMD | Yes | 3/3 | 158/158 |
| Windows CPython 3.12.15 under Wine | Stock Vodka | Yes | 3/3 | 158/158 |
| Windows CPython 3.12.15 under Wine | Bogdy VIctory AMD | Yes | 3/3 | 158/158 |

For each copy we first checked that status, install and rollback rejected the conflicting script without replacing the plugin or receipt. After moving the test conflict outside the folder, we changed the case of the runner, manifest, SDL library, directories, plugin and receipt. Guided setup upgraded the existing plugin in place. We then forced exit after each file change but before committing the final receipt for rollback, upgrade and removal. Guided setup finished all three. Repeating a completed rollback left the old version intact. A final restore matched the packaged plugin, with just one matching ASI in the folder.

Run `python3 vodka/asi/tests/installer.py` on Linux or `py -3 vodka/asi/tests/installer.py` on Windows. These tests create their own temporary folders. Linux passed all 22. Windows Python under Wine passed 20 and skipped two cases that require a filesystem capable of holding duplicate names that differ only by case. Native Windows, third-party mod manager upgrades and power loss remain unverified.
