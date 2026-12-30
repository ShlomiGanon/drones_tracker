# Drone Tracker - portable version

Find and follow drones in your own videos, on a normal Windows PC, using windows and buttons only. You choose a video. The
program draws a box and an ID number around every drone it finds, and saves a new video plus a text file with the positions.

It runs **MMA-SORT**, the tracker from the research paper
*"A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles"*
([arXiv 2511.18344](https://arxiv.org/abs/2511.18344)).

> **Which version is this?** This is the **portable version** (branch `portable-version`): `INSTALL.bat` makes **one folder
> that holds everything**, Python included. After that, the folder needs no internet and nothing outside itself.
> The [installed version](https://github.com/ShlomiGanon/drones_tracker) (branch `main`) is the same program, but it
> downloads only what you choose, when you choose it.

**Choose the portable version when** the PC will have no internet, or when drive C: is cleared at every restart and there is
another drive.

---

## Quick start

1. **[Download the ZIP](https://github.com/ShlomiGanon/drones_tracker/archive/refs/heads/portable-version.zip)** and
   extract it (right-click > **Extract All...**).
2. Double-click **`INSTALL.bat`** and choose a place. `C:\` gives the folder `C:\mmuav_portable`.
   This is the only step that needs the internet.
3. Open the new folder and double-click **`START.bat`**. A window with buttons opens.
4. Click **Install Dependencies**, then **Install**. This takes about @MIN@ minutes and uses only the files in the folder.
5. Click **Track Drones in a Video** and choose your video.

No GitHub account, no administrator rights and no typing are needed.

---

## What you need

- **Windows 10 or 11, 64-bit.**
- **An internet connection for `INSTALL.bat`.** It downloads about 3.5 GB with an NVIDIA card.
- **At least 12 GB of free disk space.** The finished folder needs about @FULL@ GB with an NVIDIA card.
- **Recommended: an NVIDIA graphics card** with its normal driver. The driver is the one thing that is not in the folder.
  Without a card or driver everything still works, but tracking is very slow.

---

## What INSTALL.bat does

1. It asks where to put the folder `mmuav_portable`. The path must have **no spaces**, **only English letters**, and **not
   the letters "rgb"**.
2. It downloads the newest version of the project (the branch `main`) into it. `version.txt` in the folder says which one.
3. It lets the project download the installation files of everything it can use, required and optional, into the folder
   `dependencies`. Each file is checked. Nothing is installed yet: that is your choice in **Install Dependencies**.

If a blue **"Windows protected your PC"** box appears, click **More info**, then **Run anyway**.

**Run it again** to update or repair the folder, and choose the same place. It brings the newest version of the project and
the files that are missing or damaged. Your results in `data\output` stay. If a new version needs other files, click
**Install Dependencies** again.

**Without the first window**, for example to test another branch: `INSTALL.bat main D:\` (branch, then place).

**For a different PC:** the PyTorch build is chosen for the graphics card of the PC where `INSTALL.bat` runs. A build for an
NVIDIA card also runs on a PC without one. For another kind of card, write `cu128` (RTX 50 series), `cu124`, `cu121`, `cu118`
or `cpu` into the file `dependencies\pytorch_build.txt` in the folder, and run `INSTALL.bat` again.

---

## Using it

The menu, the results and the solutions to common problems are described in the **README.md inside the new folder**. It is
[the README of the installed version](https://github.com/ShlomiGanon/drones_tracker#readme), because it is the same program.

- **Without the internet:** everything works, except **Open Claude Code**, and **Repeat the Experiments** the first time a
  sequence is used: the pictures of the test set are too big for the folder and are downloaded then.
- **Moving:** close the program and move or copy the whole folder.
- **If drive C: is cleared at every restart**, put the folder on another drive, or copy your results out of `data\output`.
- **Removing:** copy your results out and delete the folder. Nothing else was changed on the PC.

| What you see in INSTALL.bat | What to do |
|---|---|
| "Some installation files could not be downloaded" | Check the connection and run `INSTALL.bat` again. It continues where it stopped. |
| "The branch ... could not be read from GitHub" | Check the connection. After many downloads from the same network, wait an hour. |
| "The path must have no spaces ..." | Choose a simple place such as `C:\` or `D:\`. |
| "The project could not be unpacked" | Close the program, check the free space, and run `INSTALL.bat` again. |

---

## For the project owner

This branch has only `INSTALL.bat` and this README. All code, and the list of dependencies (`setup/dependencies.json`), are in
the branch `main`. A change there reaches the portable version with the next `INSTALL.bat`; nothing has to change here.

---

## Credits

The tracking method, code and model files are by the paper's authors (T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler). Their code
is published under the Apache License 2.0 at https://github.com/JJGU2291/MM-UAV-Benchmark. Details are in
[NOTICE.md](https://github.com/ShlomiGanon/drones_tracker/blob/main/NOTICE.md).
