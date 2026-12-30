# Drone Tracker

Find and follow drones in your own videos, on a normal Windows PC, using windows and buttons only.

You choose a video. The program draws a box and an ID number around every drone it finds, and saves a new video
plus a text file with the drone positions.

It runs **MMA-SORT**, the tracker from the research paper
*"A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles"*
([arXiv 2511.18344](https://arxiv.org/abs/2511.18344)).

> **Which version is this?** This is the **installed version** (branch `main`): you download the project, and
> `START.bat` downloads and installs what you choose on this PC.
> There is also a [portable version](https://github.com/ShlomiGanon/drones_tracker/tree/portable-version): its installer
> puts this same project and all installation files into one folder, which then works without the internet. In such a
> folder, skip section 2: nothing has to be downloaded any more.

---

## Quick start

1. **[Download the ZIP](https://github.com/ShlomiGanon/drones_tracker/archive/refs/heads/main.zip)** and extract it
   (right-click > **Extract All...**).
2. Move the extracted folder to `C:\` and rename it to **`drone-tracker`**, so that you have
   `C:\drone-tracker\START.bat`.
3. Double-click **`START.bat`**. A window with buttons opens.
4. Click **Install Dependencies**, then **Install**. The first time takes about 10-30 minutes.
5. Click **Track Drones in a Video** and choose your video.

No GitHub account, no administrator rights and no typing are needed. Everything stays inside the project folder.

---

## Contents

1. [What you need](#1-what-you-need)
2. [Get the project](#2-get-the-project)
3. [Install Dependencies](#3-install-dependencies)
4. [Using the main window](#4-using-the-main-window)
5. [Your results](#5-your-results)
6. [Repeating the experiments](#6-repeating-the-experiments)
7. [Fixing common problems](#7-fixing-common-problems)
8. [Moving or removing the program](#8-moving-or-removing-the-program)
9. [What is in this folder](#9-what-is-in-this-folder)
10. [For the project owner](#10-for-the-project-owner)
11. [Credits](#11-credits)

---

## 1. What you need

- **Windows 10 or 11, 64-bit.**
- **An internet connection** for the installation. It downloads about 3-4 GB. A folder made by the portable version needs none.
- **About 12 GB of free disk space.**
- **Recommended: an NVIDIA graphics card.** Without one everything still works, but tracking is very slow.

You do **not** need to install Python or anything else yourself. The button **Install Dependencies** does it for you.

**Which videos can it use?**

| Input | Needed? | What it is |
|---|---|---|
| **RGB video** | required | a normal colour video (mp4, avi, mov or mkv) |
| **IR video** | optional | a thermal camera video of the same flight |
| **EVENT input** | optional | "event camera" frames of the same flight (rare; most people do not have this) |

---

## 2. Get the project

**The folder name rule:** the tracking code only works from a folder path with **no spaces**, **only English
letters**, and **without the letters "rgb"**. A good choice is **`C:\drone-tracker`**.
(`C:\Users\Dana Cohen\Desktop\...` does not work, because of the space.) `START.bat` checks this for you.

### Option A - Download as a ZIP (easiest)

1. Open the [project page](https://github.com/ShlomiGanon/drones_tracker). The branch button near the top-left must
   say **main**. Click the green **Code** button, then
   **Download ZIP**.
2. Right-click the downloaded file and choose **Extract All...**
3. Open the extracted folder until you see `START.bat`. Move the folder that holds it to `C:\` and rename it to
   **`drone-tracker`**.

### Option B - With Git

```bat
git clone https://github.com/ShlomiGanon/drones_tracker.git C:\drone-tracker
```

---

## 3. Install Dependencies

1. Open `C:\drone-tracker` and **double-click `START.bat`**.
   - If a blue **"Windows protected your PC"** box appears, click **More info**, then **Run anyway**.
   - If an **"Open File - Security Warning"** box appears, click **Run**.
2. A black window and the main window open. **You never need to type into the black window**, it only shows what is
   happening.
3. Click **Install Dependencies**. A checklist shows every part, what it is for, and whether it is installed. What
   tracking needs is already ticked:

   | Part | What it is for | Size |
   |---|---|---|
   | Python 3.10 | Runs the program. A private copy in `tools\python`; nothing is registered in Windows. | 22 MB |
   | Microsoft Visual C++ runtime | Windows files that PyTorch needs. A private copy next to Python. | 2 MB |
   | PyTorch and the Python packages | The AI library that matches your graphics card, and the other packages. **The longest step.** | 2.5 GB with an NVIDIA card, 3.3 GB for the RTX 50 series, 0.3 GB without a card |
   | ffmpeg | Reads and writes the videos. | 110 MB |
   | Model files | The trained detector and tracker, 5 files. | 445 MB |

   These are **optional and not required**. Tick them only if you want them:

   | Part | What it is for | Size |
   |---|---|---|
   | Evaluation toolkit | The official answers of the MM-UAV test set, for **Score Results** and **Repeat the Experiments**. | 130 MB |
   | filterpy | A Python package of the OC-SORT tracker, for **Repeat the Experiments**. | 1 MB |
   | Claude Code | An AI assistant that can explain this project. Needs a Claude account and the internet. The size includes a private copy of Git, which it uses. | 380 MB |

4. Click **Install** and confirm. Nothing is installed before that. At the end a window lists what was installed and
   what failed, and the program tracks a tiny made-up video to prove that it works.

You can open the checklist again at any time, to add a part or to repair one.

**How it works:** an installation always has two steps. First the files that are missing are downloaded into the folder
`dependencies` and checked. Then they are installed from there into `tools` and `repo`. A file that is already in
`dependencies` and correct is not downloaded again, so with a full folder no internet is needed. If a file is missing or
damaged and cannot be downloaded, the window at the end names it.

> **On a PC that clears drive C: at every restart** (common in computer labs), Python and the packages are erased too.
> Copy your results out of `data\output` before you shut down. There the
> [portable version](https://github.com/ShlomiGanon/drones_tracker/tree/portable-version) is the better choice, on a
> drive that is not cleared.

---

## 4. Using the main window

Every double-click on `START.bat` opens this window. **Your own videos:**

| Button | What it does |
|---|---|
| **Track Drones in a Video** | Choose your RGB video. You are then asked whether you also have an IR video or EVENT frames; click **No** if you don't. A summary shows what will happen; click **Yes** to start. The progress is in the black window. At the end you can open the results folder with one click. |
| **Open Results Folder** | Opens `data\output` in File Explorer. |
| **Open Claude Code** | Opens the optional AI assistant in this project folder. |
| **Install Dependencies** | The checklist of [section 3](#3-install-dependencies). |

**MM-UAV test set (research):**

| Button | What it does |
|---|---|
| **Run MMA-SORT** | Runs MMA-SORT with all its parts on an MM-UAV sequence folder (with `rgb_frame`, `ir_frame` and `event_frame`), a folder of such folders, or video files. IR and EVENT can be missing. All cameras must have the same number of frames. Before the start you see what will run. |
| **Run with Selected Systems** | The same, but first you choose which parts of the tracker are on. |
| **Repeat the Experiments** | The comparison of the three trackers and the ablation, see [section 6](#6-repeating-the-experiments). |
| **Score Results** | Compares one result with the official answers of the test set (HOTA, MOTA and IDF1, from 0 to 1, higher is better). Only useful for videos *from that test set*. |

Every button first checks the parts it needs. If one is missing, a window says which one, nothing starts, and nothing is
installed: add it with **Install Dependencies**.

**Cancel** or the **X** on any window takes you back to the main window.

**Tip:** put your videos in `data\input`. The file picker opens there first.

---

## 5. Your results

Every run gets its own folder in `data\output`, named after the video, for example
`data\output\my_flight_rgb_defconv\`. Existing folders are never overwritten.

| File | What it is |
|---|---|
| `tracked_rgb_defconv.mp4` | your video with a box and an ID number on every drone |
| `tracks_rgb_defconv.txt` | the drone positions as text: `frame, id, x, y, width, height, score, ...` |
| `tracked_ir_...` / `tracks_ir_...` | the same for the IR video (only if you gave one) |
| `inputs.txt` | which files were used, and the settings |
| `run_log.txt` | everything that was printed during the run |

The text files hold positions for frames 1, 21, 41, ... (every 20th frame). This is how the authors' code works.
The videos show every frame.

**Run MMA-SORT** and **Run with Selected Systems** make a folder named after the date, the time and the parts that were on, for example
`20270105-1430_run_ALL`. It is made in `data\output`, or in the `outputs` folder next to the project if there is one.
It holds the positions for every frame (`tracks_full`), the videos and `run.json`. Scores are only calculated for
sequences of the MM-UAV test set, because only those have official answers.

More details: [docs/README_RUN.md](docs/README_RUN.md).

---

## 6. Repeating the experiments

The project compares MMA-SORT with BoT-SORT and OC-SORT on the MM-UAV test set, all three on the same detections, and
measures what each part of MMA-SORT adds (the ablation: 8 runs, each with one part off).

1. In **Install Dependencies**, also tick **Evaluation toolkit** and **filterpy**.
2. Click **Repeat the Experiments** and type the sequences: `0335` for one, `0335,0408` for several, `40` for the 40
   sequences of our first run, or `121` for the whole test set.
3. Choose everything, or only the comparison of the trackers. A summary shows what will run and how much is downloaded.

The pictures of the sequences come from [ModelScope](https://www.modelscope.cn/datasets/JinjieGu/MM-UAV), without a
login. If you stop the run, the same choice continues where it stopped. The tables are in `COMPARISON.md` and
`ABLATION.md` in the results folder.

The same without the window, from the project folder:

```bat
tools\python\python.exe -m mmuav_eval.experiments plan --seqs 0335
tools\python\python.exe -m mmuav_eval.experiments run --seqs 0335
```

All settings, the scripts of our runs and what each table row means:
[experiments/mmuav_comparison/README.md](experiments/mmuav_comparison/README.md).

---

## 7. Fixing common problems

| What you see | What to do |
|---|---|
| "This project cannot run from its current folder" | Move the whole project folder to `C:\drone-tracker` and start `START.bat` again. |
| "...START.bat was opened from inside a ZIP file" | Right-click the ZIP > **Extract All...**, then use the extracted folder. |
| "... cannot start, because this is missing" | Click **Install Dependencies**, tick the parts that the window named, and click **Install**. |
| "the file dependencies\... is missing (or damaged) and could not be downloaded" | Check the connection (and any company or college proxy), then click **Install Dependencies** again. In a folder of the portable version you can also run `INSTALL.bat` again. |
| "the installation into Python failed" | Usually a full disk. Free some space, then click **Install Dependencies**. |
| "Test run: ..." under "Failed" | Click **Install Dependencies** once. If it fails again, look at the newest file in the `logs` folder. |
| "The tracker could not use the chosen video(s)" | The reason is in the black window. An IR or EVENT input must be of the same flight and at most 2 seconds longer or shorter than the RGB video. |
| Tracking is very slow | Without an NVIDIA graphics card this is normal. With one, update the NVIDIA driver, delete the file `dependencies\pytorch_build.txt`, and click **Install Dependencies**: the PyTorch build for the card is then chosen again. |
| A window seems to be missing | It may be hidden behind another window. Look at the taskbar. |
| Anything else | Look at the newest file in the `logs` folder. |

---

## 8. Moving or removing the program

- **Moving it:** close the program and move the whole folder.
- **Saving space:** after the installation, the folder `dependencies` is not used any more (3-4 GB). If you delete it, the
  files are downloaded again when a part has to be installed again.
- **Removing it:** copy what you want to keep from `data\output`, then delete the project folder. Nothing else was changed
  on the PC.

---

## 9. What is in this folder

```text
START.bat            <- double-click this. The only file you need to run.
README.md            this guide
NOTICE.md            credits and licenses
setup/               the installation
  dependencies.json    the list of everything that can be installed: version, source, size, fingerprint
  dependencies.ps1     checks, downloads and installs what is in the list
  download.ps1         only downloads everything (used by the portable version)
repo/                the tracker: the authors' code (unchanged) + our Windows adapter
  mmuav_adapter/       makes the authors' code run on Windows (no authors' file is changed)
  scripts/             run_video.py (the tracking program) and checks
  weights/             the model files            (from Install Dependencies, not in Git)
  evaluation/          the optional scoring tool  (from Install Dependencies, not in Git)
mmuav_eval/          the programs behind the MM-UAV buttons: runs, comparison, ablation, scores
experiments/         instructions, scripts and settings of our comparison and ablation runs
docs/                more detailed documents
data/input/          put your videos here                       (not in Git)
data/output/         results, one folder per run                (not in Git)

Made on your PC (never in Git):
dependencies/        the downloaded installation files
tools/               Python, ffmpeg and the optional programs
logs/                log files
```

More reading in `docs/`:
[README_RUN.md](docs/README_RUN.md) (all run options and details),
[GUIDE.md](docs/GUIDE.md) (the paper and the method),
[ADAPTER.md](docs/ADAPTER.md) (how the Windows adapter works),
[PAPER_INFO.md](docs/PAPER_INFO.md) (facts and sources about the paper).

**Advanced - command line:** after the installation, you can also run the tracker directly from the project folder:

```bat
tools\python\python.exe repo\scripts\run_video.py --help
```

---

## 10. For the project owner

The model files must stay attached to the release **`weights-v1`**, with exactly these names. Both versions of the
project download them from there, so do not delete the release or its tag.

| File name on the release | Size |
|---|---|
| `pretrained__multi_uav-ir.t7` | 14.5 MB |
| `pretrained__multi_uav-rgb.t7` | 14.5 MB |
| `YOLOX_outputs__yolox_s_2_def-tuning-fusion-head__best_ckpt.pth.tar` | 107.7 MB |
| `YOLOX_outputs__yolox_s_2_stn-tuning-fusion-head__best_ckpt.pth.tar` | 185.2 MB |
| `YOLOX_outputs__yolox_s_2_stream__best_ckpt.pth.tar` | 143.7 MB |

**The list of dependencies is `setup/dependencies.json`.** The checklist, the checks before each button, the download and
the portable version all read it. To add a dependency or change a version, edit only that file; its first lines explain
the fields. The portable version takes it from the branch `main` the next time `INSTALL.bat` runs.

**To replace the model files:** attach the new files to a new release (for example `weights-v2`), and change their address,
size and SHA256 in `setup/dependencies.json`.

---

## 11. Credits

The tracking method, code and model files are by the paper's authors
(T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler). Their code is published under the Apache License 2.0 at
https://github.com/JJGU2291/MM-UAV-Benchmark. See [NOTICE.md](NOTICE.md) for details.
