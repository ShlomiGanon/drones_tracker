# MM-UAV comparison: scripts and settings of the runs

MMA-SORT, BoT-SORT and OC-SORT on the MM-UAV test set, all on the same detections, and the ablation of MMA-SORT. The program is in `mmuav_eval/`. This folder has the instructions, and the scripts and settings of our runs of December 2026. Results, videos, tracks and labels are not in this repository.

## Repeat the experiments

1. Set the project up with `START.bat` > **Install Dependencies**. Also tick the two optional parts **Evaluation toolkit** (official labels) and **filterpy** (used by OC-SORT).
2. Click **Repeat the Experiments**, or run this from the project folder:

   ```
   tools\python\python.exe -m mmuav_eval.experiments plan --seqs 0335
   tools\python\python.exe -m mmuav_eval.experiments run --seqs 0335
   tools\python\python.exe -m mmuav_eval.experiments check --seqs 0335
   ```

`--seqs` takes one or more sequences (`0335,0408`), `40` (`mmuav_eval/configs/eval_seqs.txt`) or `121` (those and `rest_seqs.txt`). `--steps compare` or `--steps ablation` runs one half; the ablation uses the detections of the comparison. `--workers` sets how many sequences run at the same time (about 230 MB of graphics memory each). `plan` only shows what would run. A run that was stopped continues with the same command. `check` proves on the finished tracks that each switched-off part was really off.

The pictures come from ModelScope (`JinjieGu/MM-UAV`, no login) and are kept in the work folder, `data/experiments`. The results are in `data/output/experiments_<sequences>`: `COMPARISON.md`, `ABLATION.md`, the same as `.csv`, the scores of each sequence, `settings.json` and all tracks. On the graphics card of our runs (NVIDIA RTX A4000), sequence `0335` gives exactly our detections and tracks. On another card the numbers differ slightly, and in a single sequence a tiny difference can swap two crossing drones: with a GRID T4, OGAA OFF on the thermal camera of `0335` gave a HOTA of 62.5 instead of 71.1.

| Row of the comparison | Settings |
| --- | --- |
| MMA-SORT | The authors' settings, as in `script/final_def.sh` |
| BoT-SORT, OC-SORT | Settings in `mmuav_eval/configs/competitors.json`, fixed before scoring |
| BoT-SORT as shipped, OC-SORT with 0.3 | Two extra rows, in the same file: BoT-SORT with its picture crops as shipped, and OC-SORT with the detector threshold 0.3 |

| Row of the ablation | What is off | Runs again |
| --- | --- | --- |
| Motion Re-ID, Association1, Association2, Association3, Appearance Re-ID, KalmanFilter | One part of the tracker | Only the tracker, on the saved detections |
| OGAA, ADFM | One part of the detector, switched off at inference, not retrained | Detector and tracker |

## The scripts of our runs

The files below document how our runs were started, watched and checked. They are not needed for the steps above. Many point to `D:\mmuav_work` (also written `D:/mmuav_work` or `/d/mmuav_work`); change these paths on another computer. The `.sh` files need Git Bash.

## runs

| File | What it does |
| --- | --- |
| `run40.sh` | Detection and all tracker passes on the 40 sequences |
| `run121.sh` | Downloads the other 81 sequences, checks the data, then detection and all tracker passes on all 121 |
| `compare_40/config.json` | Settings of the 40-sequence run, fixed before scoring |
| `compare_121/config.json` | Settings of the 121-sequence run |
| `watch121.sh` | Prints the progress of the 121-sequence run, one line per 10% |
| `bench.py` | Measures the detector speed with 1, 3 and 6 processes |
| `speed.py` | Measures the download speed with 1 to 16 connections |

## ablation

| File | What it does |
| --- | --- |
| `run_ablation.sh` | Runs Motion Re-ID, Association2 and Appearance Re-ID OFF, one after the other |
| `run_ablation_new.sh` | Runs KalmanFilter, Association1 and Association3 OFF at the same time; finished files are skipped |
| `watch_new.py` | Prints the progress of the three parallel runs |
| `run_ogaa_adfm.py` | Runs OGAA OFF and ADFM OFF with `mmuav_eval.ablation_network` (switched off at inference, not retrained) and saves the finished files to a second drive |
| `run_lab_rest.py` | Runs OGAA OFF and ADFM OFF on the 81 sequences after the first 40, or on any list (`--seqs`), and saves and checks each finished sequence in a second folder (`--backup`). `status` shows what is finished |
| `score_lab.py` | Partial and final scores of the full model, OGAA OFF and ADFM OFF, from runs on the same computer |
| `motion_proof.py` | Shows that Motion Re-ID was really off: tracks that differ, score changes, and the authors' own trackers with `use_event_3` off |
| `motion_cue.py` | Measures how often the event cue is used and how often it refuses a match |
| `event_empty.py` | Counts how many labelled colour drones have an empty event picture around them |
| `Motion_Re-ID_OFF/config.json` | Settings of this run |
| `Association2_OFF/config.json` | Settings of this run |
| `Appearance_Re-ID_OFF/config.json` | Settings of this run (Association2 is then also off) |
| `KalmanFilter_OFF/config.json` | Settings of this run |
| `Association1_OFF/config.json` | Settings of this run |
| `Association3_OFF/config.json` | Settings of this run (new tracks are confirmed by plain IoU only) |

## second_computer

The remaining 81 sequences of the full model, OGAA OFF and ADFM OFF, on a second computer. How to continue them on an empty computer: [RESTART.md](RESTART.md).

| File | What it does |
| --- | --- |
| `run81.py` | Downloads the images in small batches, runs all three versions, saves and checks each finished sequence on a second drive, and continues after a stop |
| `score81.py` | Partial and final scores, the comparison of the 81 with the 40, and the effect of the computer |

## checks

| File | What it does |
| --- | --- |
| `original_one.sh` | Runs the authors' own tracking loop on one sequence, to compare its tracks with ours |
| `resume.py` | Stops a tracker run on purpose, continues it and compares the tracks with an uninterrupted run |
| `test_start.ps1` | Clicked every button of the `START.bat` window of December 2026 and tested the MM-UAV actions. It does not fit the menu of today |
| `test_weights.ps1` | Tested the download of the model files of that `START.bat` with small stand-in files. It does not fit the program of today |
| `look.py` | Makes pictures of the BoT-SORT crops and of the labels, to look at them |
| `diag.py` | Checks that frames of the finished video of clip B show the right source frame |
| `diag2.py` | The same for four frames, before and after video compression |
| `ties.py` | The same for unclear frames of clips G and H |

## clips

| File | What it does |
| --- | --- |
| `originals.py` | Makes the clean `_original` video beside each comparison video and checks every frame |
| `corners.py` | Finds the picture corner where the zoom box covers the fewest drones |
| `smooth.py` | Measures how smoothly the zoom box follows the drone |
| `smooth2.py` | The same for different smoothing strengths |
| `real.py` | Lists matches, events and IDs in the one-drone candidates, with enlarged pictures |
| `details.py` | Enlarged pictures and boxes away from the drone in the one-drone candidates |
| `trails.py` | Looks for moving points in the one-drone candidates that could be unlabelled drones |
| `objects.py` | Looks for moving points in chosen parts of the sky |
| `point0921.py` | Follows one moving point in sequence 0921 |
| `look_one.py` | Pictures of the one-drone candidates in both cameras |
| `dot.py` | Looks for a small moving point in sequence 0062 |
