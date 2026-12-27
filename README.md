# Drone Tracker - portable version

Find and follow drones in your own videos, on a normal Windows PC.

You choose a video. The program draws a box and an ID number around every drone it finds, and saves a new video
plus a text file with the drone positions.

It runs **MMA-SORT**, the tracker from the research paper
*"A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles"*
([arXiv 2511.18344](https://arxiv.org/abs/2511.18344)).

> **Which version is this?** This is the **portable version**: a small installer. `INSTALL.bat` downloads everything
> (Python, ffmpeg, Git, the authors' code and the model files) into **one folder that you choose**, and changes nothing
> else on the PC.
> For most people the [installed version](https://github.com/ShlomiGanon/drones_tracker/tree/installed-version) is easier: it has one window
> with buttons for everything.

**Choose the portable version when** you want everything in one folder that you can delete in one go, or when the PC
clears drive C: at every restart and has another drive that is not cleared.

---

## Quick start

1. **[Download the ZIP](https://github.com/ShlomiGanon/drones_tracker/archive/refs/heads/main.zip)** and extract
   it (right-click > **Extract All...**).
2. Double-click **`INSTALL.bat`** and choose a folder. The default, `C:\`, creates `C:\mmuav_portable`.
3. Answer the questions (the suggested answers are fine) and wait about 15-25 minutes.
4. Open `C:\mmuav_portable` and double-click **`RUN_VIDEO.bat`** to track a video.

No GitHub account, no administrator rights and no typing are needed.

---

## Contents

1. [What you need](#1-what-you-need)
2. [Get the installer](#2-get-the-installer)
3. [Install](#3-install)
4. [Track a video](#4-track-a-video)
5. [Your results](#5-your-results)
6. [Saving results before a restart](#6-saving-results-before-a-restart)
7. [Fixing common problems](#7-fixing-common-problems)
8. [Moving, updating or removing](#8-moving-updating-or-removing)
9. [What is in the folders](#9-what-is-in-the-folders)
10. [For the project owner](#10-for-the-project-owner)
11. [Credits](#11-credits)

---

## 1. What you need

- **Windows 10 or 11, 64-bit.**
- **An internet connection.** The installer downloads about 3.5 GB with an NVIDIA card (about 4 GB for the RTX 50
  series, about 1 GB without a card).
- **At least 15 GB of free disk space** in the place you choose. The installer checks this. About 7 GB stay in use.
- **Recommended: an NVIDIA graphics card.** Without one everything still works, but tracking is very slow.

You do **not** need to install Python, ffmpeg or Git yourself.

**Which videos can it use?**

| Input | Needed? | What it is |
|---|---|---|
| **RGB video** | required | a normal colour video (mp4, avi, mov or mkv) |
| **IR video** | optional | a thermal camera video of the same flight |
| **EVENT input** | optional | rendered "event camera" frames of the same flight, as a video or a folder of images (rare) |

---

## 2. Get the installer

**Option A - Download as a ZIP (easiest)**

1. Open the [project page](https://github.com/ShlomiGanon/drones_tracker). The branch button near the top-left
   must say **main**.
2. Click the green **Code** button, then **Download ZIP**.
3. Right-click the downloaded file and choose **Extract All...** Do not start `INSTALL.bat` from inside the ZIP.

**Option B - With Git**

```bat
git clone -b main --single-branch https://github.com/ShlomiGanon/drones_tracker.git C:\drone-tracker-installer
```

Below, this folder is called the **installer folder**. Keep it: `SAVE_RESULTS.bat` copies your results into it.

---

## 3. Install

1. Double-click **`INSTALL.bat`** in the installer folder.
   - If a blue **"Windows protected your PC"** box appears, click **More info**, then **Run anyway**.
   - If an **"Open File - Security Warning"** box appears, click **Run**.
2. **Choose the install folder.** A folder called `mmuav_portable` is created inside the one you pick, so `C:\` gives
   `C:\mmuav_portable`. The path must have **no spaces**, **only English letters**, and **not the letters "rgb"**.
   It must not be inside the installer folder.
3. **Answer two questions:**

   | Question | Suggested answer |
   |---|---|
   | "Install evaluation toolkit?" | **No**, unless you want to score results against the official test answers |
   | "Copy the master's data\input to the install folder?" | **Yes** (it is your own videos, if you put any there) |

4. **Wait about 15-25 minutes.** The black window shows the progress. You do not need to type anything. The installer
   - downloads its own Python, ffmpeg and Git into the install folder, and checks each file,
   - downloads the authors' code at a fixed version and checks every file,
   - downloads the 5 model files (about 445 MB) and checks each one,
   - installs the AI libraries that match your graphics card,
   - tests everything by tracking a tiny made-up video.
5. **One last question** comes near the end: "Install Claude Code (CLI)?" It is an optional AI assistant that needs a
   Claude account. Click **No** if you don't need it.
6. A window says **"Installation finished"**. The black window shows **`INSTALL: PASS`**.

---

## 4. Track a video

1. Open the install folder (for example `C:\mmuav_portable`) and double-click **`RUN_VIDEO.bat`**.
2. Three windows open, one after the other:

   | Window | What to do |
   |---|---|
   | Step 1 of 3: RGB video | Choose your video. This one is required. |
   | Step 2 of 3: IR video | Choose the thermal video, or click **Cancel** to skip. |
   | Step 3 of 3: EVENT video | Choose it, or click **Cancel** to skip. You are then asked about a folder of images; click **No**. |

3. A summary window asks **"Start tracking?"** Click **Yes**.
4. The progress is in the black window. When it ends, a window says **"Tracking finished"** and shows the folder with
   your results.

**Always use the `.bat` files in the install folder itself.** The ones inside its `repo` folder skip the private Python
and may set up a second one.

**Tip:** put your videos in `data\input` in the install folder. The windows open there first.

---

## 5. Your results

Every run gets its own folder in `data\output` in the install folder, named after the video, for example
`C:\mmuav_portable\data\output\my_flight_rgb_defconv\`. Existing folders are never overwritten.

| File | What it is |
|---|---|
| `tracked_rgb_defconv.mp4` | your video with a box and an ID number on every drone |
| `tracks_rgb_defconv.txt` | the drone positions as text: `frame, id, x, y, width, height, score, ...` |
| `tracked_ir_...` / `tracks_ir_...` | the same for the IR video (only if you gave one) |
| `inputs.txt` | which files were used, and the settings |
| `run_log.txt` | everything that was printed during the run |

The text files hold positions for frames 1, 21, 41, ... (every 20th frame). This is how the authors' code works.
The videos show every frame.

More details: [docs/README_RUN.md](docs/README_RUN.md).

---

## 6. Saving results before a restart

Some PCs, for example in computer labs, clear drive C: at every restart. There you have two choices:

- **Install on a drive that is not cleared**, for example `D:\`. Then everything stays, and you install only once.
- **Install on C:** and keep the installer folder on a drive that is not cleared. Before you shut down, double-click
  **`SAVE_RESULTS.bat`** in the install folder. It lists your result folders and asks which ones to copy into
  `data\output` in the installer folder. Type `A` for all new ones. After the restart, run `INSTALL.bat` again.

On a normal PC you can ignore this section.

---

## 7. Fixing common problems

| What you see | What to do |
|---|---|
| "PowerShell is not allowed to run script files on this PC" | The administrator of the PC blocks scripts. Use the [installed version](https://github.com/ShlomiGanon/drones_tracker/tree/installed-version), or ask the administrator. |
| "the install path must not contain spaces" / "must be ASCII-only" / "must not contain 'rgb'" | Choose a simple folder such as `C:\`. |
| "the install folder must not be inside the master" | Choose a folder outside the installer folder. |
| "not enough free space" | Free some space, or choose another drive. 15 GB are needed. |
| "...already exists and is not empty" | An earlier install is there. Save its results, delete the `mmuav_portable` folder, and run `INSTALL.bat` again. |
| "could not download ..." / "pip install failed" | Usually a short internet problem. Delete the unfinished `mmuav_portable` folder and run `INSTALL.bat` again. |
| "durations differ by ..." | An IR or EVENT input must be of the same flight and at most 2 seconds longer or shorter than the RGB video. |
| "The master is not reachable" (`SAVE_RESULTS.bat`) | The installer folder was moved or deleted. Copy the folders from `data\output` yourself. |
| "CUDA out of memory" | Close other programs that use the graphics card, and try again. |
| Tracking is very slow | Without an NVIDIA graphics card this is normal. |
| Anything else | Look at `install_log.txt` in the install folder, or at `run_log.txt` in the results folder. |

---

## 8. Moving, updating or removing

- **Moving:** do not move the install folder after the installation, because Python remembers its place. Install again
  in the new place instead.
- **Updating or repairing:** save your results, delete `mmuav_portable`, and run `INSTALL.bat` again.
- **Removing:** save your results and delete `mmuav_portable`. Nothing else was changed on the PC, unless you also
  installed Claude Code, which is installed for your Windows user.

---

## 9. What is in the folders

**The installer folder** (this branch):

```text
INSTALL.bat          <- double-click this to install
README.md            this guide
install/             the installer, the list of downloads with their fingerprints, backup copies of the authors' code
overlay/repo/        our own files: the Windows adapter, the scripts and the model file fingerprints
docs/                more detailed documents and the paper
data/input/          put videos here if you want them copied to the install folder
data/output/         results that SAVE_RESULTS.bat copied back
logs/                copies of the install logs
PORTABLE_PLAN.md     background: how this version was planned (you don't need it)
```

**The install folder** (made by `INSTALL.bat`, for example `C:\mmuav_portable`):

```text
RUN_VIDEO.bat        <- double-click this to track a video
SAVE_RESULTS.bat     copies results back to the installer folder
CLAUDE.bat           opens Claude Code (only if you installed it)
data/input/          put your videos here
data/output/         results, one folder per run
docs/                the documents
repo/                the authors' code, our files and the model files
tools/               the private Python, ffmpeg and Git
install_log.txt      what the installer did
```

More reading in `docs/`:
[README_RUN.md](docs/README_RUN.md) (all run options and details),
[GUIDE.md](docs/GUIDE.md) (the paper and the method),
[ADAPTER.md](docs/ADAPTER.md) (how the Windows adapter works),
[RUN_STEPS.md](docs/RUN_STEPS.md) (a checklist, and the manual way).

**Advanced - command line:**

```bat
INSTALL.bat D:\ -NoEvaluation -CopyInput no -ClaudeCode no
C:\mmuav_portable\RUN_VIDEO.bat --help
```

The first line installs into `D:\mmuav_portable` without asking anything.

---

## 10. For the project owner

The installer downloads the 5 model files from the release
[`weights-v1`](https://github.com/ShlomiGanon/drones_tracker/releases/tag/weights-v1) of this project. The installed
version uses the same release, so do not delete it or its tag. The address is `base_url` in the `[weights]` section of
`install/external_tools.lock`, and the fingerprints are in `overlay/repo/checksums.txt`.

If a `weights\` folder with the files stands next to `INSTALL.bat`, the installer copies them from there and downloads
nothing.

---

## 11. Credits

The tracking method, code and model files are by the paper's authors
(T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler). Their code is published under the Apache License 2.0 at
https://github.com/JJGU2291/MM-UAV-Benchmark.
