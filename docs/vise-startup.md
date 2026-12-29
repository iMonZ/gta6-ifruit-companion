# Checking a blank startup on Vodka and Bogdy

If the window stays blank, run the following from the extracted VISE ZIP. Use the folder that contains the runner EXE and `vise.log`. A manually installed plugin is fine. The game can keep running during this check.

- On Windows run `py -3 install.py diagnose "C:\Games\Your runner"`.
- On Linux or Proton run `python3 install.py diagnose "/path/to/runner"`.

Compare the displayed UTC modification time with your launch. Keep the raw log private. The command prints selected results without copying game paths or arbitrary log lines into the report. Its exit code only tells you whether the command ran. **A report cannot confirm a live game, connection or pairing.**

| What the last recorded launch shows | What you can do |
| --- | --- |
| The log ends at map sprite setup | If the screen stays blank, save the log locally before another launch replaces it. Close the game and retry once with the same settings. Keep your pairing and saves. |
| VISE finished scanning plugins without confirming iFruit | Check the launcher profile, active plugins folder and whether the manager enabled iFruit. |
| iFruit initialization failed | Check the reported stage, runner version and conflicting plugins in the [installation guide](../vodka/asi/INSTALL.md#troubleshooting-and-removal). |
| VISE loaded iFruit, gamepad readiness unconfirmed | Wait for Story Mode, then check again. Touch support, plugin loading and controller readiness have separate log messages. |
| No usable log or incomplete startup | Check the folder and log level, then retry after loading finishes. A missing marker alone does not establish a failure. |

Only the last startup header within the final 4 MiB of a regular log file is used. A newer iFruit host entry supersedes earlier readiness messages. A changing file, missing header, incomplete line, duplicate name or link can prevent diagnosis. The installer also shows the report during **status** and guided setup after the installation checks succeed. Close the game for those commands. They warn about old logs when the plugin is absent or newer than the log. File times alone cannot identify which build ran.

## What happened in the game

**A later stock Vodka launch stalled at map sprite setup and succeeded on retry.** During the [REDMAGIC control study](control-redmagic.md), the private Proton game process still had VISE mapped after a minute. The iFruit ASI was absent from its mappings. The packaged diagnosis of the saved RAM log reported map sprite setup with no confirmed iFruit load. The next launch with the same settings loaded the plugin and reached gameplay. This locates the interruption before iFruit loaded in that process. It does not identify the cause.

### Earlier startup comparison

Two earlier [launches during the input tests](selection-wake.md#setup-and-controls) ended their logs at `game ui map sprites: ready`, one per runner. **Neither stall recurred in 16 follow-up launches.** The last message identifies where logging stopped. It cannot identify the cause or rule out another stall.

| Runner | Plugin present, scans completed | Plugin absent, scans completed | First observed scan completion with plugin | Without plugin |
| --- | ---: | ---: | ---: | ---: |
| Stock Vodka 0.9.0-rc.2 | 2/2 | 6/6 | 3.4–4.0 s | 3.4–6.2 s |
| Bogdy VIctory AMD fac3da1a | 2/2 | 6/6 | 4.0–4.4 s | 3.6–5.2 s |

The [observations in launch order](vise-startup.csv) time the first appearance of each message, sampled about every 200 ms starting just after requesting game startup. Multiple events can fall in one sample. These times exclude profile preparation and cannot measure the plugin's own execution time. The groups are small and uneven. Packaging and other host work overlapped later controls, so comparing their speed would be misleading.

1. Use isolated copies of each runner, a warm cache, a separate Proton prefix and copied saves. These runs used retail 1.0.2.1, VISE 0.9.8, Proton Experimental, an RX 7900 XTX and a headless 1920 × 1080 Sway session. Frame generation was off. Stock used `single_queue` and Bogdy used `pipeline_library_app_cache` for VKD3D. The local model was paused during each batch.
2. For each runner reverse the order of the enabled and disabled launches in the second pair. Follow with four more disabled starts per runner. Keep the same five other ASIs in each runner. Use the packaged plugin with SHA-256 prefix `0555e27c99a468ce` in enabled copies. Keep it outside the plugin directory in controls. Disable automatic relay startup and browser opening. No handset or Wi-Fi traffic is needed.
3. Watch a fresh log in RAM for the startup header, sprite setup, filter hooks, iFruit load and plugin directory completion. Stop observing six seconds after that last message or at 75 seconds. Check the mapped files of the process containing `vise_core.dll` before closing the private session. The ASI was mapped in all four enabled runs and absent from all 12 controls. An empty load time means no iFruit load entry.
4. Verify the original runner files and saves after the batch. All 108 tracked save files and both sets of plugin, proxy and VISE core hashes matched. The local model responded to its health check after restoration.

This experiment stops before normal play. It does not exercise cold caches, automatic relay startup, free roam, gamepad input or phone performance.

## Checking the extracted package

Linux Python and Windows CPython 3.12.15 under Wine produced identical reports for all 20 game logs. The two original stalls stopped at sprite setup. Both successful retries showed gamepad readiness. The four short enabled starts showed a loaded plugin and positional touch with gamepad readiness still unconfirmed. All 12 controls showed a completed scan without a confirmed iFruit load.

On each platform we tested copied managed profiles for both runners. A conflicting script blocked **status** while **diagnose** still worked. After moving the fixture aside we cancelled guided setup, installed the packaged build, verified the old-log warning and rolled back. All four previous plugins matched byte for byte. Each copy retained all 158 checked game data and local profile files.

Repeat the [installer regression tests](../vodka/asi/tests/installer.py) with `python3 vodka/asi/tests/installer.py`. All 31 passed on Linux. Under Wine 28 passed and three filesystem-specific tests were skipped. Native Windows and mod-manager installation still need separate checks.
