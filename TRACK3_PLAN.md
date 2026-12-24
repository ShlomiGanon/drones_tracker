# MM-UAV evaluation: build plan for our own run on 40 sequences

24 Dec 2026

You are an engineering agent working on the owner’s computer. This plan replaces the Track 3 version. Read all of it before you run anything, then follow the order in section 1.

**The goal in one sentence:** the owner’s own run of MMA-SORT, BoT-SORT and OC-SORT on 40 labelled MM-UAV sequences, scored so that every number can be checked.

## 0. Rules that always apply

- Never invent a number, link, file name, flag or weight file. If something is missing or does not work, stop and say what you found.
- **Use drives C: and D: only.** All other drives are network shares and are off limits, also for reading. Everything you create goes into one folder on D: (section 2).
- **Nothing may stay on this computer at the end.** Keep the manifest from the first minute (2.3). Delete nothing before the owner’s explicit go-ahead (section 13).
- **Scores come only from our own run.** Published numbers and published tracks serve two purposes: to check the evaluator, and one background slide.
- No emails, no server submissions, no training or fine-tuning, no tuning on the 40 sequences.
- If a source contradicts this plan, the source wins. Tell the owner what changed.
- Ask before any step over about 2 hours of GPU time, before downloading more than about 50 GB, and **before every push**.
- Long runs must work unattended and resume: one output file per sequence, finished ones are skipped.
- **During long work, tell the owner at every 10% how much is done and how much time is left** (6.5).

### Decided by the owner

- The dataset is MM-UAV, the dataset of the paper being presented.
- The run covers 40 labelled sequences. After their scores are ready, you ask the owner whether to download more (4.5). Nothing beyond the 40 is downloaded or run without a yes.
- Competitors come from the paper, and they may work without the Event camera.
- The comparison is your job, run from the command line. **It gets no button.** You download the data and run it yourself.
- One side-by-side video shows all three trackers on the same clip, each with its own ID bar (section 9).
- The existing `START.bat` window gets two new buttons: run MMA-SORT with everything on, and run it with selected systems.
- Results stay in the output folder on D:. The owner copies them away personally before the cleanup.
- The repository becomes public at the very end, as a new clean repository, after another yes.

### Defaults the owner may change

Use the default without waiting.

| # | Choice | DEFAULT | Alternative |
| --- | --- | --- | --- |
| D1 | Button runs on files without labels | Annotated video only, no scores | Refuse them |
| D2 | Alignment variant of MMA-SORT | DefConv | STN |
| D3 | After the 40 | Stop at 40, unless the owner says yes to the question in 4.5 | The other 81 test sequences, or the whole archive |
| D4 | Camera shown in the clip | Thermal (IR) | Colour (RGB) |
| D5 | Annotated videos | All 40, after the scores | A few sequences only |

### Context and deadline

- **Paper:** “A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles” (Xu, Gu, Zhu, Wu, Kittler, arXiv 2511.18344).
- **Final numbers by 25 Dec 2026. The talk is on 27 Dec 2026.**
- **Hardware:** one GPU with 16 GB VRAM. On 24 Dec, D: had about 1.36 TB free and C: 225 GB.

## 1. Order of work

The run and its scores come first. Everything that only makes them nicer comes after.

| Step | Work | Target |
| --- | --- | --- |
| 1 | No-AI-traces check, work folder, manifest, clone, working branch (2, 3) | 24 Dec |
| 2 | Python environment and the 5 weight files (2.2, 4.4) | 24 Dec |
| 3 | **Probe the download, then fetch the 40 sequences** (4) | 24 Dec, at the same time as step 4 |
| 4 | Evaluator check on published tracks (7.2) | 24 Dec |
| 5 | Detection pass, the three tracker passes, equality test on 1 sequence (5, 6) | 24 Dec |
| 6 | Take the speed from the one-sequence check, tell the owner the estimated time, ask once, run all 40 with progress messages (6.5) | Night of 24 Dec |
| 7 | Format check, scores, tables (7) | 25 Dec |
| 8 | Events, clip shortlist, side-by-side video, annotated videos (9) | 25 to 26 Dec |
| 9 | Two buttons in `START.bat`, systems form (8). Never before the scores exist | 26 Dec |
| 10 | Report (10) | 26 Dec |
| 11 | **Ask the owner whether to download more** (4.5). Ask once the scores and the clip are ready, and wait for the answer | After steps 7 and 8 |
| 12 | Publishing, only after a yes, and never before the talk material is ready (12) | Later is fine |
| 13 | Results notice, the owner’s go-ahead, cleanup (13). Only after the question of step 11 is settled | Last on this computer |

**If time runs short, drop in this order:** annotated videos of all sequences; the two buttons and the systems form; side-by-side video. If the run itself is too slow, report the first 20 or the first 10 sequences of the list instead of 40, and say so. **Never drop:** our own run of all three trackers on the same sequences, the scores, the results notice and the cleanup.

**Time for the detection pass.** The 40 sequences have exactly 87,000 frames. The detector runs once, not once per tracker.

| Measured speed | 40 sequences | First 20 (44,061 frames) | First 10 (22,468 frames) |
| --- | --- | --- | --- |
| 5 FPS | 4.8 h | 2.4 h | 1.2 h |
| 10 FPS | 2.4 h | 1.2 h | 0.6 h |
| 20 FPS | 1.2 h | 0.6 h | 0.3 h |
| 40 FPS | 0.6 h | 0.3 h | 0.2 h |

The tracker passes come on top. The one-sequence check gives the real speed, so no extra test run is needed. Until then, say `not measured yet`.

## 2. The computer: one folder, a manifest, no leftovers

### 2.1 Work folder

Everything goes into `D:\mmuav_work`. If that folder already exists, follow 2.4.

```text
D:\mmuav_work\
  drones_tracker\      the clone, with its own .venv
  python310\           base Python
  data\                downloaded sequences, directory cache
  gcm\                 the stored GitHub login, encrypted (3.1)
  cache\  temp\        pip, torch, Hugging Face, temporary files
  outputs\             results: the only folder the owner needs to keep
  manifest.json        what was created outside this folder (2.3)
  notes\               your notes and the plan copy, never committed
```

- The path must contain only English letters, no spaces, and never the text `rgb`.
- The `main` branch of the repository says that C: is wiped at every boot. It says nothing about D:. **Do not rely on either.** Put a small marker file on each drive, and after the first natural restart report what survived. Do not restart the computer for this test.
- Resuming must need nothing from C:. After a restart the same command continues from D:.
- Ask the owner whether the computer may stay on overnight, and to turn off sleep. If you change a power setting yourself, record the old value first.

### 2.2 Environment

Set these **for the current process only**. Never use `setx` and never change user or system variables.

```bat
set PIP_CACHE_DIR=D:\mmuav_work\cache\pip
set TORCH_HOME=D:\mmuav_work\cache\torch
set HF_HOME=D:\mmuav_work\cache\hf
set TEMP=D:\mmuav_work\temp
set TMP=D:\mmuav_work\temp
```

- **Base Python on D:.** `START.bat` would install Python 3.10 on C:, and then `.venv` breaks if C: is wiped. Put a full Python 3.10.11 into `D:\mmuav_work\python310` instead. Try the official `python` package 3.10.11 from nuget.org, which is only unpacked, and check that `python -m venv` works. If it does not, use the python.org installer with `TargetDir` on D: and add it to the manifest, because an installer also writes to C: and the registry.
- Create `drones_tracker\.venv` from it before you open `START.bat`. The window accepts an existing `.venv` with Python 3.10. Then let its own setup install the packages.
- Extra packages for this plan: `filterpy` (needed by OC-SORT) and `scipy`.
- **WSL2 is not needed.** All three trackers run in the Windows environment. If a future competitor needs Linux, import a separate distribution with its disk on D: (`wsl --import <new name> D:\mmuav_work\wsl <rootfs file>`), record it, and never touch a distribution that was there before.

### 2.3 Manifest

Create `manifest.json` before the first change, and update it **before** each new item, not after.

- **First, a baseline:** what already exists. Python installations, WSL distributions, `git config --global -l`, scheduled tasks, stored credentials for GitHub (names only), `%USERPROFILE%\.claude` and similar tool folders, power settings.
- **Then every item you create outside `D:\mmuav_work`:** kind, exact path or name, time, the command that made it, how to remove it, and the old value if something was changed.
- The GitHub sign-in is always in it, even though its file lies inside the work folder: the approval on GitHub’s side and the browser session are outside.
- Never write a token, password or code into it.
- Something that was there before you came is never yours to remove.

### 2.4 When the work folder already exists

An earlier agent session may have started this work.

- **No `manifest.json` of this project inside:** stop and ask the owner. Change nothing.
- **With a manifest of this project:** first ask the owner to confirm that no other agent session is still working in the folder. Two must never work there at the same time. Then:
  1. **The first baseline stays valid. Never overwrite it** and never make a new one, because the computer already holds things from the earlier session. Only add new entries. If the baseline is missing or incomplete, stop and ask.
  2. Check what is really there: programs, downloaded files, results, running processes. Trust what you see more than the manifest, and add what is missing from it.
  3. **Clone:** check the address, the branches and local commits. If it is whole, keep it and run `git fetch origin` with the settings of 3.1, because this plan may be newer than the one in the clone. If it is broken or half finished, tell the owner and ask before replacing it.
  4. **Branch:** if `feature/mmuav-comparison` exists, continue on it after the no-AI-traces check on its commits. An older plan called it `feature/track3-comparison`. If you find that name, ask.
  5. **Login:** if the earlier session used a token or stored a GitHub login, add it to the manifest, use the browser sign-in of 3.1 from now on, and ask the owner to revoke the token.
  6. Tell the owner in a few lines what is done and what comes next, then continue with the first unfinished step.

## 3. Repository, branch and git rules

**Repository:** `https://github.com/ShlomiGanon/drones_tracker` (private).

| Branch | Purpose | Rule |
| --- | --- | --- |
| `installed-version` | Base of all work | Never change it |
| `feature/mmuav-comparison` | **Your working branch** | You create it, from `installed-version` |
| `feature/track3-eval` | Carries only this plan, `TRACK3_PLAN.md`, and the start prompt, `AGENT_PROMPT.md`. Temporary | Read it, never work on it, never bring it into your branch |
| `main` | Older installer kit with unrelated history | Never change it |

1. **First pass the no-AI-traces check below.** Do no other work before it passes.
2. Clone into `D:\mmuav_work\drones_tracker` (rule 9). A fresh clone already holds every branch, so it needs no extra fetch or pull. On 24 Dec 2026 the tip of `installed-version` was `a383f15` (29 Nov 2026). If it has moved, or if another branch apart from `feature/track3-eval` is newer, stop and ask.
3. Create the working branch by this exact name:

```bash
git checkout installed-version
git checkout -b feature/mmuav-comparison
git merge-base --is-ancestor origin/feature/track3-eval HEAD && echo "WRONG BASE - STOP"
```

4. Read the plan without bringing it into your branch: `git show origin/feature/track3-eval:TRACK3_PLAN.md`. A saved copy belongs in `D:\mmuav_work\notes`. **Never commit the plan or the prompt file.**
5. Use small, plain commits such as `feat: tracker runner` or `fix: write every frame`.
6. **No merging of any kind.** No merge, rebase, cherry-pick or pull request, in any direction. Never commit to, force-push or change another branch.
7. **Ask the owner and wait for a yes before each push.** Repeat the no-AI-traces check first. Push only `feature/mmuav-comparison`. Report the branch and last commit.
8. Do not commit data, weights, `outputs/`, results or videos. Keep them outside the clone.
9. **Login for cloning and pushing: through the browser** (3.1). No token has to be created or pasted. Show the owner the exact push command before you run it.
10. **At the very end** ask the owner whether to delete `feature/track3-eval`. Delete it only after a yes given at that point.

### 3.1 Sign in to GitHub in the browser

Git for Windows includes Git Credential Manager, which opens GitHub’s normal sign-in page. Check it with `git --version` and `git credential-manager --version`.

```bat
git -c credential.helper= -c credential.helper=manager -c credential.gitHubAuthModes=browser -c credential.credentialStore=dpapi -c credential.dpapiStorePath=D:/mmuav_work/gcm clone https://github.com/ShlomiGanon/drones_tracker.git D:/mmuav_work/drones_tracker
```

- **Before you run it,** write the planned sign-in into the manifest and tell the owner: a browser page will open, sign in to GitHub there and approve `Git Credential Manager`. A small window may ask first to continue in the browser.
- The owner does the sign-in. You never type, see or ask for a password or a code. Give the command enough time to wait.
- **On a shared computer the browser may already be signed in as someone else.** Ask the owner to check the account name on the page before approving.
- The settings apply to this one command. They do not change git’s global settings. The login is stored encrypted in `D:\mmuav_work\gcm`, not in Windows Credential Manager, so a GitHub login that was there before is neither used nor changed.
- Use the same `-c` settings for every command that contacts GitHub, such as a push. If C: was wiped, the stored login may be unreadable. Then the browser opens again.
- **This access is wide:** it covers all repositories of the owner’s account, also private ones. Use it only for this repository, and only for the clone and for pushes that got a yes. It is removed in the cleanup (13.2).
- **If no page opens,** let the owner run the same command in their own terminal window. If git or Credential Manager is missing, stop and ask. Only as a last resort the owner creates a token for this one repository, with `Contents: read and write` and a short expiry, and types it into the git prompt in their own window, with `git -c credential.helper=` so that nothing is stored.

### No AI traces: check before any work and before each push

Nothing on your working branch may mention Claude, Anthropic, an AI or an agent: commit messages, trailers, author or committer names, branch names, tags, comments, docs, configs or notebook metadata.

**Before the first change, verify and show the owner:**

- **Identity:** compare `git config user.name` and `user.email` (repo and global) with `git log -5 --format="%an <%ae> | %cn <%ce>" installed-version`. If they are missing or not the owner’s, stop and ask. Check that no `GIT_AUTHOR_*` or `GIT_COMMITTER_*` variable overrides them.
- **Attribution:** turn off automatic attribution in your tool (for Claude Code, `"includeCoAuthoredBy": false` and any similar setting). Write each commit message yourself.
- **Hooks and templates:** check `.git/hooks/`, `commit.template` and `core.hooksPath` for anything that adds text. Report it, do not delete it.
- **Signing:** check `commit.gpgsign` and `user.signingkey`. The existing commits are not signed. If a key belongs to a tool and not to the owner, stop and ask.
- **Your own files** (`CLAUDE.md`, `.claude/`, notes): list them in **`.git/info/exclude`**, not in `.gitignore`. A `.gitignore` entry would itself put the name in the diff.
- The existing window already has an “Install / Open Claude Code” button. Leave existing content as it is; the rule is about what you add.

**After the first commit and before each push, show this output.** The first command must show only the owner’s name. The other three must be empty:

```bash
git log installed-version..feature/mmuav-comparison --format="%h %an <%ae> | %cn <%ce>"
git log installed-version..feature/mmuav-comparison --format="%H%n%an <%ae>%n%cn <%ce>%n%B" | grep -niE "claude|anthropic|co-authored|generated with|\bai\b|agent|llm|gpt"
git diff -U0 installed-version..feature/mmuav-comparison | grep -E "^\+" | grep -niE "claude|anthropic|generated with|\bai\b-generated|llm"
git diff --name-only installed-version..feature/mmuav-comparison | grep -niE "claude|TRACK3_PLAN|AGENT_PROMPT"
```

If something slips in, tell the owner and fix it only in unpushed commits of this branch.

*Note for the owner: this is a college assignment, so check whether the college requires disclosing AI use.*

## 4. Data: 40 labelled MM-UAV sequences

### 4.1 What is available

Read on 24 Dec 2026 from the pages and files themselves, unless marked.

| Item | Where | Status |
| --- | --- | --- |
| Images, all 1,321 sequences | [ModelScope, JinjieGu/MM-UAV](https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/files): one ZIP split into 36 parts, `MMMUAV.z01` to `MMMUAV.z35` (10.74 GB each) and `MMMUAV.zip` (7.21 GB). Total 383.01 GB | The list opened without a sign-in. Apache 2.0 is shown. No separate test archive exists. **The download itself was not tried** |
| Mirror | [Baidu](https://pan.baidu.com/s/1xYzvams9X972rGBm-RgY_g?pwd=mmmm) | Not checked. Baidu usually asks for an account |
| Labels of all 121 test sequences | [Evaluation toolkit](https://github.com/JJGU2291/MM-UAV-Evaluation-ToolKit), commit `a468fb6`, folder `data/gt/MMMUAV` | Read and used |
| Published tracks of 13 trackers | Same toolkit, `data/trackers/MMMUAV-for-plot` | Read and used |

Each sequence has `rgb_frame` (640×360), `ir_frame` (640×512) and `event_frame` (346×260), synchronised at 30 frames per second, as JPG files. The dataset’s readme lists label folders `gt_rgb` and `gt_ir` beside them.

### 4.2 Fetch only the 40

A ZIP keeps its table of contents at the end, so single files can be read from the middle of a split archive without downloading the rest. Appendix A has a script for this, `fetch_sequences.py`. It was tested on a synthetic split archive with 23 parts and 68,460 files, over HTTP and from local parts, and all 5,705 extracted files were identical to the originals. **It has not been tested against ModelScope,** because that site could not be reached from the test machine.

Save it as `mmuav_eval/fetch_sequences.py` and run:

```bat
set SRC=https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/resolve/master
python fetch_sequences.py probe %SRC%
python fetch_sequences.py index %SRC% --cache D:\mmuav_work\data\cache
python fetch_sequences.py plan  %SRC% --cache D:\mmuav_work\data\cache --seqs eval_seqs.txt
python fetch_sequences.py get   %SRC% --cache D:\mmuav_work\data\cache --seqs eval_seqs.txt --out D:\mmuav_work\data
```

1. **`probe`** checks that the server answers partial requests, that there are 36 parts, and the real speed. Report all three to the owner.
2. **`index`** downloads the table of contents, roughly 1 GB by estimate, and prints the folder layout. The script expects each sequence under a folder called `test`. If the layout differs, adapt `wanted()` and tell the owner.
3. **`plan`** prints the exact size and the parts involved, and downloads nothing more. Expect about 12 GB for the 40, an estimate from the average size.
4. **`get`** extracts with size and checksum tests. Run it again after an interruption and it continues.

**If partial requests do not work,** show the owner the `probe` answer and offer these, in this order. Each needs a yes, because it is over 50 GB or needs an account:

- **Only the needed parts.** Available only if the table of contents can be read, which means downloading `MMMUAV.zip` whole (7.21 GB) and possibly `MMMUAV.z35`. Then `plan` names the parts, and `get` accepts a local folder with only those parts as its source.
- **The whole archive.** 383 GB on D:, plus about 12 GB for the 40 sequences. Never unpack all of it: run `get` with the local folder as the source. Compute the time from the measured speed first. At 100 MB/s it is a little over an hour, at 10 MB/s more than 10 hours.
- **The Baidu mirror,** with the owner’s own account and sign-in.

Delete nothing yet. Archive parts are removed in the cleanup, or earlier if the owner agrees.

### 4.3 The 40 sequences

The list is fixed now, before any result of ours exists. It is the first 40 of a random shuffle of the 121 test sequences: `random.Random(20261224).shuffle(sorted_names)`. It was drawn once and not chosen by who wins on it.

Run in this order, so that the first 10 or 20 stay a valid smaller sample. Save as `configs/eval_seqs.txt`, one name per line:

```text
0793 0373 0067 1811 0064 0049 0562 0292 1846 0042
1017 1085 0566 0003 1863 0071 0068 0026 1093 0406
0005 0569 0909 0322 0561 0563 1090 0939 0269 0324
0045 1816 0999 0408 0788 0912 1084 0996 0648 0335
```

The other 81 in the same shuffle, as `configs/rest_seqs.txt`. **Do not download or run them without a yes to the question in 4.5:**

```text
1092 1023 1842 0801 0062 0920 1088 0928 0339 1082
0921 0570 0281 0326 0320 1098 0336 0327 0332 0567
0935 0323 0571 0104 0938 0564 0048 0270 1866 1100
0046 0409 1200 0069 0321 0025 0794 1397 1087 0024
1840 1099 0930 0568 0997 0995 0065 0331 0565 0066
1089 0802 0922 0937 1091 0782 0328 0329 1014 1060
0319 0047 0280 1097 0806 0001 0070 1836 1083 0998
1859 0330 0023 0325 0789 0927 0714 1086 1101 0427
0063
```

How the 40 compare with the full test set, by the toolkit’s own attribute lists:

| Attribute | In the 40 | In all 121 |
| --- | --- | --- |
| Similar objects or clutter | 25 | 68 |
| Scale variation | 13 | 56 |
| Tiny target | 11 | 22 |
| Extreme target | 8 | 26 |
| Low illumination | 4 | 10 |
| Fast motion | 2 | 14 |
| Object overlap | 1 | 7 |

Fast motion and overlap are under-represented. Say so in the report.

**Never replace a sequence because of its score.** If one cannot be downloaded, take the next one from the second list and report it. This replacement needs no extra yes.

### 4.4 Weights and checks

- **Weights:** five files, listed with SHA256 in `repo/checksums.txt`. While the repository is private, `START.bat` asks for a token to download them. The browser sign-in of 3.1 does not replace that token. Prefer the way without a token: take them from the [authors’ Google Drive folder](https://drive.google.com/drive/folders/1MaQk8MA_63wHam6Bwr44NYHIg4pPl1qd), put them into `repo\weights`, and the setup accepts them if size and SHA256 match.
- **MMA-SORT was trained on the 1,200 training sequences.** The 121 test sequences were not used, so this is a fair test for it.
- **Confirm the data before a long run:** for each sequence the three folders hold the same number of images as `seqLength` in the toolkit’s `seqinfo.ini`; image sizes match 4.1; labels drawn on 3 frames of 5 sequences sit on the drones, in both cameras. A shift means wrong frame numbering.
- Map frames by sorted name to numbers 1 to N.

### 4.5 Ask before downloading more

Do this **after** the scores of the 40 and the clip are ready. It must not delay them. Ask the owner one question and wait:

> The 40 sequences are finished. Should I download more?
>
> 1. **Stay at 40.** Nothing more is downloaded.
> 2. **The other 81 test sequences:** [size] GB, about [time] to download and [time] to run. They make the result stronger, because together with the 40 they are the paper’s full test set.
> 3. **The whole archive:** 383 GB, about [time] to download. The other 1,200 sequences are the ones MMA-SORT was trained on, so they add no fair scores.

- Fill in real numbers: the size from `plan` with `rest_seqs.txt`, the times from the measured download and run speeds. By estimate the 81 are about 24 GB and have 174,351 frames.
- **No answer or a no means 40.** The reported result then stays the 40.
- With a yes to the 81: run them with the same code, weights and settings, reuse the finished 40, and publish the larger result only when all three trackers have finished all 121. Until then the 40 remain the reported result. Never mix the two in one table.
- With a yes to the whole archive: check the free space on D: first. Never use the training sequences for scores.
- Do not send the results notice or start the cleanup (13) before this question is settled.

## 5. The three trackers

| Name to use | What it is | Code | Weights |
| --- | --- | --- | --- |
| **MMA-SORT** | The paper’s model with all three cameras | The repository | Authors’ files |
| **BoT-SORT (on MMA-SORT’s detections)** | Well-known tracker, one camera at a time, appearance model on | Already inside the repository: `repo/tracker/bot_sort.py` for RGB, `bot_sort2.py` for IR. Nothing calls them today | Authors’ `multi_uav-rgb.t7` and `multi_uav-ir.t7` |
| **OC-SORT (on MMA-SORT’s detections)** | Well-known motion-only tracker, one camera at a time | [noahcao/OC\_SORT](https://github.com/noahcao/OC_SORT), commit `8462e7e729a93ccd3bd995c0a79a890336cb3a0b`, MIT | None needed |

**What this comparison measures.** All three get exactly the same boxes from the same detector. So it measures **tracking**: who keeps the right ID. It does not compare detectors. The paper did something similar: its tracking-by-detection competitors shared one set of detector weights. Our competitors get the fused two-camera detections, so **do not call them the paper’s BoT-SORT and OC-SORT entries**.

**Why not MOTIP,** the strongest competitor in the paper? No MOTIP weights for MM-UAV were found, and training is out of scope. Its published score belongs on the background slide only.

Both competitor trackers were started on synthetic boxes on 24 Dec, without the appearance model, and kept stable IDs. Nothing was run on real images.

### 5.1 One config file, still pluggable

`mmuav_eval/configs/competitors.json` is the **only** place that knows who the competitors are. It is a list, so one or two (or more) entries work, and one can be swapped without code changes.

```json
[
  {
    "status": "UNVERIFIED",
    "slug": "botsort",
    "display_name": "BoT-SORT (on MMA-SORT's detections)",
    "short_name": "BoT-SORT",
    "kind": "tracker_on_detections",
    "adapter": "mmuav_eval.adapters.botsort:BotSortAdapter",
    "source": "repo/tracker/bot_sort.py, repo/tracker/bot_sort2.py",
    "licence": "MIT",
    "weights": ["repo/weights/... see checksums.txt"],
    "settings": {"track_high_thresh": 0.1, "track_low_thresh": 0.1, "new_track_thresh": 0.7,
                 "track_buffer": 240, "match_thresh": 0.8, "proximity_thresh": 0.9,
                 "appearance_thresh": 0.2, "with_reid": true, "cmc_method": "none"},
    "on_empty_frame": "skip"
  },
  {
    "status": "UNVERIFIED",
    "slug": "ocsort",
    "display_name": "OC-SORT (on MMA-SORT's detections)",
    "short_name": "OC-SORT",
    "kind": "tracker_on_detections",
    "adapter": "mmuav_eval.adapters.ocsort:OcSortAdapter",
    "source": "https://github.com/noahcao/OC_SORT @ 8462e7e",
    "licence": "MIT",
    "weights": [],
    "settings": {"det_thresh": 0.6, "max_age": 30, "min_hits": 3, "iou_threshold": 0.3,
                 "delta_t": 3, "asso_func": "iou", "inertia": 0.2, "use_byte": false},
    "on_empty_frame": "update_with_empty"
  }
]
```

- An entry becomes `READY` only after its source commit, weights SHA256 and one-sequence test are recorded.
- If any entry is not `READY`, the comparison refuses, names what is missing, exits with code 4 and creates nothing.
- **The settings are fixed before the first score** and are never tuned on these sequences. BoT-SORT uses the authors’ values for this dataset. OC-SORT uses its own published defaults, because the paper does not give the ones it used. State both in the report.
- One extra row is allowed, clearly labelled as a sensitivity check: OC-SORT with `det_thresh` 0.3, the detector’s own threshold. Decide before seeing any score whether to run it.

### 5.2 Interface

```python
class TrackerAdapter(Protocol):
    slug: str
    display_name: str

    def validate(self) -> list[str]:
        """Return every problem found. An empty list means ready to run."""

    def describe(self) -> dict:
        """Source commit, weights and SHA256, settings, versions."""

    def run_sequence(self, seq: SequenceInput, detections: Path, camera: str,
                     out_file: Path) -> RunResult:
        """Read saved boxes (and images if needed) and write one canonical file."""
```

A stub adapter that replays result files is kept for tests. It writes to `outputs\STUB_...`, and marks everything `STUB - NOT A REAL RESULT`.

### 5.3 Notes for the two adapters

- **BoT-SORT needs a real `GMC` class.** The repository’s adapter replaces `tracker.gmc` with a stub that raises an error, because MMA-SORT does not use it. After `shims.install()`, load the authors’ own `repo/tracker/gmc.py` by path and put it into `sys.modules["tracker.gmc"]` before importing `bot_sort`. With `cmc_method` `none` it changes nothing in the picture. This was tested.
- `bot_sort.py` also reads `args.name`, `args.ablation`, `args.benchmark` (`MMMUAV`) and `args.device`.
- **OC-SORT:** copy only `ocsort.py`, `association.py` and `kalmanfilter.py` into `mmuav_eval/third_party/ocsort/`, with its `LICENSE` and the commit. Pass `[x1, y1, x2, y2, score]` with score = objectness × class score, and the same size for `img_info` and `img_size`, so it rescales nothing. Do not apply its demo’s minimum box area: it would delete real tiny drones.
- All three write unfiltered results. No minimum area for any of them.

## 6. Running

### 6.1 Two stages

**Do not edit the authors’ files.** Copy the loop from `repo/tools/masort-multi2-event.py` into `mmuav_eval/detect.py`, keep licence and credit, and mark it as modified.

1. **Detection pass (GPU, once).** For each frame run the two-camera detector with the authors’ settings and save the boxes of both cameras: all 7 columns, 32-bit floats, after division by the scale and before any tracker. One file per sequence and camera, plus a counter of processed frames.
2. **Tracker passes.** Each tracker reads the same saved boxes. MMA-SORT also reads the RGB, IR and Event images, BoT-SORT the RGB and IR images, OC-SORT none.

Run RGB and IR as two separate trackers, as the authors do: `MASORT` and `MASORT2`, `BoTSORT` and `BoTSORT2`, and two `OCSort` objects. Use a new process or new objects for each sequence.

### 6.2 MMA-SORT with all three cameras

The repository already supports it: `repo/scripts/run_video.py --rgb <folder> --ir <folder> --event <folder>`. The authors’ settings for the DefConv variant, from `repo/script/final_def.sh`:

```text
--conf 0.3 --track_high_thresh 0.1 --track_low_thresh 0.1 --new_track_thresh 0.7
--appearance_thresh 0.20 --proximity_thresh 0.9 --use_recent True
--with-reid --fuse --use_iou_3 --use_event_3 --use_app_3
```

Keep the defaults for the rest: track buffer 240, match threshold 0.8, event threshold 0.4, no camera motion compensation, 640 input. The paper’s text gives a motion threshold of 0.2, while this script passes none, so the code’s default of 0.4 applies. Keep the script’s behaviour and record it.

What the copy changes, each as its own commented step:

- **Write every frame.** The original keeps only frames where `frame_id % 20 == 1` (lines 249 and 286). Videos need all frames. Scoring filters later (7.1).
- **No images are written.** The original draws every frame, and the adapter saves them by default.
- **Frames without detections:** the original does not call the tracker at all. Keep this for MMA-SORT and BoT-SORT. OC-SORT’s own documentation asks for a call on every frame, so give it an empty list.

### 6.3 Equality test

On one real sequence, run the original loop through `run_video.py` and the new two-stage code with the same settings. Keep frames where `frame % 20 == 1` and compare frame, ID and box, for both cameras. They must be identical at the original’s two decimals. IDs may differ only by a constant renumbering, which you must show. **Do not start the 40 before this passes.**

Then compare with the published MMA-SORT (DefConv) track file of the same sequence from the toolkit. Small differences are possible, because GPU and library versions differ. Report them.

### 6.4 Systems and switches (for the second button)

| Code | Menu line | Switch | When OFF |
| --- | --- | --- | --- |
| DET | `DET - Dual-YOLOX detector: finds UAV boxes in each frame` | Locked ON | n/a |
| OGAA | `OGAA - Offset-Guided Adaptive Alignment: aligns RGB and IR feature maps` | Locked ON | n/a |
| ADFM | `ADFM - Adaptive Dynamic Fusion Module: fuses raw and aligned features` | Locked ON | n/a |
| KF | `KF - Kalman Filter: predicts where each track will be next` | Yes | Predicted box = last observed box |
| AREID | `AREID - Appearance Re-ID (ResNet18): tells similar UAVs apart` | Yes | No appearance cost anywhere |
| MREID | `MREID - Motion cue from the Event camera, used in stage 3` | Yes | `--use_event_3` is not passed. This is row 5 of the paper’s Table III |
| A1 | `A1 - Association stage 1: matches detections to active tracks` | Yes | Skipped |
| A2 | `A2 - Association stage 2: re-links leftovers to lost tracks by appearance` | Yes, needs AREID | Skipped |
| A3 | `A3 - Association stage 3: confirms new tracks` | Yes | New tracks are confirmed by IoU only |
| TB | `TB - Long track buffer (240 frames); OFF = 30 frames` | Yes | Buffer 30 |

- OGAA and ADFM stay locked: no published weights were trained without only one of them.
- AREID off also turns A2 off, with a message. The original computes appearance distance unconditionally in stages 2 and 3 and would crash, so handle it in a copied tracker, `mmuav_eval/mmasort/`, never in the authors’ files.
- At least one of A1 and A2 stays ON.
- **With every system ON, the original trackers run, not the copies.** The main result must not depend on this section. Build the switches after the scores.

### 6.5 Progress messages

The owner wants to know, while you work, how much is done and how long it will still take.

- **At every 10%, send a short message in the chat:** percent done, estimated time left, the current stage, finished sequences out of 40, and any failure. Example: `Detection 30%, about 1 h 10 min left. 12 of 40 sequences, no failures.`
- **Three kinds of work report this way:** the download, the runs (detection, then each tracker) and the video rendering. Percent and time are for the current stage, so always name the stage. Add the time for the whole run once every stage has a measured speed.
- **The percent is counted, never guessed:** processed frames divided by all frames of the list (87,000 for the 40), and for the download the finished reads divided by all reads.
- **The time left is calculated again for every message,** from the real speed of this run so far: what is left divided by that speed. After a restart, count only the work since the restart. Say “about”, because it is an estimate.
- Every script writes `progress.json` after each finished unit: stage, done, total, percent, seconds left, finished sequences, failures, time. You read this file and never stop a run to look.
- Run long work in the background, look at the file at regular intervals, and report a failure at once instead of at the next 10%.
- If your tool cannot send a message by itself while a run is going, say so before the run. Then open a second window for the owner with `python -m mmuav_eval.cli progress --watch`, which shows the same line.

## 7. Scoring

### 7.1 Which frames count

The labels exist almost only on frames where `frame % 20 == 1`. About 0.9% of the labels lie on other frames. The authors score the same way, and their published tracks hold only those frames.

- **Before scoring, keep only rows with `frame % 20 == 1`.** Otherwise every correct box on an unlabelled frame would count as a false alarm.
- Keep the full tracks for the videos. Store both: `tracks_full\` and `tracks_scored\`.
- The 0.9% on other frames count as misses for all three trackers alike. Do not remove them, so that our numbers stay comparable with the published ones.
- **Score RGB results on RGB labels and IR results on IR labels.** Always two tables, never one average.

### 7.2 Check the evaluator first

Use the authors’ toolkit at commit `a468fb6`, the same one that `START.bat` can download: HOTA, CLEAR and Identity, threshold 0.5. With a new NumPy it fails on `np.float` and `np.int`. Set these two aliases in your own wrapper, after importing SciPy, and never touch `np.bool`. Do not edit the toolkit.

Score the published tracks with your wrapper. It must give the numbers below. They were computed on 24 Dec with this toolkit, and the column for all 121 equals the paper’s Table II.

| Published tracks | RGB, all 121: HOTA / MOTA / IDF1 / switches | RGB, our 40 | IR, all 121 | IR, our 40 |
| --- | --- | --- | --- | --- |
| MMA-SORT (DefConv) | 56.15 / 63.26 / 74.92 / 159 | 57.73 / 66.26 / 77.02 / 55 | 66.57 / 79.48 / 83.75 / 131 | 69.96 / 81.03 / 87.37 / 30 |
| MOTIP | 53.04 / 62.72 / 65.06 / 581 | 54.11 / 65.63 / 65.70 / 222 | 59.67 / 76.54 / 70.23 / 832 | 62.89 / 78.41 / 74.54 / 239 |
| BoT-SORT | 44.38 / 60.88 / 51.89 / 988 | 48.05 / 64.44 / 57.39 / 316 | 53.93 / 78.18 / 58.52 / 968 | 57.99 / 79.21 / 62.71 / 277 |
| OC-SORT | 42.70 / 59.51 / 47.68 / 1592 | 46.19 / 64.01 / 52.39 / 479 | 52.97 / 76.40 / 55.82 / 1453 | 56.63 / 77.92 / 58.99 / 402 |

**These are not our results.** They show that the evaluator is right, and what to expect:

- Our MMA-SORT run on the 40 should land close to 57.7 RGB and 70.0 IR HOTA. If it is more than about 1 point away, find the reason before reporting anything.
- Our BoT-SORT and OC-SORT will differ from this table, because they get better boxes. The nearest published setup is the paper’s Table III row “+Appearance ReID” (fused detector with BoT-SORT and appearance model): 45.44 RGB and 53.50 IR HOTA on all 121.
- All trackers score a little higher on the 40 than on all 121. The 40 are slightly easier, and the order of the trackers stays the same.

### 7.3 What to report

HOTA, DetA, AssA, MOTA, IDF1, ID switches, false alarms, misses, for each tracker and camera, over all 40 together. Add a per-sequence table and, for each competitor, on how many of the 40 sequences MMA-SORT has the higher HOTA. Write the number of sequences beside every score.

`check_results.py` first checks every file: one per sequence and camera, 9 numeric fields or more, whole frame numbers from 1 to `seqLength`, no duplicate (frame, ID), positive sizes, no blank lines. Zero rows is a warning, not an error.

### 7.4 Output folder

```text
D:\mmuav_work\outputs\
  <YYYYMMDD-HHMM>_compare_40\
    config.json            systems, settings, sequence list, git commit, weights + SHA256,
                           GPU, versions, commands
    detections\<SEQ>_<camera>.npz
    mmasort\  botsort\  ocsort\
      tracks_full\<camera>\<SEQ>.txt
      tracks_scored\<camera>\<SEQ>.txt
      metrics\summary.csv  per_sequence.csv
      videos\<camera>\<SEQ>.mp4
      logs\run_log.json    status, seconds, frames processed, errors
    progress.json          stage, done, total, percent, seconds left (6.5)
    comparison\comparison.md  comparison.csv
    side_by_side\          section 9
  REPORT.md  README.txt  SHA256SUMS.txt
```

One line per box: `frame,id,x,y,w,h,score,-1,-1,-1`, frames from 1, top-left corner, original pixels of that camera.

## 8. Command line and two buttons

**The command line is the core.** You run the whole comparison with it. The window is a thin layer for running MMA-SORT on the owner’s own files. All text is in English.

```bash
python -m mmuav_eval.cli detect  --fixed-list 40
python -m mmuav_eval.cli track   --tracker mmasort --fixed-list 40     # or botsort, ocsort
python -m mmuav_eval.cli compare --fixed-list 40                       # everything, resumes
python -m mmuav_eval.cli clip    --candidates 3                        # section 9
python -m mmuav_eval.cli run     --systems KF,AREID,MREID,A1,A2,A3,TB --input-list <file>
python -m mmuav_eval.cli plan    <same arguments> --json               # inspects, runs nothing
python -m mmuav_eval.cli progress --watch                              # percent and time left, live
python -m mmuav_eval.cli systems --json
python -m mmuav_eval.cli competitor-status
```

`compare` accepts only a fixed list, never picked files.

### 8.1 Two new buttons in `START.bat`

Build them after the scores.

| Button | Action |
| --- | --- |
| `MM-UAV: Run MMA-SORT` | Runs MMA-SORT with all systems ON on the picked files |
| `MM-UAV: Run with Selected Systems` | Opens the systems form first, then the same |

1. Add two entries to `$items` in `Show-MainMenu`, before `exit`, and two cases to the `switch ($choice)` at the end of the file. Each case calls one new function.
2. Keep the text, order and action of all six existing buttons. The window is 440×520 with buttons 66 px apart, so eight need about 650 px. If that does not fit the screen, use a second column.
3. Reuse `Test-Ready`, `Pick-File`, `Pick-Folder`, `Show-Message`, `Ask-OkCancel` and `Invoke-Live`.
4. Keep the file plain ASCII with CRLF line endings, compatible with Windows PowerShell 5.1.
5. Write picked paths to a UTF-8 text file and pass `--input-list`. This avoids problems with quotes and Hebrew file names.
6. **Systems form:** one checkbox per line from `systems --json`, locked ones greyed out, plus `All on`, `OK`, `Cancel`. The rules of 6.4 are checked in Python.
7. Add no button, menu line or message about a comparison or a competitor.
8. Test every existing button after the change.

### 8.2 What the two buttons accept

Ask first: `Yes = a folder`, `No = video files`, `Cancel`.

| What was picked | How it is used |
| --- | --- |
| One sequence folder with `rgb_frame`, `ir_frame`, `event_frame` | One item |
| A folder of such sequence folders | Each is one item |
| Video files | Ask in turn for the RGB file, then IR, then Event, as the existing window does. IR and Event can be skipped |

- **Missing cameras:** the repository also runs with RGB only, RGB+IR and RGB+Event. Show which cameras are used, and turn MREID off when there is no Event input.
- The streams must have the same number of frames. If not, say so and skip the item.
- Copy or decode picked items into `D:\mmuav_work\temp` under a safe name, and delete that copy afterwards.
- Before the start, show systems, items and frames, cameras, output folder, and the time from measured speed or `not measured yet`.
- Output goes to `outputs\<YYYYMMDD-HHMM>_run_<SYSTEMS>\` with the same inner structure as in 7.4. **Such a run never enters `REPORT.md`.**
- **Never compute or estimate a score without labels.** If a picked sequence is one of the toolkit’s test sequences, with matching frame count and image size, scores may be shown. Otherwise write `NO SCORES - no ground-truth labels for this video` and create no `metrics` folder.

## 9. Side-by-side video: all three trackers on one clip

One 15-second video shows **MMA-SORT, BoT-SORT and OC-SORT on the same frames**, with one ID bar for each. When a tracker gives a drone a new ID, its bar changes colour.

### 9.1 What can be proven, and where

Labels exist only every 20 frames, about every 0.67 seconds. So a miss or an ID switch can be **confirmed only on a labelled frame**. Between two labelled frames we see what a tracker drew, not whether it was right.

On each labelled frame, match boxes to labels with the Hungarian algorithm at IoU ≥ 0.5, keeping the previous pairing while it is still valid, as CLEAR-MOT does.

- **MISS:** a drone that was matched on the previous labelled frame, or that is unmatched on its first 2 labelled frames, is unmatched now. Count it once, at its start.
- **ID SWITCH:** a drone is matched to a different ID than at its last match. The number per sequence must equal the toolkit’s ID switches. Explain any difference.
- **The real change happened somewhere in the 20 frames before.** The caption gives the labelled frame and says `confirmed at frame 341`, never `happened at`.
- Nothing between labelled frames is ever counted, paused on or called a miss or a switch.

### 9.2 The ID bars

- Three bars under the panels, one per tracker, same time axis, for the clip’s main drone. If the clip follows two drones, each tracker gets two thin rows.
- **The bar is cut into steps of 20 frames.** Each step takes the colour of the ID that was matched at the labelled frame where the step starts. The box of that ID has the same colour in the picture.
- **Empty step:** the drone was not matched at that labelled frame.
- **Red tick:** a confirmed event, exactly at its labelled frame.
- Colours belong to IDs within one tracker. The same colour in two bars does not mean the same ID. Write the ID number into the first step of each colour.
- Thin marks show the labelled frames. Legend: `colour = track ID, empty = not matched, red tick = confirmed event, checked every 20 frames`.
- Draw the bars progressively with a white playhead that stands still during a pause.

### 9.3 Layout, readable at 1080 px

The video is 1920×1080. The images are 640 px wide, so three fit side by side at full size.

| Part | Height |
| --- | --- |
| Title row: tracker name, `misses: n   ID switches: m` | 80 px |
| Three panels: MMA-SORT, BoT-SORT, OC-SORT (IR 640×512, RGB 640×360 centred) | 512 px |
| Captions, up to one line per tracker | 120 px |
| Three bars with names on the left, 72 px each with spacing | 270 px |
| Legend and the note `Selected 15-s example (seq X, frames a-b) - see full metrics` | 98 px |

- **On an event:** freeze all three panels for 1 second, thick red border on each panel with an event, red circle on the drone, and a caption such as `BoT-SORT: ID SWITCH - UAV GT#7: ID 15 -> 22, confirmed at frame 341`. Several events on one labelled frame share one pause.
- The length of 15 seconds includes the pauses. So the source part is 15 seconds minus 1 second per pause.
- Tiny drones: add a 3× zoom inset of the main drone in a corner of each panel, the same region in all three.
- Predicted boxes come from the full tracks on every frame. White label boxes appear only on labelled frames.
- H.264 MP4, 30 frames per second. Save the finished bars also as PNG, and the events as CSV: frame, tracker, event, label ID, old ID, new ID, box.

### 9.4 Choosing the clip

The goal is a clear example of **why** MMA-SORT keeps an ID and the others lose it.

1. **Write the hypotheses first,** in `selection.md`, from the code: MMA-SORT stage 2 re-links by appearance without a distance limit, while BoT-SORT accepts appearance only when boxes still overlap; OC-SORT uses motion only and forgets a lost track after 30 frames, MMA-SORT after 240; Event motion helps confirm new tracks.
2. Slide a window over the 40 sequences in steps of 20 frames, starting on labelled frames. A window has only about 20 labelled frames, so a single event already matters.
3. **A window qualifies if** at least one competitor has a confirmed ID switch or miss, MMA-SORT has fewer confirmed events than **each** competitor, one hypothesis is visible, the drone is easy to see, the labels cover the drone through the whole window, and there are at most 4 pauses. Prefer windows where both competitors fail.
4. If no window beats both competitors, tell the owner and show the best one against a single competitor, with the third tracker’s real result still on screen.
5. **Show the owner the top 3 and wait** for a choice: sequence, frames, confirmed events per tracker, the reason in one sentence, 2 stills, the finished bars.

**Honesty:** it is a selected example, and the note on the screen says so. The full table stays unchanged, also where a competitor wins.

### 9.5 Annotated videos of single trackers

Same style, one per sequence and camera, resumable, always after the scores.

## 10. Report

`REPORT.md` holds: data source and date, the sequence list and how it was drawn; for each tracker the source commit, weights with SHA256, every setting and command; GPU, versions and measured speed; the RGB and IR tables; the per-sequence table; and these notes:

1. **What was compared.** The same detections for all three. The result is about tracking, not detection.
2. **Settings.** MMA-SORT and BoT-SORT use the authors’ values for this dataset, OC-SORT its published defaults. Nothing was tuned by us.
3. **Sample.** 40 of 121 test sequences, drawn at random with a fixed seed. Fast motion and overlap are under-represented.
4. **Information.** MMA-SORT also uses the Event camera. The competitors see one camera each for tracking, although their boxes come from the two-camera detector.
5. **Labels** every 20 frames, scored the authors’ way.
6. **Not the paper’s table.** Our competitors are not the paper’s entries, and the strongest one, MOTIP, could not be run because no weights for this dataset were found.

Call MMA-SORT “the paper’s model, adapted by me”, not a model of the owner’s own. Report the result as it is, also if a competitor wins somewhere.

**Background slide, separate file `background_published.md`:** the paper’s own table, labelled `Published by the authors (Table II), not our run`.

## 11. `START.bat` without a token

Today the window asks for a GitHub token whenever weights are missing, even if the repository were public. Change this on the working branch, after the scores:

1. **Weights already in `repo\weights`** and correct: go on, as today.
2. **Otherwise try without a token.** Ask GitHub for the release `weights-v1` with no `Authorization` header. If it is visible, download the files without a login.
3. **If it is not visible,** show two choices: `Get the files from the authors’ page`, which opens their Google Drive folder and then checks the files the user placed in `repo\weights`, and `I have a token (private repository)`, which is today’s path, unchanged.
4. Keep the size and SHA256 checks for every path. Put the authors’ link into `setup\config.txt`, and correct the messages that say the project is private.
5. Test: no token and files present; no token and files missing; the token path while the repository is private.

A public user gets the weights **from the authors**, not from us, because no licence for them was found.

## 12. Publishing, after the runs

**The owner chose publishing as the last stage. That is not yet a yes to publish.** Creating the public repository, pushing to it and making it visible each need a yes at that moment. Publishing must not delay the runs or the talk. It can also be done later from another computer.

**Approach:** a new, clean repository made from the tested files, with one fresh commit and no old history. The old repository stays private with its release.

**Must not reach the public repository:**

- `feature/track3-eval` with `TRACK3_PLAN.md` and `AGENT_PROMPT.md`, which mention Claude;
- the release `weights-v1` and any weight file;
- the old history, which holds personal email addresses, and `install/history/ourwork.bundle` on `main`, which holds more of them;
- `outputs`, data, logs, the manifest and personal paths.

**Must be there:** `repo/LICENSE` and `NOTICE.md`; the MIT notices of BoT-SORT and OC-SORT; credit and link to the paper and the dataset; a README without the token section, tested on a clean Windows user.

**Commit address:** GitHub’s no-reply address of the owner, set only for this repository.

**Still the owner’s decisions:**

1. The name of the new repository.
2. Whether only the `installed-version` line of work is published. Suggested: yes, without `main`.
3. The licence for the owner’s own code. Suggested: Apache 2.0, like the authors’ code.
4. How users get the weights. Suggested: by hand from the authors’ page first (section 11).
5. Whether the existing `Install / Open Claude Code` button stays in the public version.
6. Whether our result tables and the clip are included.
7. Whether the college allows the assignment to be public.

Before making it visible, scan all files and the single commit for email addresses, user names, computer names, tokens, weight files and the words of the no-AI-traces check, and show the owner the output. Making it visible is the owner’s own click. Copies made by others cannot be recalled later.

## 13. Results notice and cleanup

Anything that must be pushed or published from this computer happens before this section, or later from another one. The question in 4.5 must be settled first.

### 13.1 Hard stop: tell the owner to take the results

When the runs are finished and the owner has answered the question in 4.5, write `README.txt` and `SHA256SUMS.txt` into the results folder and send this notice. **Then wait.**

> The runs are finished. Your results are in `D:\mmuav_work\outputs`. It holds: [list of the main files], [number] files, [size] GB. Please go and copy this folder to your own storage now. `SHA256SUMS.txt` lets you check your copy. I will delete nothing until you tell me explicitly to start the cleanup. After the cleanup the results cannot be recovered from this computer.

- Fill in the real path, contents and size. Name separately what is large and optional, such as videos.
- You do not copy the results anywhere yourself.
- Also list unpushed commits and ask whether to push them.
- **Only an explicit go-ahead for the cleanup, given after this notice, counts.** Silence, an earlier yes or a general “continue” does not. If the answer does not say that the results were taken, ask once.

### 13.2 Cleanup, in this order

1. **Stop** your own running processes, by the process IDs you recorded.
2. **Dry run.** List exactly what will be removed: `D:\mmuav_work` with its size, and every manifest item. Compare with the baseline. Show the list to the owner. Anything unclear stays until the owner decides.
3. **Undo what is outside the folder,** one manifest item at a time: installed programs through their own uninstaller, your own WSL distribution with `wsl --unregister <its exact name>`, scheduled items, changed power settings back to the old value, git identity or settings that you added.
4. **GitHub login.** Do this after the last push. Remove `D:\mmuav_work\gcm` and `github_token.dat`. Then ask the owner to do two things: on GitHub, open Settings, Applications, Authorized OAuth Apps and revoke `Git Credential Manager`, and sign out of GitHub in the browser on this computer. Revoking makes a stored login useless even if a copy survived. If the owner had already approved this app before, on another computer, revoking signs that one out too, so say this first. If a token was created, it is revoked as well. Never remove a GitHub login that the baseline lists.
5. **Remove the work folder** by its full literal path, never through a variable or a wildcard. First check that the path is exactly `D:\mmuav_work`, that it is not a link, and that no link inside points elsewhere.
6. **Recycle Bin:** remove only the entries that came from your items. Never empty it.
7. **Your own tool last:** sign out, then remove its settings, history and program only if the manifest shows that you put them there. If this ends your session, give the owner the short commands first and let them run these.
8. **Check** that every item of the dry-run list is gone, and give a short report: removed, kept and why, not verified.

**Never delete** anything that was there before, a whole drive, a user folder, Downloads as a whole, another person’s files or anything on a network share. When you are not sure whose it is, leave it and ask.

**Be honest about the limits:** this is ordinary deletion, not secure erasure. Specialist tools might recover data, and Windows keeps its own logs and recent-files lists. Never run disk-wiping tools on this computer.

### 13.3 Short version if time runs out

Works at any moment, also in the middle of a run, and takes a few minutes:

1. Stop the runs. Finished sequences are valid results.
2. Send the notice of 13.1, with what is finished and what is not. Wait for the go-ahead.
3. Remove the login (step 4), then the manifest items, then the work folder, then check.

If the owner has to leave before that, tell them plainly what is still on the computer and that `Git Credential Manager` must be revoked on GitHub, which works from any phone. Signing out of the browser is possible only on this computer, so ask for that first.

## 14. Acceptance checks

**Before the 40 start**

1. No-AI-traces check passed, work folder and manifest exist, nothing new on C: that the manifest does not list.
2. The evaluator reproduces the table in 7.2.
3. The equality test in 6.3 passes.
4. One sequence runs through all three trackers and both cameras, passes `check_results.py`, and looks right on 5 drawn frames. This also gives the speed, and its result counts towards the 40.
5. Stopping in the middle and starting again repeats no finished sequence.

**Before results are shown**

6. All three trackers have the same finished sequences and read the same detection files.
7. The processed-frame counters equal the image counts.
8. MMA-SORT on the 40 is close to the expected values in 7.2, or the difference is explained.
9. Every number in `REPORT.md` can be traced to a file in `outputs`.
10. In the side-by-side video, every colour change in a bar matches an ID switch or a return under a new ID in the events file, every pause lies on a labelled frame, and all three panels show the same frame. The owner has seen 4 stills first.

**Buttons**

11. The six existing buttons work unchanged. The two new buttons and the command line give identical tracks. A folder with a Hebrew name works, and an unlabelled item gets no score file.
12. The window contains no comparison button and no competitor name.

**Report to the owner after:** the first check (step 1), the probe with real speed, the one-sequence check with a time estimate, every 10% of long work, the scores, the clip shortlist, the question whether to download more (4.5), and the results notice.

## Appendix A. `fetch_sequences.py`

Standard library only, Python 3.10 or newer. Tested as described in 4.2.

```python
"""Extract chosen sequences from the split MM-UAV archive without unpacking all of it.

SOURCE is either the base URL of the parts (read with HTTP ranges) or a folder that
already holds the needed parts. Python 3.10+, standard library only.

  python fetch_sequences.py probe  SOURCE
  python fetch_sequences.py index  SOURCE --cache DIR
  python fetch_sequences.py plan   SOURCE --cache DIR --seqs LIST.txt
  python fetch_sequences.py get    SOURCE --cache DIR --seqs LIST.txt --out DIR
"""
import argparse, collections, http.client, mmap, re, struct, sys, time, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SLACK = 1024                # room for a local extra field longer than expected
MERGE_GAP = 1 << 20         # read through gaps up to 1 MB instead of a new request
BLOCK = 32 << 20            # target size of one read


class Source:
    """The parts, addressed as (disk, offset) or as one continuous file."""

    def __init__(self, base, stem, parts):
        self.base, self.remote = base, base.startswith("http")
        self.names = [f"{stem}.z{i:02d}" for i in range(1, parts)] + [f"{stem}.zip"]
        self.sizes = {}

    def _http(self, name, first, last):
        url = f"{self.base.rstrip('/')}/{name}?view=false"
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, headers={"Range": f"bytes={first}-{last}"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    if r.status != 206:
                        sys.exit(f"STOP: {name} answered {r.status}, not 206. Ranges are not supported.")
                    total = int(r.headers["Content-Range"].rsplit("/", 1)[1])
                    data = r.read()
                if len(data) != min(last, total - 1) - first + 1:
                    raise OSError("short read")
                return data, total
            except (OSError, http.client.HTTPException) as err:
                if getattr(err, "code", None) in (401, 403, 404, 416) or attempt == 5:
                    raise
                time.sleep(2 ** attempt)

    def size(self, disk):
        if disk not in self.sizes:
            name = self.names[disk]
            self.sizes[disk] = (self._http(name, 0, 0)[1] if self.remote
                                else (Path(self.base) / name).stat().st_size)
        return self.sizes[disk]

    def read(self, disk, offset, length):
        """Read length bytes, continuing into the next parts when needed."""
        out = []
        while length > 0 and disk < len(self.names):
            n = min(length, self.size(disk) - offset)
            if n > 0:
                if self.remote:
                    out.append(self._http(self.names[disk], offset, offset + n - 1)[0])
                else:
                    with open(Path(self.base) / self.names[disk], "rb") as f:
                        f.seek(offset)
                        out.append(f.read(n))
                length -= n
            disk, offset = disk + 1, 0
        return b"".join(out)


def directory(src):
    """Return (entries, size, disk, offset) of the central directory."""
    last = len(src.names) - 1
    tail_len = min(src.size(last), 1 << 17)
    tail = src.read(last, src.size(last) - tail_len, tail_len)
    i = tail.rfind(b"PK\x05\x06")
    if i < 0:
        sys.exit("STOP: no end-of-directory record. Wrong file or wrong part count.")
    ndisk, cd_disk, _, n, size, off = struct.unpack("<HHHHII", tail[i + 4:i + 20])
    j = tail.rfind(b"PK\x06\x07", 0, i)
    if j >= 0:
        d64, o64, total = struct.unpack("<IQI", tail[j + 4:j + 20])
        rec = src.read(d64, o64, 56)
        if rec[:4] != b"PK\x06\x06":
            sys.exit("STOP: bad zip64 record")
        ndisk, cd_disk, _, n, size, off = struct.unpack("<IIQQQQ", rec[16:56])
    if ndisk != last:
        sys.exit(f"STOP: the archive says it has {ndisk + 1} parts, not {last + 1}")
    return n, size, cd_disk, off


def cache_directory(src, cache):
    cache.mkdir(parents=True, exist_ok=True)
    n, size, disk, off = directory(src)
    path = cache / "central_directory.bin"
    if not path.exists() or path.stat().st_size != size:
        tmp = path.with_suffix(".part")
        done = tmp.stat().st_size if tmp.exists() else 0
        with open(tmp, "ab") as f:
            while done < size:
                d, o = disk, off + done
                while o >= src.size(d):
                    o, d = o - src.size(d), d + 1
                chunk = src.read(d, o, min(BLOCK, size - done))
                f.write(chunk)
                done += len(chunk)
                print(f"\rdirectory {done >> 20} of {size >> 20} MB", end="", flush=True)
        print()
        tmp.replace(path)
    return path, n


def entries(path, expected):
    """Yield (name, method, crc, csize, usize, disk, offset) for every file."""
    count = 0
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        p = 0
        while p + 46 <= len(m) and m[p:p + 4] == b"PK\x01\x02":
            method, = struct.unpack_from("<H", m, p + 10)
            crc, cs, us, nl, xl, cl, disk = struct.unpack_from("<IIIHHHH", m, p + 16)
            off, = struct.unpack_from("<I", m, p + 42)
            name = m[p + 46:p + 46 + nl].decode("utf-8", "replace")
            x, end = p + 46 + nl, p + 46 + nl + xl
            while x + 4 <= end:
                tag, ln = struct.unpack_from("<HH", m, x)
                if tag == 1:
                    q = x + 4
                    if us == 0xFFFFFFFF: us, = struct.unpack_from("<Q", m, q); q += 8
                    if cs == 0xFFFFFFFF: cs, = struct.unpack_from("<Q", m, q); q += 8
                    if off == 0xFFFFFFFF: off, = struct.unpack_from("<Q", m, q); q += 8
                    if disk == 0xFFFF: disk, = struct.unpack_from("<I", m, q)
                x += 4 + ln
            p = end + cl
            count += 1
            if not name.endswith("/"):
                yield name, method, crc, cs, us, disk, off
    if count != expected:
        sys.exit(f"STOP: read {count} directory entries, expected {expected}")


def wanted(path, n, seqs):
    found, parents = [], collections.defaultdict(set)
    for e in entries(path, n):
        parts = e[0].split("/")
        for k, part in enumerate(parts[:-1]):
            if part in seqs and k and parts[k - 1].lower() == "test":
                found.append(e)
                parents[part].add("/".join(parts[:k]))
                break
    missing = sorted(seqs - parents.keys())
    if missing or any(len(v) > 1 for v in parents.values()):
        sys.exit(f"STOP: missing {missing} or found in two places. Run index and check the layout.")
    return found


def blocks(items):
    """Group files that lie close together into single reads."""
    items = sorted(items, key=lambda e: (e[5], e[6]))
    group, first, last = [], 0, 0
    for e in items:
        a = (e[5] << 40) + e[6]          # part number and offset in one number
        b = a + 30 + len(e[0].encode()) + SLACK + e[3]
        if group and (a - last > MERGE_GAP or b - first > BLOCK):
            yield group, first, last
            group = []
        if not group:
            first, last = a, b
        group.append((e, a))
        last = max(last, b)
    if group:
        yield group, first, last


def extract(src, job, out):
    group, first, last = job
    data = src.read(first >> 40, first & ((1 << 40) - 1), last - first)
    for (name, method, crc, cs, us, _, _), a in group:
        p = a - first
        if data[p:p + 4] != b"PK\x03\x04":
            raise RuntimeError(f"no file header at the expected place: {name}")
        nl, xl = struct.unpack_from("<HH", data, p + 26)
        q = p + 30 + nl + xl
        raw = data[q:q + cs]
        if method not in (0, 8):
            raise RuntimeError(f"compression method {method} is not supported: {name}")
        body = zlib.decompress(raw, -15) if method == 8 else raw
        if len(body) != us or zlib.crc32(body) != crc:
            raise RuntimeError(f"checksum differs: {name}")
        target = (out / name).resolve()
        if out.resolve() not in target.parents:
            raise RuntimeError(f"unsafe path: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".part")
        tmp.write_bytes(body)
        tmp.replace(target)
    return len(group), last - first


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["probe", "index", "plan", "get"])
    ap.add_argument("source")
    ap.add_argument("--stem", default="MMMUAV")
    ap.add_argument("--parts", type=int, default=36)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--seqs", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    src = Source(a.source, a.stem, a.parts)
    if a.action == "probe":
        n, size, disk, off = directory(src)
        t = time.time()
        got = len(src.read(0, 0, min(64 << 20, src.size(0))))
        print(f"ranges work: {n} entries, directory {size / 1e6:.0f} MB in part "
              f"{src.names[disk]}, speed {got / 1e6 / (time.time() - t):.1f} MB/s")
        return
    path, n = cache_directory(src, a.cache)
    if a.action == "index":
        tree = collections.Counter()
        for e in entries(path, n):
            parts = e[0].split("/")
            tree[re.sub(r"\d+", "#", "/".join(parts[:-1]))] += 1
        for k, v in tree.most_common(40):
            print(f"{v:>9}  {k}")
        return
    seqs = set(a.seqs.read_text().split())
    items = wanted(path, n, seqs)
    jobs = list(blocks(items))
    print(f"{len(seqs)} sequences, {len(items)} files, {sum(e[3] for e in items) / 1e9:.2f} GB, "
          f"{len(jobs)} reads")
    if a.action == "plan":
        used = set()
        for _, first, last in jobs:
            d, end = first >> 40, last & ((1 << 40) - 1)
            used |= {d, d + 1} if end >= src.size(d) and d + 1 < len(src.names) else {d}
        print("parts used:", *(src.names[d] for d in sorted(used)))
        return
    todo = []
    for g, f, l in jobs:
        if any(not (a.out / e[0]).exists() or (a.out / e[0]).stat().st_size != e[4] for e, _ in g):
            todo.append((g, f, l))
    done, start = 0, time.time()
    with ThreadPoolExecutor(a.workers) as pool:
        for files, size in pool.map(lambda j: extract(src, j, a.out), todo):
            done += 1
            left = (time.time() - start) / done * (len(todo) - done)
            print(f"\rread {done} of {len(todo)}, about {left / 60:.0f} min left ", end="", flush=True)
            (a.cache / "progress.json").write_text(
                f'{{"stage": "download", "done": {done}, "total": {len(todo)}, '
                f'"percent": {100 * done // len(todo)}, "seconds_left": {left:.0f}}}')
    print(f"\nOK: {len(items)} files present and checked")


if __name__ == "__main__":
    main()
```

## Appendix B. What changed from the Track 3 version

| Topic | Now |
| --- | --- |
| Data | MM-UAV instead of Track 3, 40 fixed test sequences with public labels. More only after a yes |
| Event camera | On again, because MM-UAV has it |
| Competitors | BoT-SORT and OC-SORT on the same detections, both run by us. The config is a list and stays pluggable |
| First-frame boxes, detector path choice, thermal-only branch | Dropped. They were needed only for Track 3 |
| WSL2 | Present on the computer, but not needed |
| Working branch | `feature/mmuav-comparison`. The old name was never created |
| Order | Data, run and scores first. The menu work comes after |
| Side-by-side video | Three trackers with three ID bars. Events only on labelled frames |
| Comparison button | Removed, with its file picker and confirmation screen. The comparison runs only from the command line |
| New | One folder on D:, manifest, results notice, cleanup, publishing stage, GitHub sign-in in the browser, `START.bat` without a token |
| Unchanged | Git rules, no-AI-traces check, the two run buttons in the existing window, no scores without labels, clip chosen by the owner |

Track 3 candidates that were checked earlier (HIT-Tracker, Dist-Tracker, TIR-JDE, Strong Baseline) are no longer relevant.
