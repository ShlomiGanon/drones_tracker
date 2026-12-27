# Run steps (target PC)

## Install on a PC that is wiped on boot (recommended: INSTALL.bat)

If C: is reset on every boot, nothing installed survives a restart (Python env, ffmpeg, Git, Claude Code, user settings). Keep only the master folder (e.g. `F:\article\mmuav_portable`) and install from it after every boot:

1. Double-click `INSTALL.bat` in the master folder. Choose the install folder (default `C:\` -> `C:\mmuav_portable`; ASCII-only, no spaces, no `rgb`, at least 15 GB free).
2. Answer the questions: evaluation toolkit (default No), copy `data\input` (default Yes), and at the end Claude Code (default No).
3. Wait 15-25 minutes (about 3 GB is downloaded; every file is checked against `install\external_tools.lock` and the lock files). Success: `SETUP: PASS`, `PREFLIGHT: PASS` and `INSTALL: PASS`. The log is `<install>\install_log.txt`, and a copy goes to the master's `logs\`.
4. Use the launchers in the install folder:
   - `RUN_VIDEO.bat` - track a video (same windows and options as `repo\run_video.bat`, see step 6 below).
   - `SAVE_RESULTS.bat` - copy result folders back to the master's `data\output` (shows the size; refuses if the master is too full; `-NoVideo` skips the tracked .mp4 files). **Run it before shutting down.**
   - `CLAUDE.bat` - only if Claude Code was installed. It needs a new login after every reboot.

> **Warning:** in an install made by INSTALL.bat, do **not** run `repo\setup.bat`, `repo\PREFLIGHT.bat` or `repo\run_video.bat` directly. Without the launchers' environment they may find another conda (e.g. `C:\anaconda3`) and create a second env there. Use the launchers, or re-run INSTALL.bat.

The steps below are the manual install on a normal PC.

Follow in order. Each step says what success looks like.

## 1. Get the package

The master folder no longer contains the authors' code (it is downloaded at a pinned commit on every install). Run `INSTALL.bat` once (see the first section) to assemble a complete package folder: authors' code + our files (`overlay\`) + weights (5 checkpoints, ≈ 444 MB, taken from `weights\` or downloaded from the GitHub release, checked against `checksums.txt`). The install path must be **ASCII-only**, without spaces and with **no `rgb`** in any folder name, e.g. `C:\mmuav_portable`.

Steps 2-7 describe the same checks by hand inside such an installed folder. In an INSTALL.bat install, use the launchers instead of the `repo\*.bat` files (see the warning above).

## 2. Check the GPU driver

Open a console and run:

```bat
nvidia-smi
```

Success: a table with your GPU and a line `CUDA Version: 11.8` or higher. If the command is not found, install the NVIDIA driver first. Without an NVIDIA GPU the package still runs, but on the CPU and very slowly.

## 3. Install Miniconda and ffmpeg

- **Miniconda** (Python): https://docs.anaconda.com/miniconda/ – install "just for me" with the default folder.
- **ffmpeg**: in a console run `winget install Gyan.FFmpeg`, or download a build from https://www.gyan.dev/ffmpeg/builds/ and add its `bin` folder to PATH.

Open a **new** console afterwards so the new PATH is used. Check with `ffmpeg -version`.

## 4. Run setup

Double-click `repo\setup.bat`, or run it from a console.

It detects the GPU, creates the conda environment `mmuav` (Python 3.10, conda-forge channel), installs the matching PyTorch build (CPU / cu118 / cu121 / cu124, or cu128 for RTX 50-series) and the other packages, and runs the self-test for both checkpoints. Internet access is needed. The first run takes several minutes.

Success: the last line is `SETUP: PASS`.

## 5. Run the preflight

Double-click `repo\PREFLIGHT.bat`.

It runs nvidia-smi, the Python check, setup, the self-test, and one tiny tracking run on a synthetic 2-second video with the real detector.

Success: the summary shows `PASS` for every step and the last line is `PREFLIGHT: PASS`. The log and the test run are in `data\output\preflight\`.

## 6. Track your video

Double-click `repo\run_video.bat`.

1. Window 1: choose the **RGB** video (required).
2. Window 2: choose the **IR** video, or Cancel.
3. Window 3: choose the **EVENT** video, or Cancel. After Cancel you are asked whether to use a folder of event images instead.
4. Check the summary in the confirmation window and click **Yes**.

The console shows the progress. Success: the last line is `DONE in … s. Results: …` and a message box says where the results are.

## 7. Find the results

`data\output\<video name>_<mode>_<variant>\`

- `tracked_rgb_defconv.mp4`: the RGB video with the track boxes and IDs. With an IR input there is also `tracked_ir_defconv.mp4`.
- `tracks_rgb_defconv.txt` (and `tracks_ir_defconv.txt`): the track results (MOT format, every 20th frame, as in the paper's protocol).
- `inputs.txt`, `run_log.txt`: what was run and the full log.

## If something fails

| Symptom | Fix |
|---|---|
| `nvidia-smi` not found | Install / update the NVIDIA driver; or accept the slow CPU mode |
| `SETUP: FAIL` at package installation | Check internet access and free disk space; run `setup.bat` again |
| `neither conda nor Python 3.10-3.12 … was found` | Install Miniconda (step 3), open a new console, run `setup.bat` again |
| `ffmpeg: NOT FOUND` | Install ffmpeg (step 3) and open a **new** console |
| `The Python environment was not found` from run_video.bat | Run `setup.bat` first |
| `the package path is not usable …` | Move the package to an ASCII-only path without `rgb` in it (step 1) |
| `REFUSED: durations differ by … s` | The RGB / IR / EVENT inputs are not the same recording (they may differ by at most 2 s) |
| `CUDA out of memory` | Close other GPU programs and run again; as a last resort `--device cpu` (slow) |
| self-test FAIL `missing weight files` | Re-run INSTALL.bat (it copies the master's `weights\`, or downloads the files from the GitHub release when that folder is missing, and checks them against `checksums.txt`); in an install, check with `scripts\check_checkpoints.py` |

More detail: [README_RUN.md](README_RUN.md) (Troubleshooting).
