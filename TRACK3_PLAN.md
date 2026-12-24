# Track 3 evaluation: build plan with a competitor placeholder

24 Dec 2026

This plan replaces the earlier brief “run my model (MMA-SORT) and the Track 3 award-winning Strong Baseline”. You are an engineering agent working on the owner’s machine. Read all of it before you run anything, then start with the steps marked **START NOW**.

**What changed:** the competitor and its weights are not chosen yet. Build everything around a placeholder, so a model can be plugged in or swapped later by editing one config file.

## 0. Rules that always apply

- Never invent a number, link, file name, flag, weight file or competitor. If something is missing or does not work, stop and say what you found.
- **No competitor is selected.** Do not pick one, search for one or fall back to one. Appendix A is a note, not a choice.
- No emails, no server submissions, no training or fine-tuning.
- If a source contradicts this plan, the source wins. Tell the owner what changed.
- Ask before any step over about 2 hours of GPU time, before downloading more than about 50 GB, and **before every push**.
- Long runs must work unattended and resume: one output file per sequence, finished ones are skipped.

**Labels:** START NOW = needs neither data nor competitor. NEEDS DATA = needs labelled Track 3 sequences. NEEDS COMPETITOR = needs the config in section 3 filled.

### Defaults the owner may change

Each is marked **DEFAULT, owner may change** where it is used. Use the default without waiting.

| # | Choice | DEFAULT, owner may change | Alternative |
| --- | --- | --- | --- |
| D1 | Picked files without labels | Videos only, no scores | Refuse files without labels |
| D2 | What runs on Windows and what in WSL2 | Window, CLI and MMA-SORT on Windows; a competitor that needs Linux in WSL2 (11) | Everything except the window in WSL2, after reinstalling MMA-SORT there |
| D3 | How to extend from 40 to 200 sequences | After the 40 are finished and reported, run the other 160 as one block | A fixed middle step, such as 100 |
| D4 | Detector path for thermal input | Implement both, choose by the test in 5.2 | Fix one in advance |
| D5 | Detector variant on the fused path | DefConv | STN |
| D6 | First-frame boxes given to both models, where labels exist | On | Off for both |
| D7 | Extra “association only” row | After the main comparison, if time remains | Skip |
| D8 | Ordinary colour (RGB) videos | Allowed, marked as outside the Track 3 evaluation | Thermal only |
| D9 | Input for buttons 1 and 2 | The same file picker as Compare | Evaluation list only |

**Already decided by the owner:**

- The three options are buttons in the existing `START.bat` window.
- Compare opens a file picker and runs on what was picked. The window has no fields for links to a competitor or its weights.
- Only the Event signal is turned off in MMA-SORT. Association stages 1, 2 and 3 stay on.
- The machine has WSL2.
- Evaluation starts with 40 sequences and extends to all 200 if time is left (6.2).

### Goal and deadline

- **Paper being presented:** “A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles” (Xu, Gu, Zhu, Wu, Kittler, arXiv 2511.18344). It introduces the MM-UAV dataset and the tracker MMA-SORT.
- **Goal:** run MMA-SORT and one competitor from the 4th Anti-UAV Challenge, Track 3, with its original published weights, on the same data with the same evaluator.
- **Deadline:** final numbers by 25 Dec 2026. The talk is on 27 Dec 2026.
- **Consequence:** until a competitor is chosen there are **no comparison numbers**. What can exist without one is the interface, the MMA-SORT results on Track 3 and its systems ablation.
- **Latest choice date:** no firm cutoff can be calculated before speed is measured. At 5 frames per second, 40 average sequences take about 1.7 hours for one model, plus installation and testing. As a planning judgement, keeping 25 Dec means choosing during 24 Dec, so the run can go overnight.
- **Hardware:** one GPU with 16 GB VRAM and limited time at the machine.

## 1. Order of work

| Step | Work | Label |
| --- | --- | --- |
| 1 | No-AI-traces check, then the new working branch from `installed-version` (2) | START NOW |
| 2 | **Get the data:** download Track 3 with labels and verify it (6.1) | START NOW, in parallel with steps 3 to 8 |
| 3 | Package skeleton, competitor config, adapters, synthetic fixtures (3, 4) | START NOW |
| 4 | Validator, evaluator, output folders (6, 7) | START NOW |
| 5 | CLI, input picker, systems list, confirmation screen, three buttons in the `START.bat` window (8) | START NOW |
| 6 | Videos, events, timeline, comparison, all on the stub (7, 9) | START NOW |
| 7 | MMA-SORT runner and system toggles, first with the repo’s mock detector (5) | START NOW |
| 8 | Equality test against the original loop (5.4) | START NOW, once the 5 weight files are in `repo/weights` |
| 9 | Real ground truth, split, first-frame files (6.2) | NEEDS DATA (step 2) |
| 10 | Detector path test, speed, MMA-SORT run, metrics, videos (5) | NEEDS DATA (step 2) |
| 11 | Fill the config, smoke test, full competitor run (3) | NEEDS COMPETITOR |
| 12 | Real comparison, clip shortlist, side-by-side video, report (9, 10) | NEEDS COMPETITOR |

Start step 2 on the first day. Every real score waits for it, but the building does not.

## 2. Repository, branch and git rules · START NOW

**Repository:** `https://github.com/ShlomiGanon/drones_tracker` (private; use the owner’s credentials on this machine).

| Branch | Purpose | Rule |
| --- | --- | --- |
| `installed-version` | Base of all work | Never change it |
| `feature/track3-comparison` | **Your working branch** | You create it, from `installed-version` |
| `feature/track3-eval` | Carries only this plan, `TRACK3_PLAN.md`. Temporary | Read it, never work on it, never bring it into your branch |
| `main` | Older installer kit with unrelated history | Never change it |

1. **First pass the no-AI-traces check below.** Do no other work before it passes.
2. Run `git fetch --all --prune`. On 24 Dec 2026 the tip of `installed-version` was `a383f15` (29 Nov 2026). If it has moved, or if another branch apart from `feature/track3-eval` is newer, stop and ask.
3. Create the working branch from `installed-version`, by this exact name:

```bash
git checkout installed-version && git pull --ff-only
git checkout -b feature/track3-comparison
git merge-base --is-ancestor origin/feature/track3-eval HEAD && echo "WRONG BASE - STOP"
```

4. Read the plan without bringing it into your branch: `git show origin/feature/track3-eval:TRACK3_PLAN.md`. If you save a copy, keep it outside the repository. **Never commit the plan file.**
5. Work and commit only on `feature/track3-comparison`. Use small, plain commits such as `feat: competitor config` or `fix: write every frame`.
6. **No merging of any kind.** No merge, rebase, cherry-pick or pull request, in any direction, and above all nothing from `feature/track3-eval`. Never commit to, force-push or change another branch. If the base gets new commits, only report it.
7. **Ask the owner and wait for a yes before each push.** Repeat the no-AI-traces check first. Push only `feature/track3-comparison`, once the acceptance checks that apply have passed. Report the branch and last commit.
8. Do not commit data, weights, `outputs/`, results or videos. Add those to `.gitignore` on this branch.
9. **Last step of the whole plan:** when all work is finished, ask the owner whether to delete `feature/track3-eval`. Delete it, on GitHub and locally, only after a yes given at that point.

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
git log installed-version..feature/track3-comparison --format="%h %an <%ae> | %cn <%ce>"
git log installed-version..feature/track3-comparison --format="%H%n%an <%ae>%n%cn <%ce>%n%B" | grep -niE "claude|anthropic|co-authored|generated with|\bai\b|agent|llm|gpt"
git diff -U0 installed-version..feature/track3-comparison | grep -E "^\+" | grep -niE "claude|anthropic|generated with|\bai\b-generated|llm"
git diff --name-only installed-version..feature/track3-comparison | grep -niE "claude|TRACK3_PLAN"
```

If something slips in, tell the owner and fix it only in unpushed commits of this branch.

*Note for the owner: this is a college assignment, so check whether the college requires disclosing AI use.*

## 3. The competitor placeholder · START NOW to build, NEEDS COMPETITOR to fill

### 3.1 One config entry

Create `track3_eval/configs/competitor.json`. This file is the **only** place that knows who the competitor is. The runner, evaluator, comparison, video and menu read `display_name` and `slug` from it and contain no competitor name.

```json
{
  "status": "UNFILLED",
  "display_name": "TO BE FILLED",
  "slug": "TO BE FILLED",
  "paper_url": "TO BE FILLED",
  "repo_url": "TO BE FILLED",
  "repo_commit": "TO BE FILLED",
  "repo_path": "TO BE FILLED",
  "licence": "TO BE FILLED",
  "runtime": "TO BE FILLED", "wsl_distro": "TO BE FILLED", "python_exe": "TO BE FILLED",
  "entry_point": "TO BE FILLED",
  "command": ["TO BE FILLED"],
  "weights": [
    {
      "role": "detector",
      "path": "TO BE FILLED",
      "sha256": "TO BE FILLED",
      "source_url": "TO BE FILLED",
      "evidence": "TO BE FILLED"
    }
  ],
  "reid": {
    "enabled": "TO BE FILLED",
    "config_path": "TO BE FILLED",
    "weights_path": "TO BE FILLED",
    "sha256": "TO BE FILLED"
  },
  "settings": "TO BE FILLED", "input_types": "TO BE FILLED",
  "first_frame": {"supported": "TO BE FILLED", "required": "TO BE FILLED", "format": "TO BE FILLED"},
  "output": {
    "path_template": "TO BE FILLED",
    "columns": "TO BE FILLED",
    "frame_base": "TO BE FILLED",
    "box_format": "TO BE FILLED"
  },
  "behaviour": {
    "lost_track_frames": "TO BE FILLED",
    "updates_on_empty_frames": "TO BE FILLED",
    "reid_gate": "TO BE FILLED",
    "camera_motion_compensation": "TO BE FILLED",
    "input_size": "TO BE FILLED",
    "min_box_area": "TO BE FILLED"
  },
  "training_data": {"saw_eval_sequences": "TO BE FILLED", "notes": "TO BE FILLED"}
}
```

- `command` is a list of arguments. It may use `{python}`, `{entry_point}`, `{seq_dir}`, `{seq}`, `{first_frame}`, `{out_dir}`, `{weights:detector}`, `{reid_config}` and `{reid_weights}`.
- `evidence` says why this file is the published challenge entry, or states plainly that it is not.
- Use `"NOT APPLICABLE"` for a field that truly does not apply, such as ReID weights for a tracker without ReID. The runtime field is either windows or wsl (see 11).

### 3.2 One adapter interface

Every model, MMA-SORT included, sits behind the same interface in `track3_eval/adapters/base.py`:

```python
class TrackerAdapter(Protocol):
    slug: str
    display_name: str
    is_stub: bool

    def validate(self) -> list[str]:
        """Return every problem found. An empty list means ready to run."""

    def describe(self) -> dict:
        """Repo commit, weights and SHA256, settings, environment."""

    def run_sequence(self, seq: SequenceInput, out_file: Path, work_dir: Path) -> RunResult:
        """Run one sequence and write one canonical result file."""
```

- `adapters/mmasort.py`: the MMA-SORT runner from section 5.
- `adapters/competitor.py`: starts the configured command as a subprocess with `cwd` set to `repo_path`, then converts its output to the canonical format. A competitor with an unusual output may add one small converter file; nothing else changes.
- `adapters/stub.py`: see 3.4.

### 3.3 The real comparison must refuse while unfilled

`validate()` fails if `status` is not `READY`, any field still says `TO BE FILLED`, a path is missing, or a SHA256 differs. Then:

- the CLI prints `Competitor is not configured. No comparison was run.`, lists each missing field and exits with code 4 (code 3 already means “cancelled” in the existing window);
- the Compare button stays visible, marked `(competitor not configured)`. Pressing it shows the same message and does not open the file picker;
- nothing is created under `outputs/`, and no other model is used instead.

Only set `status` to `READY` after the owner has named the competitor and approved the weight file.

### 3.4 A stub, so the comparison can be built today

The stub replays canonical result files from a folder. It lets you build and test the comparison, videos and timeline without a competitor.

- It runs only with the explicit flag `--stub-competitor <folder>`. It has no button and is never a fallback.
- Its output goes to `outputs/STUB_<timestamp>_.../`, and `config.json` holds `"is_stub": true`.
- Every table, CSV, image and video it touches carries `STUB - NOT A REAL RESULT`.
- The report generator refuses any folder whose config says `is_stub`.

### 3.5 Plugging in a competitor later

1. The owner names the model. Record repo commit, licence, weights, SHA256 and evidence. If it is unclear which file was the challenge entry, ask.
2. Install it in **its own environment**. Do not add its packages to MMA-SORT’s.
3. Read its inference code and fill `settings` and `behaviour` with every value really used, defaults included.
4. Run one sequence, validate it and look at annotated frames.
5. Set `status` to `READY`. Measure speed, give a time estimate, then run the full list.

## 4. Package and synthetic fixtures · START NOW

Create `track3_eval/` at the root of the repository, next to `repo/`. Use Python 3.10 (the environment that `START.bat` creates), `argparse` and `pathlib`, with no hard-coded absolute paths. Every script prints a short summary and exits non-zero on failure.

```text
track3_eval/
  cli.py  inputs.py  systems.py  runner.py  README.md
  adapters/   base.py  mmasort.py  competitor.py  stub.py
  mmasort/    loop.py  tracker.py
  configs/    competitor.json  mmasort.json
  prepare_gt.py  make_split.py  run_model.py
  check_results.py  evaluate.py  visualize.py
  compare.py  events.py  clip.py  video.py
  tests/      make_fixtures.py  test_*.py
```

**Fixtures.** `tests/make_fixtures.py` generates three short synthetic sequences: 640×512 grey images, small moving boxes, canonical ground truth and two prediction files. Include one sequence with a single object, a known number of misses, ID switches and an empty stretch, plus an object that enters after frame 1. Tests assert the exact counts. Generate them; do not commit images.

**Folder rule:** the original tracking code needs a path with only English letters, no spaces, and the text `rgb` exactly once (in `rgb_frame`). Check this at start-up.

## 5. MMA-SORT

MMA-SORT is the paper authors’ model with the owner’s Windows adaptation. The repo is based on the official code (`JJGU2291/MM-UAV-Benchmark`, commit `5051e44`) and uses the authors’ 5 weight files, listed with SHA256 in `repo/checksums.txt`.

### 5.1 Runner · START NOW

**Do not edit the authors’ files.** The repo states that they are unchanged and has a check for it. Copy the loop from `repo/tools/masort-multi2-event.py` into `track3_eval/mmasort/loop.py` and the IR tracker from `repo/tracker/ma_sort2_event.py` into `track3_eval/mmasort/tracker.py`, keep the licence and credit, and mark them as modified. Reuse the compatibility shims in `repo/mmuav_adapter/`.

Make each change separately and comment it:

1. **Write every frame.** The original keeps only rows where `frame_id % 20 == 1` (lines 249 and 286). Check that nothing else subsamples.
2. **IR branch only.** Track 3 is thermal only. Run the IR head, the IR tracker and the IR appearance model (`multi_uav-ir.t7`). Skip the RGB tracker.
3. **Turn off only the Event cue (decided by the owner).** Do not use `--use_event_3`. **Keep association stage 3**: it is the only place where a track that starts after frame 1 is confirmed. Without it, every new UAV would get a new ID on each frame. The original crops the Event image even when the flag is off, so keep the blank white image, or drop the Event crop and prove the output is identical.
4. **First-frame boxes** (D6), where labels exist. Replace the frame-1 detections with the given boxes, before the check for empty detections, with a score above the 0.7 new-track threshold. Provide `--first-frame-init on|off`.
5. **No per-frame images.** The original loop draws every frame, and the adapter saves them by default. Do neither.
6. **Per-frame counter.** Log how many images were processed, separately from how many rows were written.
7. **Output** one canonical file per sequence.

**Keep all original values:** letterbox 640×640, detection threshold 0.3, track buffer 240, new-track threshold 0.7, match threshold 0.8, camera motion compensation off, appearance used from IoU 0.1 with cosine threshold 0.2, stage 2 by appearance only including lost tracks, 32×32 appearance crops. Unconfirmed tracks are written. The tracker is not updated on a frame with zero detections; keep that and record it. This is a zero-shot run: the weights were trained on MM-UAV.

### 5.2 Which detector path · START NOW to build, NEEDS DATA to choose

Implement both behind `--detector-path`:

- `stage1_ir`: checkpoint `yolox_s_2_stream` with `yolox_s_2_pretrain.py`. By reading the code, its IR branch does not use the RGB branch. Feed the IR frame to both inputs and use only the IR output. It has no alignment or fusion.
- `fused_dual`: the DefConv checkpoint (D5) with the IR frame fed to both streams, using the IR output. This includes OGAA and ADFM, but identical inputs never occurred in training.

**DEFAULT, owner may change (D4):** test both on 2 labelled sequences that are **not** in the evaluation list. Take the one with the higher DetA, report both results, then use it for every sequence. “All systems ON” means every system available on the chosen path.

### 5.3 Systems and toggles · START NOW

Use these codes and lines. First map each block to its file and function and report the mapping.

| Code | Menu line | Toggle | When OFF |
| --- | --- | --- | --- |
| DET | `DET - Dual-YOLOX detector (backbone + FPN + detection head): finds UAV boxes in each frame` | Locked ON | n/a |
| OGAA | `OGAA - Offset-Guided Adaptive Alignment: aligns RGB and IR feature maps to each other's coordinates` | Locked | See rule 1 |
| ADFM | `ADFM - Adaptive Dynamic Fusion Module: learns per-channel weights to fuse raw and aligned features` | Locked | See rule 1 |
| KF | `KF - Kalman Filter: predicts where each track will be in the next frame from its motion` | Yes | Predicted box = last observed box |
| AREID | `AREID - Appearance Re-ID (ResNet18): embeds each detection crop to tell similar UAVs apart` | Yes | No appearance cost anywhere; IoU only |
| MREID | `MREID - Motion Re-ID (Event camera): adds a motion signature from Event crops to separate UAVs` | Locked OFF, `(unavailable: Track 3 has no Event data)` | n/a |
| A1 | `A1 - Association stage 1: matches detections to active tracks by IoU + appearance` | Yes | Skipped |
| A2 | `A2 - Association stage 2: re-links leftover detections to lost tracks by appearance only (no distance limit)` | Yes, needs AREID | Skipped |
| A3 | `A3 - Association stage 3: confirms new tracks by IoU + appearance (+ motion when Event exists)` | Yes | New tracks are confirmed by IoU only |
| TB | `TB - Long track buffer (240 frames): keeps lost tracks alive so they can be re-linked; OFF = 30 frames` | Yes | Buffer 30 |

**Rules**

1. **OGAA and ADFM** cannot be switched one by one: no published checkpoint was trained without only one of them. On `fused_dual` show both ON and locked, labelled `(IR fed to both streams on Track 3)`. On `stage1_ir` show both OFF and locked, labelled `(not part of this checkpoint)`. Never bypass a layer of a model trained with it.
2. **AREID off** also turns A2 off, with a message, and makes A1 and A3 use IoU only. The original computes appearance distance unconditionally in stages 2 and 3 and would crash, so handle this in the copied tracker.
3. At least one of A1 and A2 must be ON. Validate before the confirmation screen.
4. Each toggle is one config field, read in one place.
5. **Presets:** `KF only, IoU matching (BoT-SORT-like)`, `KF + AREID (BoT-SORT-like)` and `MMA-SORT without Event (paper row 5)`. Only the last matches a paper row. The first two resemble rows 1/3 and 4 but are not the real BoT-SORT, so show no row number for them.

### 5.4 Equality test · START NOW once weights are present

Prove that the copy did not change the tracker. On one clip, a synthetic one is enough, run the original through `repo/mmuav_adapter` with IR in both streams and Event off. Run the new code with `fused_dual`, all systems ON and `--first-frame-init off`. Keep rows where `frame % 20 == 1` and compare frame, ID and box. They must be identical at the original’s two decimals.

### 5.5 Smoke test · NEEDS DATA

- The processed-frame counter equals the number of images. Frames without tracks write no rows, so do not compare row counts.
- Boxes overlay correctly on 3 to 5 saved frames.
- IDs persist across frames, including for a UAV that enters after frame 1.
- Frame-1 output equals the given boxes, up to rounding.
- If the detector finds almost nothing, stop and report before a long run.

## 6. Data and scripts

### Facts to rely on

| Fact | Status |
| --- | --- |
| Track 3: 200 training sequences with labels, 100 test sequences with first-frame boxes, thermal 640×512, 151,831 training frames, about 3.1M boxes, mean box about 10.6×9.1 px | Checked in arXiv 2503.17237 |
| Task: first-frame boxes are given; track those and new targets with unique IDs | Checked on the challenge site |
| MOTA = 1 − (FP + FN + IDS) / GT, averaged over sequences | Checked in arXiv 2503.17237 |
| Leaderboard, for context only: 0.8499 / 0.8132 / 0.8111, Strong Baseline 0.7609 (rank 5), official baseline 0.3747 | Checked in arXiv 2503.17237 |
| Dist-Tracker claims first place with 81.32%, which equals the second score above | The conflict is real. Report both numbers |

### 6.1 Getting the data · START NOW, step 2

Links and sizes were read on 24 Dec 2026 from the pages themselves, unless the table says otherwise.

| Order | Source | What it holds | Access |
| --- | --- | --- | --- |
| 1 | Official Track 3 training set: [Google Drive](https://drive.google.com/drive/folders/1JvGdAJjGzjOIGMG82Qiz5YJKzjy8VOd-?usp=drive_link) | One file, `MultiUAV_Train.zip`, **702.3 MB**: the 200 labelled training sequences | Opened without a sign-in. The download was not tried |
| 2 | The same set: [Baidu](https://pan.baidu.com/s/19iVwI1MW9OdXyPIc0xBSjQ?from=init&pwd=CVPR) | Not opened | Not checked. Baidu usually asks for an account |
| 3 | Fallback: [Zenodo 15853476](https://doi.org/10.5281/zenodo.15853476) | `Train.zip`, 3.8 GB: **102** sequences with full labels, 77,293 frames, as videos and JPG images | Open, CC BY 4.0 |

**These do not give scores by themselves:**

- [Zenodo 16299533](https://doi.org/10.5281/zenodo.16299533), `Test.zip`, 3.8 GB: the other 98 sequences with **first-frame labels only**. Its corrected `BB2P_02` sequence is [Zenodo 16601508](https://doi.org/10.5281/zenodo.16601508), 87.6 MB. Useful for trying videos without scores.
- Official Track 3 test set, 100 sequences: [Google Drive](https://drive.google.com/drive/folders/1cfF00w_3ewUMELSSnmaYOKLTZoIWlxbF?usp=sharing) or [Baidu](https://pan.baidu.com/s/1rhB24tksTw1JW6ZltOSvOg?pwd=CVPR). Its public labels cover the first frame only. The contents were not opened.

The official links come from the [official dataset record](https://doi.org/10.5281/zenodo.15103888). The files on that record are restricted, but its Drive and Baidu links are public.

**Steps**

1. Check free disk space on a kept drive. The archive is small, but it probably holds videos: allow roughly 10 GB for decoded JPG images of all 200 sequences. This is an estimate from the size of the Zenodo sets. PNG needs much more.
2. Download source 1 and record the URL, date, size and SHA256. The archive has no published checksum. For Zenodo files, compare MD5: `Train.zip` is `d888235326ea6c939bbdb65258b8b407`, and `Test.zip` is `150cd74c6c30d97c26ef1f0582dd0822`.
3. Unpack into its own folder outside Git and list what is inside. Another project reads this archive as `TrainVideos/` and `TrainLabels/`. Confirm that layout instead of assuming it.
4. If it holds videos, extract **every** frame once, with no frame-rate conversion (`ffmpeg -fps_mode passthrough`).

**Confirm that it is the right data before using it**

- 200 sequences, each with one label file.
- 151,831 frames in total, and about 3.1 million boxes.
- Images are thermal, 640×512.
- Labels continue through the whole sequence, not only frame 1. Compare the last labelled frame with the number of images, and list frames without labels. A frame with no UAV may correctly have none, so check a few of these by eye.
- Overlay the labels on 3 frames from each of 5 sequences, including the last frame. A shift there means that the frame numbering is wrong.

Report any difference to the owner. Do not drop sequences silently.

**If a link fails**

- **Drive says the quota is exceeded:** wait and retry, or ask the owner to download it in a browser signed in to their own account. Do not ask for their password.
- **Dead link or a sign-in is required:** tell the owner and use source 3. Do not search for unofficial copies.
- **Fallback used:** the full list is then 102 sequences, not 200. Pick the 40 from these 102 and say so in the report. Never score the 98 sequences that have only first-frame labels.
- **Never mix sources:** Zenodo renamed the same videos (`B_00` instead of `MultiUAV-XXX`), so one video could enter twice.

Do not hard-code a name prefix. Map frames by sorted image order, because numbering may start at 0 or 1. **Ask the owner before downloading more than about 50 GB in total.** The sources above stay well below that. The data and links are never committed to Git.

### 6.2 The six scripts

Each script can be written and tested on fixtures **now**. Real use needs data.

1. **`prepare_gt.py`** documents the source format (columns, frame base, box convention, IDs) and writes one canonical ground truth. Output: `gt/<SEQ>/gt/gt.txt` with `frame,id,x,y,w,h,1,1,1`, 1-based frames, top-left boxes in original pixels; `gt/<SEQ>/seqinfo.ini` with `seqLength`, `imWidth=640`, `imHeight=512`; and `first_frame/<SEQ>.txt` with the frame-1 rows. An adapter converts that file if its model needs another format. Checks: frames in GT ≤ images, no duplicate (frame, id), w and h > 0. Print totals and compare them with the table above.
2. **`make_split.py`** writes `splits/eval_seqs.txt`: N whole sequences, seed 42, stratified by mean targets per frame in terciles. **N = 40 first, decided by the owner.** Never change this list afterwards. Also write splits/all\_seqs.txt with every labelled sequence, the 40 included. Print both. For the extension (D3), reuse the finished results of the 40 if weights, settings and code are unchanged, and run only the rest. If anything changed, run all again. Estimate the time first and ask if it is over about 2 hours. Publish the larger result only when both models have finished every sequence on the list; until then the 40 remain the reported result. Never mix the two in one table, and write the number of sequences beside every score. With the Zenodo fallback, the full list has 102 sequences, not 200.
3. **`run_model.py`** is one runner for any adapter: `--model mmasort|competitor`, `--data-root`, `--seqs`, `--out`, `--first-frame`. It resumes when the output exists **and** the log says done, continues after a failure, and retries failures on the next run. The log holds status, seconds, frames processed and the error tail. It freezes the full command and settings on the first run and stops if they change. It never writes images.
4. **`check_results.py`** checks one file per listed sequence, 9 fields per row, integer frame in 1..seqLength, integer id ≥ 1, w and h > 0, no duplicate (frame, id), no blank lines and no BOM. It prints the first 20 problems and exits non-zero **for format errors only**. It reports coverage as a percentage. Low coverage is a **warning**, because a weak detector is a valid result. It fails if every output frame satisfies `frame % 20 == 1`, which is the old subsampling bug.
5. **`evaluate.py`**: see section 7.
6. **`visualize.py`** takes `--seq`, `--frames`, `--res` and draws boxes with stable colours and ID labels plus thin white ground truth. Same sequence and frames for both models.

**Order:** `prepare_gt` → `make_split` → `run_model` on 1 sequence → `check_results` → full `run_model` → `check_results` → `evaluate` → `visualize`.

### 6.3 Time estimate · NEEDS DATA

Measure each model’s speed on one sequence, then compute frames ÷ FPS ÷ 3600. Until then show `not measured yet`; never show a guess. For orientation, 40 average sequences take about 1.7 hours at 5 FPS, 0.8 at 10 and 0.4 at 20, without video rendering.

## 7. Evaluation and outputs · START NOW on fixtures

**TrackEval** (`https://github.com/JonathonLuiten/TrackEval`, record the commit), MOTChallenge 2D, metrics HOTA, CLEAR and Identity, always against the canonical ground truth.

- Set explicitly: our folder layout with `SKIP_SPLIT_FOL`, our sequence list, class 1 for every box (TrackEval calls it `pedestrian`), and `DO_PREPROC` off.
- Check that it works with the installed NumPy. If it needs a compatibility fix, make it outside its source and report it.
- Report HOTA, DetA, AssA, LocA, MOTA, IDF1, IDSW, FP, FN and **Track3_MOTA**, the plain mean of per-sequence MOTA. Also report MOTA over all frames together, because a few very negative sequences can dominate the mean.
- Add a per-sequence table and a short breakdown of detection losses (DetA, FN) against association losses (AssA, IDSW).

**Every run writes the same structure:**

```text
outputs/
  <YYYYMMDD-HHMM>_<model>_<SYSTEMS>/
    config.json          # systems, settings, data scope and list, git commit,
                         # weights + SHA256, GPU, versions, detector path, is_stub
    tracks/<SEQ>.txt     # canonical format, every frame
    metrics/
      summary.csv  summary.json  per_sequence.csv
      trackeval_raw/
    videos/<SEQ>.mp4
    logs/run_log.json    # status, seconds, FPS, frames processed, errors
```

`<SYSTEMS>` lists the ON codes in table order. A run with everything available is named `_ALL`.

**Annotated videos:** the original frame, predicted boxes with a stable colour per ID and an `ID n` label, thin white ground truth (`--no-gt-overlay` hides it), and a header with model, sequence, frame and active systems. H.264 MP4 at the sequence’s own frame rate; if unknown use 25 and record it. Use ffmpeg with `-preset veryfast`. Rendering is a separate, resumable step, so metrics never wait for it.

## 8. CLI and buttons · START NOW

**The CLI is the core. The window is a thin layer:** its buttons collect choices and call the CLI. All text is in English.

```bash
python -m track3_eval.cli run --systems KF,AREID,A1,A2,A3,TB --fixed-list 40
python -m track3_eval.cli run --systems ALL --input <video or folder> [<more>]
python -m track3_eval.cli compare --fixed-list 40        # or: all
python -m track3_eval.cli compare --input-list <utf-8 text file, one path per line>
python -m track3_eval.cli compare --input <folder> --stub-competitor <folder>
python -m track3_eval.cli plan <same arguments> --json      # inspects the input, runs nothing
python -m track3_eval.cli systems --json                    # codes, lines, locks, presets
python -m track3_eval.cli competitor-status
```

### 8.1 Three new buttons in `START.bat`

| Button | Action |
| --- | --- |
| `Track 3: Run MMA-SORT` | All available systems ON |
| `Track 3: Run with Selected Systems` | Opens the systems form first |
| `Track 3: Compare with <competitor display name>` | Opens the file picker, then compares both models on what was picked |

While the config is unfilled, the third button reads `Track 3: Compare (competitor not configured)`.

The existing menu is a Windows Forms window written in PowerShell inside `START.bat`. How to extend it:

1. Add three entries to `$items` in `Show-MainMenu`, before `exit`, and three cases to the `switch ($choice)` at the end of the file. Each case calls one new function.
2. Keep the text, order and action of all six existing buttons. The window is 440×520 with buttons 66 px apart, so nine buttons need about 720 px. If that does not fit the screen, put the new buttons in a second column.
3. Reuse the helpers that are there: `Test-Ready`, `Pick-File`, `Pick-Folder`, `Show-Message`, `Ask-OkCancel`, `Invoke-Live`. `Pick-File` returns one file, so add a separate multi-select version and leave the original unchanged.
4. Keep the file plain ASCII with CRLF line endings, and compatible with Windows PowerShell 5.1.
5. Write picked paths to a UTF-8 text file and pass `--input-list`. This avoids problems with quotes, long command lines and Hebrew file names.
6. **Systems form:** one checkbox per line from `systems --json`, locked systems greyed out, plus `All on`, a preset list, `OK` and `Cancel`. The rules of 5.3 are checked in Python, not in PowerShell.
7. Test every existing button after the change.

### 8.2 Choosing the input

Windows has no single standard picker for files and folders together. First ask, as the existing window does for event frames: `Yes = video files`, `No = a folder`, `Cancel`.

| What was picked | How it is used |
| --- | --- |
| One or more video files (`.mp4`, `.avi`, `.mov`, `.mkv`) | Each video is one item |
| A folder of video files | Each video directly inside is one item |
| One image sequence (`.jpg`, `.png`, `.bmp`) | One item, frames in sorted name order |
| A folder of image sequences, such as Track 3 | Each sequence is one item |
| The prepared Track 3 folder | The **fixed evaluation list**, nothing else |

- `make_split.py` writes a marker file, `track3_prepared.json`, into the prepared data folder with both lists and their SHA256. Picking that folder runs the 40 by default; the confirmation screen also offers all labelled sequences.
- `config.json` records `selection: fixed_list` or `hand_picked`. **Only `fixed_list` runs may appear in `REPORT.md`.**
- Decode each video once to images. Both models read the same images, so frame numbers always match. Work in a folder with a safe name, keep the original name in `config.json`, check free disk space first and delete the temporary images afterwards.
- List files that cannot be read and continue with the rest. If nothing is usable, say so and return to the window.

### 8.3 With and without labels

Misses, ID switches, the timeline and every score need ground truth. **Never compute or estimate a score without it.**

Look for canonical labels in two places: `gt/<SEQ>/gt/gt.txt` in the prepared data, or a file `<name>_gt.txt` next to the picked item. Use them only if the frame count and image size match. Otherwise treat the item as unlabelled and give the reason.

| What the item gets | Labels found | No labels (D1: DEFAULT, owner may change) |
| --- | --- | --- |
| Start of tracking | Given frame-1 boxes, for both models (D6) | Each model’s own detections, for both models |
| Annotated video per model | Yes | Yes |
| Side-by-side video | 15-second clip with events and timeline (9.3) | Whole video, no events, no timeline, no counters |
| Scores and winner | Yes | **No.** No `metrics/` folder is created |
| Note | Label source | `NO SCORES - no ground-truth labels for this video`, in the video, `config.json` and `comparison.md` |

- In a mixed selection, scores cover only the labelled items. List the others by name.
- Both models always start the same way on the same item. Record it per item. If the competitor cannot run without first-frame boxes (`first_frame.required`), say so and refuse unlabelled items.

### 8.4 Thermal or colour

The evaluation is thermal. The confirmation screen asks for the type: `Thermal (IR)`, the default, or `Colour (RGB)`. Do not guess it from the pixels.

- **Thermal:** the IR branch and IR appearance model from section 5.
- **Colour (D8: DEFAULT, owner may change):** the RGB branch and `multi_uav-rgb.t7`, with the colour frame in both inputs. The existing window already runs RGB-only videos this way and warns of lower accuracy. Build this after thermal works, and mark the output `colour input, not part of the Track 3 evaluation`.
- If `input_types` in the competitor config does not include the chosen type, show that before the start. Never convert colour to grey or the reverse silently.
- Do not mix the two types in one run.

### 8.5 Confirmation screen

Show, from `plan --json`: systems ON and OFF, items and total frames, `fixed evaluation list` or `hand-picked`, how many items have labels and what the others will not get, input type, start mode, detector path, output folder, and the time from measured FPS or `not measured yet`. For Compare, show the time for both models plus videos. Then `Start` or `Cancel`.

If data or weights are missing, say exactly what is missing and return to the window.

## 9. The comparison · START NOW on the stub, NEEDS COMPETITOR for real

**On items with labels, it must produce all three:**

1. All metrics for each model on every sequence in scope, plus a `comparison/` folder.
2. An annotated video for every sequence, for each model in its own folder.
3. Exactly one shared side-by-side video, 15 seconds long.

It runs on what the owner picked (8.2). The numbers for the talk come only from the fixed evaluation list. Items without labels follow 8.3: annotated videos and a plain side-by-side video, with no scores. Sections 9.1 and 9.2 apply only to items with labels. If several labelled items were picked, make one 15-second video for the whole run.

```text
outputs/<YYYYMMDD-HHMM>_compare_mmasort-ALL_vs_<competitor-slug>/
  mmasort/              # full structure from section 7
  <competitor-slug>/    # full structure from section 7
  comparison/
    comparison.md       # both models, differences, per-sequence winner counts
    comparison.csv
  side_by_side/
    <SEQ>_compare.mp4
    <SEQ>_events.csv    # frame, model, event_type, gt_id, old_pred_id, new_pred_id, x, y, w, h
    <SEQ>_timeline.png
    selection.md
```

### 9.1 Events

Match predictions to ground truth per frame with the Hungarian algorithm at IoU ≥ 0.5, following CLEAR-MOT, which keeps the previous pairing when it is still valid.

- **MISS:** an object that was matched in the previous frame, or that just appeared and stayed unmatched for 3 frames in a row, is unmatched now. Count it once, at its start.
- **ID SWITCH:** an object is matched to a different predicted ID than at its last match.

### 9.2 Choosing the 15-second clip

**Goal:** a 15-second window on a single-UAV sequence, with at least one miss, where MMA-SORT handles the UAV better **for a reason that the code explains**.

**Step 1: hypotheses first.** Write them in `selection.md` before looking at window scores. Compare MMA-SORT with the `behaviour` fields of the competitor config, checked in its code.

- **Sudden displacement:** MMA-SORT stage 2 re-links by appearance with no distance limit. This helps only if the competitor limits appearance matching by overlap or distance.
- **Long gap:** MMA-SORT keeps lost tracks for 240 frames, but **its tracker does not advance on frames with zero detections**. In a single-UAV sequence a long gap may therefore not count at all. Use this mechanism only if the frame logs show that the counters really advanced and the competitor’s limit was passed.
- **Expected weaknesses to state honestly:** very small targets at 640 input without training on this data, and strong camera motion, since MMA-SORT has no compensation.

**Step 2: windows.** Use sequences with one ground-truth ID. If there are none, use up to 2 UAVs and tell the owner. The final video is 15 seconds **including** the freezes, so the source window is 15 seconds minus 1 second per pause. Slide in 1-second steps. For each window compute misses, ID switches and matched-frame percentage per model, plus gap length, largest displacement from the prediction and estimated camera motion.

**Step 3: a window qualifies only if** it has at least 1 miss from either model; MMA-SORT has fewer ID switches and no more total events; a Step 1 mechanism is visible; the UAV is clearly visible to a viewer; and there are at most about 4 pauses. Rank by advantage, then by visual quality.

**Step 4: show the owner the top 3 and wait.** Give sequence and frames, event counts, the mechanism in one sentence, 2 stills and the timeline image.

**Step 5:** record hypotheses, criteria, ranking and the choice in `selection.md`.

**Honesty:** burn in `Selected 15-s example (seq X, frames a-b) - see full-dataset metrics`. Keep the full comparison unchanged even if the competitor wins. If no window qualifies, say so and propose which criterion to relax. Do not relax it silently.

### 9.3 The side-by-side video

- **Panels:** MMA-SORT left, competitor right, same frame. Title bar with the model name and `misses: n   ID switches: m`.
- **On an event:** freeze for 1 second, thick red border on each panel with an event, red circle on the object, and a caption such as `MISS - UAV GT#12 lost at frame 345` or `ID SWITCH - UAV GT#7: ID 15 -> 22 at frame 345`. Several events in one frame share one pause: up to 3 captions, then `+N more`.
- **Flags:** `--pause-on {all,miss,idsw}` (default `all`), `--pause-seconds 1.0`, `--min-gap-frames 0`.
- **Timeline:** two bars under the panels, MMA-SORT on top, covering the chosen window at a fixed width. Each frame takes the colour of the matched predicted ID, the same colour as its box. Unmatched frames stay empty. Thin neutral outline, white playhead that stands still during a freeze, red tick at each event.
- Draw the bars progressively and save the complete bars as `<SEQ>_timeline.png`. Legend: `colour = track ID, empty = not detected, red tick = event`.
- Height at most 1080 px, even width.

### 9.4 Association-only row (D7) · NEEDS COMPETITOR

If the competitor’s detections can be exported, run the MMA-SORT tracker without Event on them, on the same sequences. This removes most of the detector’s effect. Label it `association only` and keep it apart from the main result.

## 10. Report · NEEDS COMPETITOR for the final version

`REPORT.md` contains data sources with URL and date, and the sequence list; for each model the repo commit, weights with SHA256, exact commands, every setting, environment, GPU and speed; the results table; leaderboard rows labelled as context; the per-sequence table and error breakdown; and these caveats:

1. **Training data.** The evaluation sequences are Track 3 training videos. State from `training_data` whether the competitor was trained on them. If so, its scores are optimistic and the gap is not a fair measure of method quality.
2. **Domain shift.** MMA-SORT was trained on MM-UAV and runs here without RGB and Event. State the detector path.
3. **Not a leaderboard result.** The split and evaluator differ from the official test. The reported numbers come only from the fixed evaluation list, never from hand-picked files. State how many sequences the numbers rest on, and call the 40 a sample.
4. **Weights.** Say exactly which published file was used and whether it is the challenge entry.
5. **Choice of competitor.** Say why it was chosen and which candidates had no public weights.
6. **First-frame boxes** were given to both models, if D6 stayed on.

Call MMA-SORT “the paper’s model, adapted by me”, not a model of the owner’s own. Before a competitor exists, produce only `REPORT_mmasort_only.md`, with no comparison claims.

**Other deliverables:** canonical results per model; `changes_mmasort.patch`, the difference between the authors’ two files and the copies; `changes_competitor.patch` if its code had to change; 3 to 5 annotated frames per model on the same sequence; and `track3_eval/README.md` with the exact commands in order.

## 11. Environment: Windows with WSL2

The owner has confirmed that this machine has WSL2. **Which part runs where is D2: DEFAULT, owner may change.**

| Part | Runs on | Reason |
| --- | --- | --- |
| `START.bat` window, CLI, MMA-SORT, evaluation, videos | Windows, in the project’s existing `.venv` | Already installed and working there |
| Competitor, if it needs Linux | WSL2, in its own environment | Set by `runtime` in the competitor config |
| Competitor, if it runs on Windows | Windows, in its own environment | Same adapter, no WSL2 step |

The CLI on Windows always leads. Only `adapters/competitor.py` knows about WSL2.

**Check once at the start and report:** WSL2 is present (`wsl.exe -l -v`), the GPU is visible inside it (`nvidia-smi`), and free disk space on both sides. If the GPU is not visible, stop and tell the owner. Do not install a Linux NVIDIA display driver inside WSL2; it uses the Windows driver.

**How a WSL2 run works**

1. **Start:** the adapter calls `wsl.exe -d <wsl_distro> -- <command>` with an argument list, one sequence at a time. The window needs no change.
2. **Paths:** picked paths stay Windows paths everywhere. The adapter converts them with `wslpath -a` just before the call. Test spaces and Hebrew letters. Paths inside the competitor’s own setup are Linux paths.
3. **Data:** the master copy stays on the Windows drive. Reading thousands of small images through `/mnt/c` is slow, so copy each sequence to a work folder in the Linux home directory, run there, and copy the result file back at once. Keep the fixed list there between runs if space allows. Delete hand-picked copies afterwards.
4. **Progress and logs:** output streams back through `wsl.exe` to the black window and to `logs/`. Use unbuffered Python output and UTF-8. Success needs exit code 0 **and** a valid result file.
5. **Stop:** closing the Windows side may leave the Linux process running. Start it in its own process group, save the group id, and on cancel stop that group only. Never use `wsl --shutdown` or `--terminate`, because other work may be running there.
6. **GPU:** run the two models one after the other, never together, to stay within 16 GB.
7. **Overnight:** ask the owner to turn off sleep. After an interruption, the same command continues with the next unfinished sequence.

Build and test this now with a small dummy Linux program that reads the images and writes a canonical file. Label it as a stub, as in 3.4.

## 12. Acceptance checks

**START NOW**

1. The existing `START.bat` buttons all work unchanged.
2. Fixture tests give the exact expected misses, ID switches and metrics.
3. With an unfilled config, `compare` exits with code 4, names the missing fields and creates no output.
4. With the stub, `compare` produces the full structure of section 9, with the stub label everywhere. Test a labelled folder, an unlabelled video (no score file may exist), a mix of both, and a file with a Hebrew name.
5. Swapping one stub folder and name for another needs no code change. The dummy Linux program of section 11 runs through WSL2, streams its progress, can be cancelled without leaving a process behind, and resumes.
6. A search of `track3_eval/` finds no competitor name outside `configs/`.
7. The equality test in 5.4 passes.

**NEEDS DATA**

8. Options 1 and 2 run end to end on 1 sequence and create exactly the structure of section 7.
9. Buttons and command line give identical tracks for the same choices. Picking the prepared folder runs exactly the fixed list of 40. Extending the list reruns none of the finished sequences.

**NEEDS COMPETITOR**

10. Option 3 runs end to end on 1 sequence.
11. Before the final video, the owner has chosen from the shortlist and seen 4 stills: a normal frame, a miss pause, an ID switch pause if there is one, and the timeline.
12. ID switches in the events file equal TrackEval’s IDSW on that sequence. Explain any difference between misses and FN; misses should be fewer, because each is counted once.
13. Every colour change in the timeline matches an ID switch or a re-detection under a new ID, and every empty stretch matches unmatched frames.

### Report to the owner at these points

1. No-AI-traces check, machine facts and base branch.
2. The interface and the stub comparison work.
3. Equality test passed.
4. Data ready, detector path chosen, time estimate.
5. MMA-SORT run done.
6. Competitor config filled and approved.
7. Competitor run done.
8. Report done. Ask whether to delete the plan branch, feature/track3-eval.

## Appendix A. A possible candidate, not selected

**Do not use this unless the owner chooses it.** These notes save work if the choice is Strong Baseline (YOLOv12 + BoT-SORT-ReID, Yu-Hsi Chen, `https://github.com/wish44165/YOLOv12-BoT-SORT-ReID`), which received the 3rd Place Award in Track 3.

- **Weights:** `BoT-SORT/yolov12/weights/v1/MOT_yolov12n.pt`, SHA256 `d319ddad0bd68327abbe1f8bf8077ea7db1e63f6393cb4422d123b5036de803c`. Its training record says image size 1280 and 42 epochs. That matches Trial 11 in the paper, **not the award entry** (Trial 20: 1600, 11 epochs). Call it “the published checkpoint”, never “the award-winning weights”. `ViA_yolov12n.pt` is from July 2025, after the challenge.
- **Training data:** detector and ReID were trained on frames from all 200 Track 3 training videos.
- **Entry point:** `tools/inference.py`, run from `BoT-SORT/`. `run_track3.sh` is broken at present: old weights path and wrong folder layout.
- **ReID:** `config.yaml` and `model_0016.pth` are at the root of the Hugging Face repo `wish44165/YOLOv12-BoT-SORT-ReID`. The script contacts Hugging Face on every run, so cache them first.
- **Windows:** the repo has `requirements_win.txt` without flash-attn, and the code falls back without it.
- **Demo:** each demo sequence has only 10 images and first-frame labels.
- **Behaviour:** lost tracks 60 frames with the flag below, no update on empty frames, ReID only from IoU 0.5, camera motion compensation on, input 1600, boxes up to 10 px² removed.
- **Pitfalls:** `cuda:0` is hard-coded; `--fuse-score` works in reverse, so do not pass it; unconfirmed tracks are written; frame-1 detections are replaced by the given boxes; RANSAC makes it non-deterministic; `--nosave` still writes a video when a frame has no detections, and that step can fail.
- **Output:** `frame,id,x,y,w,h,1,1,1`, 1-based, top-left, original pixels.

```bash
python tools/inference.py --weights <WEIGHTS> --source <DATA_ROOT>/<SEQ>/ \
  --with-initial-positions --initial-position-config <FIRST_FRAME_FILE> \
  --img-size 1600 --track_buffer 60 --device "0" --agnostic-nms \
  --save_path_answer <OUT_DIR> \
  --with-reid --fast-reid-config logs/sbs_S50/config.yaml \
  --fast-reid-weights logs/sbs_S50/model_0016.pth \
  --hide-labels-name --nosave
```

**Dist-Tracker** (`https://github.com/earth-insights/Dist-Tracker`), which claims first place, had no public weights when checked on 21 and 24 Dec 2026.

## Appendix B. What happened to each part of the original brief

| Original section | Status |
| --- | --- |
| 0 Context and goal | Kept. Competitor is now a placeholder; WSL2 kept, used for a competitor that needs Linux (11) |
| 1 Known facts | Kept in 6. Strong Baseline facts moved to Appendix A, with the weights claim corrected |
| 2 Data | Kept in 6. Fallback corrected: 102 labelled sequences, not 200. 40 sequences first, then all |
| 3 Model A, Strong Baseline | Changed on purpose: generic adapter in 3, details in Appendix A |
| 4, 4.1 MMA-SORT changes | Kept in 5. Stage 3 stays on; authors’ files are copied, not edited; two IR paths |
| 4.2 Internals | Kept in 5.1, checked against the code |
| 4.3 Smoke test | Kept in 5.5. The frame-count check now uses processed frames |
| 5A Six scripts | Kept in 6.2 and 7. Low coverage is a warning |
| 5 Evaluation | Kept in 7, with explicit TrackEval settings and pooled MOTA added |
| 6 Caveats | Kept in 10, made generic |
| 7 Deliverables | Kept in 10 |
| 8 Rules | Kept in 0 and 2. Every push now needs a yes |
| 9 Build the menu after sections 3 to 5 | Changed on purpose: the interface comes first |
| 9.1 Branch and git | Kept in 2. `.git/info/exclude` replaces `.gitignore` for local files; checks look at added lines |
| 9.2 Menu options | Kept in 8, as buttons in the START.bat window. The single-sequence choice is now a file picker |
| 9.3 Systems | Kept in 5.3. Two presets lost their paper row numbers |
| 9.4 Output folders | Kept in 7 |
| 9.5, 9.5a Comparison and clip | Kept in 9. The comparison runs on picked files or the fixed list. The long-gap hypothesis is now conditional |
| 9.6 Acceptance checks | Kept in 12, split by what each needs |

**Dropped:** nothing except the fixed choice of Strong Baseline and the instruction to search for its award checkpoint now.
