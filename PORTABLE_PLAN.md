# PORTABLE_PLAN - MM-UAV package for a PC whose C: is wiped on every boot

> **Status (2026-11-09):** Phases A-C are done. Section 1 describes the master BEFORE the clean-up: `repo\`, `docs\archive\`, `env_manifest\` and `portable_tools\` no longer exist. Weights are now in `weights\`, our files are in `overlay\repo\`, and the locks, bundles and `SYSTEM_REQUIREMENTS.md` are in `install\`.

Phase A: research only, written 2026-11-09. Nothing on F: was changed except that this file and the draft `install\external_tools.lock` were added.

## 1. Inventory of the master copy (F:\article\mmuav_portable, 1,037 MB)

| Item | Size | Files | Class | Fate |
|---|---|---|---|---|
| `repo\.git` | 183.5 MB | 69 | (e) git clone of the benchmark repo + our branch `portable-windows` (9b06bc1) | delete (see Q3 about our history) |
| `repo\evaluation\` | 154.1 MB | 8,902 | (a) toolkit clone, incl. 41 MB `.git` | delete; keep only `evaluate_one_sequence.py` (ours) in overlay |
| `repo\fast_reid, tracker, tools, yolox, script, VideoCameraCorrection` + 10 root files | 12.8 MB | ~640 | (a) authors' benchmark code | delete; fetched per install |
| `repo\weights\` | 444.1 MB | 5 | (c) weights | keep (move to `weights\`) |
| `repo\mmuav_adapter\`, `repo\scripts\` | 0.1 MB | 15 | (b) ours | keep (`overlay\repo\`) |
| `repo\setup.bat, run_video.bat, PREFLIGHT.bat, requirements-portable.txt, requirements-core.txt, checksums.txt, .gitattributes, PORTABLE_README.md` | 0.02 MB | 8 | (b) ours | keep (`overlay\repo\`) |
| `repo\python_exe.txt` | <1 KB | 1 | (e) generated | delete |
| `__pycache__` (12 folders) | 0.3 MB | | (e) generated | delete |
| `docs\paper\` (the paper PDF) | 10.5 MB | 1 | (d) paper | keep |
| `docs\*.md` (7 files) | 0.03 MB | 7 | (b) ours | keep |
| `docs\archive\MM-UAV-project-page\` | 3.6 MB | 36 | (e) clone of xuefeng-zhu5/MM-UAV | delete |
| `data\input\` (FRED_test_21, MMUAV_test) | 227.9 MB | 6,978 | (d) data | keep |
| `data\output\preflight\`, `setup_log.txt`, `preflight_console.txt` | 0.1 MB | 8 | (e) logs/test outputs | delete (or move logs to `logs\`) |
| `data\work\` | 0 | 0 | (e) temp | delete |
| `env_manifest\` | <0.01 MB | 8 | (b) ours, superseded by `install\` | content moves to `install\`; then delete (Q4) |
| `portable_tools\` | <0.01 MB | 4 | (b) ours, superseded by INSTALL + SAVE_RESULTS | delete (Q4) |

### (a) Authors' code: the copy on F: matches the pinned commits exactly
I made fresh copies of each repo at its pinned commit from codeload.github.com into a temp folder on C:. I compared the git blob SHA-1 of every file against F: (`scratchpad\cmp\compare.py`):

| Repo | Commit (= ref in the local .git) | Result |
|---|---|---|
| JJGU2291/MM-UAV-Benchmark | `5051e4451a2b66dba9128fb0f766832152e7d120` (tag `upstream-original`) | 640/640 identical: root 10, VideoCameraCorrection 4, fast_reid 474, script 2, tools 24, tracker 45, yolox 81. `assets/` (55 files, 190.7 MB GIF/MP4/PNG/JPG demos) is not on F:, because it was excluded by sparse checkout. 0 changed. |
| JJGU2291/MM-UAV-Evaluation-ToolKit | `a468fb66db9e67c00357e1bd3f169745c389bab7` | 8,873/8,873 identical. The only extra file on F: is our `evaluate_one_sequence.py`. |
| xuefeng-zhu5/MM-UAV (project page, docs\archive) | `5e79a57c3358a049346dce4c26062b362d9c85e5` | 8/8 identical |

**Skipping `assets/`:** with git, use `git fetch --depth 1 --filter=blob:none origin <commit>` plus a sparse checkout of `/*` and `!/assets/`. That downloads about 13 MB instead of 184 MB. The codeload zip can't skip it: it is always the full 192.7 MB, and assets are just not extracted.

The verify lists (`install\upstream_benchmark.sha1`, `install\upstream_toolkit.sha1`) will be generated in Phase B from the same comparison. Each line will be `<blob sha1> <path>`.

### (b) Our own files: keep them separate in `overlay\`
INSTALL fetches the authors' code, then copies `overlay\` on top:
```
overlay\repo\setup.bat, run_video.bat, PREFLIGHT.bat, requirements-portable.txt, requirements-core.txt,
             checksums.txt, .gitattributes, PORTABLE_README.md
overlay\repo\mmuav_adapter\   __init__.py paths.py shims.py runtime.py tracker_run.py mock_detector.py
overlay\repo\scripts\         run_video.py pickers.py mediatools.py selftest.py make_test_video.py detect_gpu.py
                              check_package.py check_checkpoints.py check_pipeline.py
overlay\repo\evaluation\      evaluate_one_sequence.py
```
None of these names exist in either upstream tree, so the overlay never overwrites an authors' file. INSTALL will check this.

### (c) Weights
There are 5 files totalling 444 MB. `repo\checksums.txt` lists SHA256, size and path for each, relative to `repo\`. `scripts\check_checkpoints.py` checks them. INSTALL verifies the SHA256 after copying.

### (d) Paper and data: keep
### (e) To remove: see the table above. Phase C will show the exact list.

## 2. How the scripts work (answers)

- **setup.bat**
  - **Finding conda:** it uses `%CONDA_EXE%\..\..` first if set. Otherwise it takes the first match among `%USERPROFILE%`, `%LOCALAPPDATA%`, `%ProgramData%` and `C:\` for `miniconda3` or `anaconda3`, by looking for `Scripts\conda.exe`. If none is found, it falls back to a venv in `repo\.venv` made with the `py` launcher.
  - **Env:** it is fixed to `%CONDA_ROOT%\envs\mmuav`. The conda-forge Python 3.10 is created with `--override-channels`.
  - **Torch build:** `scripts\detect_gpu.py --variant` picks it from nvidia-smi:
    - compute capability ≥ 12.0 → cu128
    - driver CUDA ≥ 12.4 → cu124
    - ≥ 12.1 → cu121
    - ≥ 11.8 → cu118
    - otherwise cpu

    If the installed build (`--installed`) already matches, torch is not reinstalled. It then runs `pip install -r requirements-core.txt`.
  - **python_exe.txt:** it writes the absolute path of the env's python there.
  - **Last steps:** it checks tkinter, the dialog method and ffmpeg, then runs the self-test (`SKIP_SELFTEST` skips it).
- **Can the env live inside the install folder?** Not with `conda create -p` while setup.bat stays unchanged, because setup.bat only looks in `%CONDA_ROOT%\envs\mmuav`. PREFLIGHT also calls setup.bat (step 3), which would then create a second env in that conda root.
  - **Recommended:** a private Miniconda at `<install>\tools\miniconda3`, with `CONDA_EXE` pointing to it. The env is then `<install>\tools\miniconda3\envs\mmuav`, which is inside the install folder, and setup.bat and PREFLIGHT run unchanged.
  - If an existing conda (e.g. `C:\anaconda3`) is reused instead, the env has to be `<that conda>\envs\mmuav`, outside the install folder. See Q1.
- **INSTALL vs setup.bat:** INSTALL should create the env itself from the pinned conda list, then install the pinned, hashed torch and the other packages. It then calls setup.bat unchanged. setup.bat sees that the right torch build is already installed and that requirements-core is satisfied, so it installs nothing. It just writes `python_exe.txt` and runs the self-test. PREFLIGHT runs after that, also unchanged.
- **ffmpeg:** `scripts\mediatools.py` uses `shutil.which` (PATH), then `%ProgramFiles%\ffmpeg\bin`, then `C:\ffmpeg\bin`. A wrapper `RUN_VIDEO.bat` in the install root that prepends `<install>\tools\ffmpeg` and the env to PATH, then calls `repo\run_video.bat`, works without editing `repo\`. Child processes inherit PATH, and run_video.bat picks python from `python_exe.txt`.
- **Relative vs absolute paths:**
  - Relative to the package: everything in `paths.py`. `REPO` is the parent of `mmuav_adapter`; `ROOT`, `data\input|output|work`, `docs` and `repo\weights` all follow from it. The bat files `cd /d %~dp0`. The weight paths are relative to the weights folder.
  - Absolute: `repo\python_exe.txt` (generated, which is fine), setup.bat's and PREFLIGHT's conda search list, and mediatools' ffmpeg fallbacks. `check_package.py` checks that our files contain no other absolute paths.

## 3. This PC
- **git:** not installed, neither on PATH nor in Program Files.
- **curl.exe:** 8.18.0 in System32.
- **tar.exe:** bsdtar 3.8.4. It extracts `.7z`; I tested this with the ffmpeg archive.
- **Windows PowerShell 5.1:** loads `System.Windows.Forms.FolderBrowserDialog`, so the folder picker works.
- **GPU:** RTX A4000, driver 596.51, CUDA 13.2, so detect_gpu picks cu124.

## 4. Pinned external downloads (details in `install\external_tools.lock`)

| Tool | Version | Primary URL (stable?) | Fallback | Size | SHA256 |
|---|---|---|---|---|---|
| Miniconda (only if needed or forced) | 26.9.4-0, base py312 | repo.anaconda.com/miniconda/Miniconda3-py312_26.9.4-0-Windows-x86_64.exe (versioned file, immutable in practice) | mirrors.tuna.tsinghua.edu.cn (same file) | 157.3 MB | `bc4f30db…f68ff3f` (official index) |
| ffmpeg | 9.0.2 essentials, .7z | github.com/GyanD/codexffmpeg/releases/download/9.0.2/… (versioned release) | gyan.dev/ffmpeg/builds/packages/… (versioned) | 35.4 MB (314 MB extracted; about 200 MB with ffplay dropped) | `4705843c…c7171077` (official, recomputed) |
| Git | PortableGit 2.56.0.windows.4 | github.com/git-for-windows/…/v2.56.0.windows.4/… (versioned release) | registry.npmmirror.com (versioned) | 60.1 MB | `b1f3e522…fce7ed1` (release notes) |
| Benchmark code | commit 5051e44 | git fetch from github.com, sparse, without assets | codeload zip of the same commit | ~13 MB (git) / 192.7 MB (zip) | per-file blob SHA-1 list |
| Toolkit code | commit a468fb6 | git fetch from github.com | codeload zip | ~45–55 MB | per-file blob SHA-1 list |
| Python 3.10.22 env (conda-forge) | 24 packages | `conda_explicit_win64.txt` (exact conda-forge URLs, each with an md5) | none (conda-forge does not delete files) | ~30 MB | md5 in the explicit file |
| torch + torchvision | per GPU (table in the lock file) | download.pytorch.org/whl/<build>/… | download-r2.pytorch.org (same path) | cu124: 2.51 GB; cu128: 3.27 GB; cpu: 0.21 GB | from the index's `#sha256=` |
| Other pip packages (~25) | requirements.txt pins | pypi.org | none | ~120 MB | Phase B: hashed lock (`--require-hashes`) from the PyPI JSON API |
| Claude Code (optional) | **stable channel, not pinned** (the one exception) | `curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd stable && del install.cmd` | `& ([scriptblock]::Create((irm https://claude.ai/install.ps1))) stable` | ~0.2 MB installer + the binary (size not checked) | n/a |

**Why PortableGit and not MinGit:** MinGit has no `bash.exe`; I checked the zip. PortableGit has `bin\bash.exe`, so one 60 MB download serves both the code fetch and Claude Code's Bash tool. A git-free path (codeload zips) would work for the code, but Claude Code would then fall back to its PowerShell tool. The docs say: "Without Git for Windows, Claude Code runs shell commands via the PowerShell tool." PortableGit is extracted with `-y -gm2 -InstallPath=…`. This runs the self-extractor, which needs no admin rights.

**ffmpeg features the scripts use** (all present in essentials):
- **Inputs:** decoding mp4, avi, mov and mkv; image2 `%06d.jpg` input; the concat demuxer.
- **Filters:** `fps`, `scale`.
- **Encoders:** mjpeg at `-q:v 2`, libx264 (`-crf 20 -preset veryfast`) with an mpeg4 fallback, `-pix_fmt yuv420p`.
- **ffprobe:** `-show_entries`, `-count_packets`.

## 5. Claude Code (from code.claude.com/docs: install, troubleshoot-install, env-vars, authentication)
- **Commands:** the CMD and PowerShell commands above are the official ones. Adding `stable` makes the stable channel the default for auto-updates. The docs say stable is "typically about one week old, skipping releases with major regressions".
- **Admin:** not needed. The docs say "You do not need to run as Administrator" and that the installer writes under `%USERPROFILE%`.
- **Binary:** `%USERPROFILE%\.local\bin\claude.exe`. Versions are kept in `%USERPROFILE%\.local\share\claude`.
- **Settings:** `%USERPROFILE%\.claude\settings.json`.
- **State:** `%USERPROFILE%\.claude.json`.
- **Credentials:** `%USERPROFILE%\.claude\.credentials.json`.
  - All of these are on C:, so they are wiped on boot and never written to F:. `CLAUDE_CONFIG_DIR` must **not** be pointed at F:.
- **PATH:** the installer does **not** change PATH; it only prints a "Setup notes:" hint. INSTALL will add `%USERPROFILE%\.local\bin` to the user PATH (the documented fix), and CLAUDE.bat will set it in its own shell.
- **Git Bash:**
  - Auto-detection looks in `C:\Program Files\Git` and `C:\Program Files (x86)\Git`, then at the `git` on PATH, taking that installation's `bin\bash.exe`.
  - For our portable Git, set `CLAUDE_CODE_GIT_BASH_PATH=<install>\tools\git\bin\bash.exe`. CLAUDE.bat sets it in its own shell, and INSTALL sets it as a user env var, which is also wiped on boot.
  - Writing it into `settings.json` under `env` would also work, but isn't needed.

## 6. Python requirements: checks and plan
- `requirements_torch.txt`: pinned (index URL + torch 2.5.1+cu124 + torchvision 0.20.1+cu124). It does not cover other GPUs. **Plan:** INSTALL picks the build with `detect_gpu.py` and installs the exact wheel URL with `--require-hashes`, using the cpu/cu118/cu121/cu124/cu128 table in the lock file.
- `requirements.txt` (33 lines): all pinned with `==`. **Problems:**
  1. It includes `pip`, `setuptools` and `wheel`, which conda already provides. They will be removed from the pip lock.
  2. It mixes torch's own dependencies (sympy 1.13.1, networkx, filelock, fsspec, jinja2, MarkupSafe, mpmath, typing_extensions) with ours. **torch 2.7.1 (cu128) needs sympy ≥ 1.13.3**, so one shared list breaks cu128.

  **Fix:** split it into `requirements_common.lock` (ours: numpy, opencv-python, scipy, lap, Pillow, loguru, thop, tabulate, tqdm, pycocotools, matplotlib and their deps) and `torchdeps_<build>.lock`. 2.5.1 builds share one torchdeps lock; cu128 gets its own. All with `--hash`.
- `conda_explicit_win64.txt`: 24 conda-forge packages with exact URLs and md5. INSTALL creates the env with `conda create -n mmuav --file …`, which needs no solver and has no ToS prompt (conda-forge only).
- **Verified on this PC:** cu124. **Only verified to exist on the index, not installed:** cpu, cu118, cu121, cu128.

## 7. Estimates
- **F: after Phase C:**
  - Freed: about 355 MB (.git 183.5 + evaluation 154.1 + authors' code 12.8 + archive 3.6 + caches/logs 0.4).
  - Remaining: about 682 MB (weights 444, data 228, paper 10.5, ours + install files < 2 MB).
  - Free: about 4.25 GB of the ~5 GB quota.
- **Download per install (GPU cu124):**
  - torch 2.52 GB, pip others ~0.12, conda env ~0.03, ffmpeg 0.035, PortableGit 0.06, code ~0.06.
  - Total **≈ 2.8 GB**, plus Miniconda 0.16 GB if needed, plus Claude Code (not measured).
  - For comparison: cu128 ≈ 3.6 GB, cpu ≈ 0.5 GB.
- **Install time:** today's setup.bat took about 5 minutes for 2.5 GB, and PREFLIGHT about 1.5 minutes. Estimate **15–25 minutes** per install, mostly downloading.
- **Space in the install folder (cu124):**
  - env 4.9 GB (measured), Miniconda base ~0.5 GB (estimated), pip cache 2.5 GB (purged at the end), PortableGit ~0.35 GB (estimated), ffmpeg 0.2 GB, code 0.14 GB, weights 0.44 GB, data\input 0.23 GB (optional).
  - About 9.3 GB peak during install and about 6.8 GB after it.
  - A FRED run then needs up to 3.6 GB in `data\work`.
  - **Require at least 15 GB free.**

## 8. Target layout

### Master on F:
```
mmuav_portable\
  INSTALL.bat                     thin launcher -> install\install.ps1
  PORTABLE_PLAN.md
  install\  install.ps1  external_tools.lock  conda_explicit_win64.txt  requirements_common.lock
            torchdeps_*.lock  upstream_benchmark.sha1  upstream_toolkit.sha1  templates\(RUN_VIDEO.bat, SAVE_RESULTS.bat, CLAUDE.bat)
  overlay\repo\ ...               our files (list in 1b)
  weights\pretrained\..., weights\YOLOX_outputs\...   (+ checksums.txt via overlay)
  docs\paper\<paper>.pdf, docs\*.md
  data\input\..., data\output\<saved results>
  logs\                           install logs copied back
```

### Install (e.g. C:\mmuav\mmuav_portable)
```
  repo\ (authors' code at pinned commits + overlay + weights)   data\input|output|work   docs\
  tools\miniconda3\ (envs\mmuav)   tools\ffmpeg\   tools\git\   cache\pip  cache\conda_pkgs
  RUN_VIDEO.bat  SAVE_RESULTS.bat  CLAUDE.bat  install_config.txt  install_log.txt
```

## 9. INSTALL steps (Phase B)
1. Pick the folder: a picker defaulting to `C:\`, or an argument. Check that the path is ASCII and has no `rgb`, that it is a local drive (warn if network), that there is at least 15 GB free and that it is not inside the master. Create `<target>\mmuav_portable`.
2. Download the tools from the lock file with curl.exe (primary, then fallback). Check the SHA256; any mismatch stops the install. Extract ffmpeg (tar), Git (self-extractor) and Miniconda (silent, `/D=` last). Miniconda is only used when no working conda is found, or with `-ForceMiniconda`.
3. Code:
   - git fetch both repos at the pinned commits (benchmark sparse, without assets), falling back to codeload zips.
   - Check every file against the `.sha1` lists.
   - Copy `overlay\` on top; refuse if an overlay file would overwrite an upstream file.
4. Copy `docs\` and `weights\` (check SHA256 against `checksums.txt`). A Yes/No dialog showing the size asks whether to copy `data\input\`.
5. Env:
   - Set `CONDA_PKGS_DIRS` and `PIP_CACHE_DIR` inside the install folder, and `CONDA_EXE` to the chosen conda.
   - `conda create -n mmuav --file conda_explicit_win64.txt` (or `-p`, depending on Q1).
   - pip installs torch for the detected build with `--require-hashes`, then the common and torchdeps locks with `--require-hashes`.
6. With ffmpeg and the env on PATH: run `repo\setup.bat`, which must end with SETUP: PASS, then `repo\PREFLIGHT.bat check` plus a tiny run (that is, plain PREFLIGHT.bat), which must end with PREFLIGHT: PASS. Then purge the pip cache.
7. Claude Code (optional, after PREFLIGHT):
   - A Yes/No dialog asks whether to install it.
   - Run the official CMD installer with `stable`, falling back to PowerShell.
   - Set user PATH and `CLAUDE_CODE_GIT_BASH_PATH`.
   - Check with `"%USERPROFILE%\.local\bin\claude.exe" --version`.
   - Any failure is only a warning.
8. Write the launchers and `install_config.txt` (the master path). Log everything to `install_log.txt` and copy it to the master's `logs\`. Finish with a summary and the two reminders.

## 10. Risks and mitigations
| Risk | Mitigation |
|---|---|
| A pinned URL disappears (GitHub release removed, mirror down) | one fallback per tool; the hash check stops any substitute file; the lock file says exactly what to replace |
| An author force-pushes or deletes the repo, so the commit is gone | fetching by SHA fails, and so does the codeload fallback. Mitigation: before Phase C, fork both repos to your GitHub account (or keep a git bundle of the two commits, about 15 MB without assets, on F:). **See Q2.** |
| codeload zip bytes change over time | verify per file (blob SHA-1), not the zip hash |
| conda-forge or PyPI yanks a pinned version | yanked files stay downloadable by exact pin; the hash check catches any change |
| ToS prompt from Anaconda's default channels | use only `--override-channels -c conda-forge` and the explicit file; write `.condarc` with `channels: [conda-forge]` in the private Miniconda |
| A new GPU needs a newer torch (e.g. after RTX 50) | cu128 path exists (torch 2.7.1); anything newer needs a lock update |
| C:\anaconda3 exists but is broken or wiped halfway | the "working conda" test runs `conda --version`; with `-ForceMiniconda`, or when that test fails, use the private one |
| Network drive is slow | INSTALL only reads F: (weights 444 MB, optional data); runs happen on C:; SAVE_RESULTS writes results back |
| User forgets to save results before reboot | reminder at the end of INSTALL and in RUN_VIDEO.bat's last line |

## 11. Open questions (please answer before Phase B)
1. **Conda:** always use a private Miniconda inside the install folder? I recommend this: the env lives in the install folder, setup.bat and PREFLIGHT run unchanged, it costs +157 MB of download and about 1 minute, and it gives the same result on every PC. Or reuse an existing working conda (e.g. `C:\anaconda3`), in which case the env must go to `<conda>\envs\mmuav`, outside the install folder.
2. **Authors' code safety net:** keep a small git bundle of the two pinned commits on F: (~15 MB without assets), or rely on GitHub (fork as backup)? This is the only case where "public" code could vanish.
3. **Our git history:** branch `portable-windows` (9b06bc1) exists only in `repo\.git`. Delete it with `.git`, or keep a small bundle of just our commits?
4. `env_manifest\` and `portable_tools\` are superseded by `install\` and the new launchers. OK to delete them in Phase C?
5. **Evaluation toolkit:** fetch on every install (~50 MB; only needed for `evaluate_one_sequence.py`), or only with a switch?
6. **Folder picker default:** `C:\` gives `C:\mmuav_portable`. OK?
7. **Note:** the toolkit itself contains folders with `rgb` in their names (e.g. its visible-light GT split). This is upstream; the tracker's own path check only covers `data\work`. OK to accept, since the "no rgb" rule applies to the install path we choose?
