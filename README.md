# Drone Tracker

Find and follow drones in your own videos, on a normal Windows PC, using windows and buttons only.

You choose a video. The program draws a box and an ID number around every drone it finds, and saves a new video
plus a text file with the drone positions.

It runs **MMA-SORT**, the tracker from the research paper
*"A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles"*
([arXiv 2511.18344](https://arxiv.org/abs/2511.18344)).

> **Which version is this?** This is the **installed version** (branch `main`): you download the project, and
> `START.bat` downloads and installs what you choose on this PC.
> There is also a [portable version](https://github.com/ShlomiGanon/drones_tracker/tree/portable-version): one folder
> that holds everything, Python included, and works without the internet after it was made.

---

## Quick start

1. **[Download the ZIP](https://github.com/ShlomiGanon/drones_tracker/archive/refs/heads/main.zip)** and extract it
   (right-click > **Extract All...**).
2. Move the extracted folder to `C:\` and rename it to **`drone-tracker`**, so that you have
   `C:\drone-tracker\START.bat`.
3. Double-click **`START.bat`**. A window with buttons opens.
4. Click **Install Dependencies**, then **Install**. The first time takes about 15-30 minutes.
5. Click **Track Drones in a Video** and choose your video.

No GitHub account and no typing are needed. Administrator rights are needed only if the Microsoft Visual C++ runtime is
missing on the PC.

---

## Contents

1. [What you need](#1-what-you-need)
2. [Get the project](#2-get-the-project)
3. [Install Dependencies](#3-install-dependencies)
4. [Using the main window](#4-using-the-main-window)
5. [Your results](#5-your-results)
6. [Repeating the experiments](#6-repeating-the-experiments)
7. [Getting the model files](#7-getting-the-model-files)
8. [Fixing common problems](#8-fixing-common-problems)
9. [Moving or removing the program](#9-moving-or-removing-the-program)
10. [What is in this folder](#10-what-is-in-this-folder)
11. [For the project owner](#11-for-the-project-owner)
12. [Credits](#12-credits)

---

## 1. What you need

- **Windows 10 or 11, 64-bit.**
- **An internet connection** for the installation. It downloads about 3-4 GB.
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
   | Python 3.10 | Runs the program. The official installer, only for your Windows user. The project gets its own Python folder (`.venv`). | 28 MB |
   | Microsoft Visual C++ runtime | Windows files that PyTorch needs. Most PCs already have them. If not, Windows asks for permission: click **Yes**. | 25 MB |
   | PyTorch and the Python packages | The AI library that matches your graphics card, and the other packages. **The longest step.** | 2.5 GB with an NVIDIA card, 3.3 GB for the RTX 50 series, 0.3 GB without a card |
   | ffmpeg | Reads and writes the videos. | 115 MB |
   | Model files | The trained detector and tracker, see [section 7](#7-getting-the-model-files). | 445 MB |

   These are **optional and not required**. Tick them only if you want them:

   | Part | What it is for | Size |
   |---|---|---|
   | Evaluation toolkit | The official answers of the MM-UAV test set, for **Score Results** and **Repeat the Experiments**. | 130 MB |
   | filterpy | A Python package of the OC-SORT tracker, for **Repeat the Experiments**. | 1 MB |
   | Claude Code | An AI assistant that can explain this project. Needs a Claude account. | about 320 MB |

4. Click **Install** and confirm. Nothing is installed before that. At the end a window lists what was installed and
   what failed, and the program tracks a tiny made-up video to prove that it works.

You can open the checklist again at any time, to add a part or to repair one.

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
.venv\Scripts\python.exe -m mmuav_eval.experiments plan --seqs 0335
.venv\Scripts\python.exe -m mmuav_eval.experiments run --seqs 0335
```

All settings, the scripts of our runs and what each table row means:
[experiments/mmuav_comparison/README.md](experiments/mmuav_comparison/README.md).

---

## 7. Getting the model files

The 5 model files (the "brain" of the tracker, about 445 MB) are too big for normal Git, so they are attached to the
[`weights-v1` release](https://github.com/ShlomiGanon/drones_tracker/releases/tag/weights-v1) of this project.
`START.bat` looks for them in this order, and checks the size and fingerprint (SHA256) of every file:

1. **Already in `repo\weights`?** Then nothing is downloaded.
2. **Visible on GitHub without a login?** Then they are downloaded. This is the normal case, and you do nothing.
3. **Otherwise a window asks you to choose.** You will only see it if GitHub does not answer, for example after many
   downloads from the same network in one hour:
   - **Yes** = get the files from the authors' page. Their Google Drive folder opens in your browser. Download the
     files listed in the window, put them anywhere inside `repo\weights`, and click **OK**. Every correct file is
     moved to its place.
   - **No** = use a GitHub token, as described below.
   - **Cancel** = stop. Click **Install Dependencies** later to try again.

### Getting your GitHub token

**Most people never need this.** A token is a long password-like code that tells GitHub who you are.

1. Sign in to GitHub and open
   [github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new).
2. Give it a name, for example `drone tracker`, and choose when it expires.
3. Under **Repository access**, choose **Public repositories**. No other permission is needed.
4. Click **Generate token** and copy the code. It starts with `github_pat_` and is shown only once.
5. Paste it into the **"GitHub token needed"** window and click **OK**.

If you agree to save it, the token is stored encrypted in `github_token.dat`. Only your Windows user on this PC can
read it, and it is never uploaded to Git. To forget it, delete that file.

---

## 8. Fixing common problems

| What you see | What to do |
|---|---|
| "This project cannot run from its current folder" | Move the whole project folder to `C:\drone-tracker` and start `START.bat` again. |
| "...START.bat was opened from inside a ZIP file" | Right-click the ZIP > **Extract All...**, then use the extracted folder. |
| "... cannot start, because this is missing" | Click **Install Dependencies**, tick the parts that the window named, and click **Install**. |
| "Could not download ..." | Check the connection (and any company or college proxy), then click **Install Dependencies** again. |
| "The ... missing model file(s) cannot be downloaded from GitHub without a login" | Click **Cancel**, wait an hour and click **Install Dependencies**. Or click **Yes** and take the files from the authors' page ([section 7](#7-getting-the-model-files)). |
| "Installing the packages failed" | Usually a short internet problem or a full disk. Free some space, then click **Install Dependencies**. |
| "Test run: ..." under "Failed" | Click **Install Dependencies** once. If it fails again, look at the newest file in the `logs` folder. |
| "The tracker could not use the chosen video(s)" | The reason is in the black window. An IR or EVENT input must be of the same flight and at most 2 seconds longer or shorter than the RGB video. |
| Tracking is very slow | Without an NVIDIA graphics card this is normal. With one, update the NVIDIA driver and click **Install Dependencies**. |
| A window seems to be missing | It may be hidden behind another window. Look at the taskbar. |
| Anything else | Look at the newest file in the `logs` folder. |

---

## 9. Moving or removing the program

- **Moving it:** close the program, move the whole folder, delete the `.venv` folder in it, and use
  **Install Dependencies** again. The model files and your results stay.
- **Removing it:** copy what you want to keep from `data\output`, then delete the project folder. If the program
  installed Python 3.10 and nothing else uses it, remove it in Windows **Settings > Apps**.

---

## 10. What is in this folder

```text
START.bat            <- double-click this. The only file you need to run.
README.md            this guide
NOTICE.md            credits and licenses
requirements.txt     the Python packages
requirements-experiments.txt   filterpy, only for the experiments
setup/               settings and file fingerprints that START.bat reads
  config.txt           GitHub project, release tag, download addresses
repo/                the tracker: the authors' code (unchanged) + our Windows adapter
  mmuav_adapter/       makes the authors' code run on Windows (no authors' file is changed)
  scripts/             run_video.py (the tracking program) and checks
  checksums.txt        fingerprints of the 5 model files
  weights/             the model files            (from Install Dependencies, not in Git)
  evaluation/          the optional scoring tool  (from Install Dependencies, not in Git)
mmuav_eval/          the programs behind the MM-UAV buttons: runs, comparison, ablation, scores
experiments/         instructions, scripts and settings of our comparison and ablation runs
docs/                more detailed documents
data/input/          put your videos here                       (not in Git)
data/output/         results, one folder per run                (not in Git)

Made on your PC (never in Git):
.venv/               the project's own Python
tools/ffmpeg/        the video tool (only if it was not already on your PC)
logs/                log files
github_token.dat     a saved token (encrypted), only if you used one
```

More reading in `docs/`:
[README_RUN.md](docs/README_RUN.md) (all run options and details),
[GUIDE.md](docs/GUIDE.md) (the paper and the method),
[ADAPTER.md](docs/ADAPTER.md) (how the Windows adapter works),
[PAPER_INFO.md](docs/PAPER_INFO.md) (facts and sources about the paper).

**Advanced - command line:** after the installation, you can also run the tracker directly from the project folder:

```bat
.venv\Scripts\python.exe repo\scripts\run_video.py --help
```

---

## 11. For the project owner

The model files must stay attached to the release **`weights-v1`**, with exactly these names. Both versions of the
project download them from there, so do not delete the release or its tag.

| File name on the release | Size |
|---|---|
| `pretrained__multi_uav-ir.t7` | 14.5 MB |
| `pretrained__multi_uav-rgb.t7` | 14.5 MB |
| `YOLOX_outputs__yolox_s_2_def-tuning-fusion-head__best_ckpt.pth.tar` | 107.7 MB |
| `YOLOX_outputs__yolox_s_2_stn-tuning-fusion-head__best_ckpt.pth.tar` | 185.2 MB |
| `YOLOX_outputs__yolox_s_2_stream__best_ckpt.pth.tar` | 143.7 MB |

The rule for the names: take the path from `repo/checksums.txt`, remove `weights/`, and replace every `/` with `__`.

**To replace the model files:** update `repo/checksums.txt`, attach the new files to a new release (for example
`weights-v2`), and change `weights_release_tag` in `setup/config.txt`.

---

## 12. Credits

The tracking method, code and model files are by the paper's authors
(T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler). Their code is published under the Apache License 2.0 at
https://github.com/JJGU2291/MM-UAV-Benchmark. See [NOTICE.md](NOTICE.md) for details.
