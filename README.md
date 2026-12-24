# Drone Tracker

Find and follow drones in your own videos, on a normal Windows PC, using point-and-click windows only.

This project runs **MMA-SORT**, the drone tracker from the research paper
*"A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles"*
([arXiv 2511.18344](https://arxiv.org/abs/2511.18344)). You give it a video. It draws a box and a number
around every drone it finds, and saves a new video plus a text file with the drone positions.

It can use:

| Input | Needed? | What it is |
|---|---|---|
| **RGB video** | required | a normal colour video (mp4, avi, mov or mkv) |
| **IR video** | optional | a thermal camera video of the same flight |
| **EVENT input** | optional | "event camera" frames of the same flight (rare; most people do not have this) |

---

## Contents

1. [What you need](#1-what-you-need)
2. [Get the project](#2-get-the-project)
3. [Getting the model files](#3-getting-the-model-files)
4. [First start: the one-time setup](#4-first-start-the-one-time-setup)
5. [Using the main window](#5-using-the-main-window)
6. [Your results](#6-your-results)
7. [Fixing common problems](#7-fixing-common-problems)
8. [For the project owner: uploading the model files](#8-for-the-project-owner-uploading-the-model-files)
9. [What is in this folder](#9-what-is-in-this-folder)
10. [Credits](#10-credits)

---

## 1. What you need

- **Windows 10 or 11, 64-bit.**
- **An internet connection** for the first setup (it downloads about 3-4 GB).
- **About 12 GB of free disk space.**
- **The 5 model files.** `START.bat` gets them for you, or helps you to get them (section 3).
- **Recommended: an NVIDIA graphics card.** Without one, everything still works but tracking is very slow.

You do **not** need to install Python or anything else yourself. `START.bat` does it for you.
You do **not** need administrator rights.

---

## 2. Get the project

The project lives on the **`installed-version`** branch of
`https://github.com/ShlomiGanon/drones_tracker`.

**Important - the folder name rule:** the tracking code only works from a folder path with
**no spaces**, **only English letters**, and **without the letters "rgb"**.
A good choice is **`C:\drone-tracker`**. (`C:\Users\Dana Cohen\Desktop\...` would NOT work, because of the space.)
START.bat checks this for you and tells you if the folder needs to move.

### Option A - Download as a ZIP (easiest)

1. Sign in to GitHub in your web browser.
2. Open `https://github.com/ShlomiGanon/drones_tracker/tree/installed-version`
   (make sure the branch button near the top-left says **installed-version**).
3. Click the green **Code** button, then **Download ZIP**.
4. Right-click the downloaded ZIP file and choose **Extract All...**
5. Move the extracted folder to `C:\` and rename it to **`drone-tracker`**,
   so that `START.bat` is at `C:\drone-tracker\START.bat`.

### Option B - With Git

If Git is installed, open a Command Prompt and run:

```bat
git clone -b installed-version https://github.com/ShlomiGanon/drones_tracker.git C:\drone-tracker
```

While the project is private, Git may open a GitHub sign-in window the first time.

---

## 3. Getting the model files

The 5 model files (the "brain" of the tracker, about 445 MB) are too big for normal Git. `START.bat` looks for them
in this order, and checks the size and fingerprint (SHA256) of every file:

1. **Already in `repo\weights`?** Then nothing is downloaded.
2. **Visible on GitHub without a login?** Then they are downloaded, and you do not need a token.
3. **Otherwise a window asks you to choose:**
   - **Yes - get the files from the authors' page.** Their Google Drive folder opens in your browser.
     Download the files listed in the window and put them anywhere inside `repo\weights`. Click **OK**:
     every correct file is moved to its place.
   - **No - I have a token.** For people with access to the private project, as described below.

### Getting your GitHub token

Only needed for the last choice. A **token** is a long password-like code that proves to GitHub that you
are allowed to see the project. You make it once, paste it once, and you're done.

The token below can **only read** this one project. It cannot change anything.

### Step by step (about 2 minutes)

1. Sign in to [github.com](https://github.com).
   (If GitHub says your email is not verified, verify it first - tokens need a verified email.)
2. Click your **profile picture** in the upper-right corner, then click **Settings**.
3. In the left sidebar, scroll to the bottom and click **Developer settings**.
4. In the left sidebar, under **Personal access tokens**, click **Fine-grained tokens**.
5. Click **Generate new token**.
   (Shortcut: open [github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new).)
6. Fill in the form:
   - **Token name:** for example `drone tracker`.
   - **Expiration:** pick how long it should work, for example 90 days.
     When it runs out, just make a new one the same way.
   - **Description:** optional.
   - **Resource owner:** choose **ShlomiGanon** (the owner of the project).
     If you cannot see ShlomiGanon in the list, choose your own name - see the note below.
   - **Repository access:** choose **Only select repositories**, then pick **drones_tracker** from the
     **Selected repositories** list.
   - **Permissions:** open **Repository permissions**, find **Contents**, and set it to **Read-only**.
     (GitHub automatically adds **Metadata: Read-only** as well. That is normal.)
7. Click **Generate token** at the bottom (and confirm if GitHub asks).
8. **Copy the token now.** It starts with `github_pat_`. GitHub shows it only once.
   If you lose it, simply make a new one.

> **Note - when the project belongs to someone else:** if `drones_tracker` does not appear in the list,
> the project owner first has to add your GitHub account to the project
> (GitHub > the project > **Settings** > **Collaborators** > **Add people**). Accept the invitation email,
> then try again. If the project belongs to an organization, an organization owner may also need to
> approve your token; until then it shows as *pending*.

### Using the token

You do not need to put the token anywhere by hand. When `START.bat` needs it, a window called
**"GitHub token needed"** opens:

1. Click into the box and paste the token (**Ctrl+V**, or right-click > **Paste**).
   The text is hidden with dots; tick **Show what I pasted** if you want to check it.
2. Click **OK**. START.bat checks the token with GitHub straight away.
3. It then asks: **"Save token securely on this PC so you don't have to enter it again?"**
   - **Yes** saves it in the file `github_token.dat`, encrypted with Windows' own protection.
     Only *your* Windows user on *this* PC can read it, and it is never uploaded to Git.
   - **No** means you will be asked again next time it is needed.

**Other ways START.bat can find a token (for advanced users):**
the `GITHUB_TOKEN` or `GH_TOKEN` environment variable, or a signed-in GitHub CLI (`gh auth login`).

**To forget a saved token:** delete the file `github_token.dat` in the project folder.

---

## 4. First start: the one-time setup

1. Open the project folder (for example `C:\drone-tracker`) and **double-click `START.bat`**.
   - Windows may show a security warning because the file came from the internet.
     In a blue **"Windows protected your PC"** box, click **More info**, then **Run anyway**.
     In an **"Open File - Security Warning"** box, click **Run**.
2. A black window opens. **You never need to type into it** - it only shows what is happening.
   All questions appear as normal windows with buttons.
3. A **Welcome** window explains the setup. Click **OK** to start.
4. The setup goes through these steps. Each step is skipped if it is already done:

   | Step | What happens | Questions you may see |
   |---|---|---|
   | 1. Python 3.10 | Looks for Python 3.10. If it is missing, downloads the official installer from python.org and installs it just for you. Then makes the project's own Python folder (`.venv`). | "May I download ... Python 3.10?" - click **Yes** |
   | 2. AI libraries | Finds your graphics card and installs the matching PyTorch and the other packages. **This is the longest step** (about 2.5 GB). | none |
   | 3. ffmpeg | Installs the video tool, unless it is already on your PC. | none |
   | 4. Model files | Checks the 5 model files. Downloads the missing ones with a progress bar, and checks each file's fingerprint (SHA256). | where to get the files (section 3); with a token also **"Save token securely...?"** |
   | 5. Evaluation Toolkit | Optional extra, only needed for scoring (section 5). | **"Download the optional Evaluation Toolkit now?"** - click **No** unless you need scoring |
   | 6. Final test | Loads the models and tracks a tiny made-up video to prove everything works. | none |

5. When you see **"Setup is complete and everything works!"**, click **OK**.
   The main window opens.

Everything is written to a log file in the `logs` folder, in case you need help later.

---

## 5. Using the main window

Every time you double-click `START.bat` (after the first setup), this window opens:

| Button | What it does |
|---|---|
| **Track Drones in a Video** | Opens a normal Windows file picker. Choose your RGB video. You are then asked (Yes/No) whether you also have an IR video or EVENT frames - click **No** if you don't. A summary window shows what will happen; click **Yes** to start. Progress shows in the black window. When it is done you can open the results folder with one click. |
| **Open Results Folder** | Opens `data\output` in File Explorer. |
| **Score Results (Optional)** | Compares a result with the official answers of the MM-UAV test set (scores HOTA, MOTA and IDF1, from 0 to 1, higher is better). Only useful for videos *from that test set*. The first time, it offers to download the Evaluation Toolkit (about 130 MB). |
| **Install / Open Claude Code** | Claude Code is an AI assistant that can explain this project and help with problems. The first time, it offers to install it with the official installer (you need a Claude account). After that, this button opens it in the project folder. |
| **Check / Repair Setup** | Runs all the setup checks again and fixes what is missing or broken (for example a deleted model file, or a new graphics driver). |
| **MM-UAV: Run MMA-SORT** | Runs MMA-SORT with all its parts on a sequence folder (with `rgb_frame`, `ir_frame` and `event_frame`), a folder of such folders, or video files. IR and Event can be missing. All cameras must have the same number of frames. Before the start you see what will run. |
| **MM-UAV: Run with Selected Systems** | The same, but first you choose which parts of the tracker are on. |
| **Exit** | Closes the program. |

Clicking **Cancel** or the **X** on any window simply takes you back to the main window.

**Tip:** put your videos in `data\input` - the file picker opens there first.

---

## 6. Your results

Every run gets its own folder in `data\output`, named after the video, for example
`data\output\my_flight_rgb_defconv\`. Existing folders are never overwritten.

| File | What it is |
|---|---|
| `tracked_rgb_defconv.mp4` | your video with a box and an ID number on every drone |
| `tracks_rgb_defconv.txt` | the drone positions as text: `frame, id, x, y, width, height, score, ...` |
| `tracked_ir_...` / `tracks_ir_...` | the same for the IR video (only if you gave one) |
| `inputs.txt` | which files were used and the settings |
| `run_log.txt` | everything that was printed during the run |

Note: the text files contain positions for frames 1, 21, 41, ... (every 20th frame). This is how the authors'
code works. The videos show every frame.

More details: [docs/README_RUN.md](docs/README_RUN.md).

---

The two **MM-UAV** buttons make a folder named after the date, the time and the parts that were on, for example
`20270105-1430_run_ALL`. It is made in `data\output`, or in the `outputs` folder next to the project if there is one.
It contains the positions for every frame (`tracks_full`), the videos and `run.json`. Scores are only
calculated for sequences of the MM-UAV test set, because only those have official answers.

## 7. Fixing common problems

| What you see | What to do |
|---|---|
| "This project cannot run from its current folder" | Move the whole project folder to `C:\drone-tracker` (no spaces), then start `START.bat` again. |
| "START.bat was opened from inside a ZIP file" | Right-click the ZIP > **Extract All...**, then use the extracted folder. |
| "GitHub did not accept this token" | The token is wrong or expired. Make a new one (section 3) and paste it. |
| "This token cannot see the project" | When making the token, check: **Only select repositories** includes **drones_tracker**, and **Contents** is **Read-only**. Also check that the owner added you to the project. |
| "GitHub refused the request" | If the project belongs to an organization, an owner must approve your token. Or wait a few minutes and try again. |
| "the project has no release called 'weights-v1'" | The model files were not uploaded yet. Tell the project owner (section 8). |
| "Could not reach GitHub" / "does not seem to be connected to the internet" | Check your internet connection (and any company proxy or firewall), then click **Check / Repair Setup**. |
| "Installing the Python packages failed" | Usually a short internet problem or a full disk. Free some space, then click **Check / Repair Setup**. |
| Tracking is very slow | Without an NVIDIA graphics card this is normal. With one, update the NVIDIA driver and click **Check / Repair Setup**. |
| A window seems to be missing | It may be hidden behind another window - look at the taskbar. |
| Anything else | Look at the newest file in the `logs` folder, or click **Install / Open Claude Code** and ask Claude for help. |

---

## 8. For the project owner: uploading the model files

Do this once. Users' copies of `START.bat` then download the files automatically.

1. Push this project to the **`installed-version`** branch:
   ```bat
   cd /d C:\path\to\drone-tracker-git
   git add -A
   git commit -m "Installed version with START.bat"
   git push -u origin installed-version
   ```
2. On GitHub, open the project > **Releases** > **Draft a new release** (or **Create a new release**).
3. Click **Choose a tag**, type **`weights-v1`**, and choose **Create new tag**.
   Set **Target** to **`installed-version`**.
4. Title: for example `Model files (weights) v1`.
5. Drag these 5 files into the box **"Attach binaries by dropping them here"**.
   They must have **exactly these names** (START.bat looks for them by name):

   | Upload this file with this exact name | Original file | Size |
   |---|---|---|
   | `pretrained__multi_uav-ir.t7` | `weights/pretrained/multi_uav-ir.t7` | 14.5 MB |
   | `pretrained__multi_uav-rgb.t7` | `weights/pretrained/multi_uav-rgb.t7` | 14.5 MB |
   | `YOLOX_outputs__yolox_s_2_def-tuning-fusion-head__best_ckpt.pth.tar` | `weights/YOLOX_outputs/yolox_s_2_def-tuning-fusion-head/best_ckpt.pth.tar` | 107.7 MB |
   | `YOLOX_outputs__yolox_s_2_stn-tuning-fusion-head__best_ckpt.pth.tar` | `weights/YOLOX_outputs/yolox_s_2_stn-tuning-fusion-head/best_ckpt.pth.tar` | 185.2 MB |
   | `YOLOX_outputs__yolox_s_2_stream__best_ckpt.pth.tar` | `weights/YOLOX_outputs/yolox_s_2_stream/best_ckpt.pth.tar` | 143.7 MB |

   The rule: take the path from `repo/checksums.txt`, remove `weights/`, and replace every `/` with `__`.
6. Click **Publish release**. Wait until all 5 uploads show as finished.
7. Give each user access: project **Settings** > **Collaborators** > **Add people**.

START.bat checks every downloaded file against the SHA256 fingerprints in `repo/checksums.txt`.
If you ever replace the model files, update that file and create a new tag (for example `weights-v2`),
then change `weights_release_tag` in `setup/config.txt`.

The GitHub project, branch and release tag that START.bat uses are all set in **`setup/config.txt`**.

---

## 9. What is in this folder

```text
START.bat            <- double-click this. The only file you need to run.
README.md            this guide
NOTICE.md            credits and licenses
requirements.txt     the Python packages (START.bat installs them)
setup/               settings and file fingerprints that START.bat reads
  config.txt           GitHub project, branch, release tag, download addresses
repo/                the tracker: the authors' code (unchanged) + our Windows adapter
  mmuav_adapter/       makes the authors' code run on Windows (no authors' file is changed)
  scripts/             run_video.py (the tracking program) and checks
  checksums.txt        fingerprints of the 5 model files
  weights/             the model files            (downloaded by START.bat, not in Git)
  evaluation/          the optional scoring tool  (downloaded on request, not in Git)
docs/                more detailed documents
data/input/          put your videos here                       (not in Git)
data/output/         results, one folder per run                (not in Git)

mmuav_eval/          the comparison on MM-UAV and the two MM-UAV buttons

Made by START.bat on your PC (never in Git):
.venv/               the project's own Python
tools/ffmpeg/        the video tool (only if it was not already on your PC)
logs/                log files
github_token.dat     your saved token (encrypted), if you chose to save it
```

More reading in `docs/`:
[README_RUN.md](docs/README_RUN.md) (all run options and details),
[GUIDE.md](docs/GUIDE.md) (the paper and the method),
[ADAPTER.md](docs/ADAPTER.md) (how the Windows adapter works),
[PAPER_INFO.md](docs/PAPER_INFO.md) (facts and sources about the paper).

**Advanced - command line:** after the setup, you can also run the tracker directly:

```bat
.venv\Scripts\python.exe repo\scripts\run_video.py --help
```

---

## 10. Credits

The tracking method, code and model files are by the paper's authors
(T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler), published under the Apache License 2.0 at
https://github.com/JJGU2291/MM-UAV-Benchmark. See [NOTICE.md](NOTICE.md) for details.
