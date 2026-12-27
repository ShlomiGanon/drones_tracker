# MM-UAV comparison: scripts and settings of the runs

The helper scripts and settings used on 24 Dec 2026 to compare MMA-SORT, BoT-SORT and OC-SORT on MM-UAV, and for the ablation of MMA-SORT. The program itself is in `mmuav_eval/`. The scripts are kept exactly as they were used, except `ablation/run_lab_rest.py` and `ablation/score_lab.py`. These two were written again afterwards from the description of the last run on 27 Dec 2026. They were tested with stand-in data only, not with the real detector. Results, videos, tracks and labels are not in this repository.

**Paths:** many files point to `D:\mmuav_work` (also written `D:/mmuav_work` or `/d/mmuav_work`). Change these paths on another computer. The `.sh` files need Git Bash.

## Needed to repeat the runs

- This repository, set up with `START.bat` (Python environment and model weights)
- The MM-UAV test images from ModelScope (`JinjieGu/MM-UAV`), fetched with `mmuav_eval/fetch_sequences.py`
- The authors' evaluation toolkit with the ground-truth labels, for scoring
- The fixed lists and settings in `mmuav_eval/configs/`: `eval_seqs.txt`, `rest_seqs.txt`, `competitors.json`
- `runs/run40.sh` or `runs/run121.sh`, then `mmuav_eval.tables`, `mmuav_eval.events` and `mmuav_eval.report` for the scores and the report
- For the ablation: the saved detections of the 121-sequence run, the list of runs made with `mmuav_eval.ablation plan` and `mmuav_eval.ablation_six fix`, then `ablation/run_ablation.sh` and `ablation/run_ablation_new.sh`, then `mmuav_eval.ablation_six score`

The other scripts are not needed for this. They document how things were checked.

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
| `run_lab_rest.py` | **Reconstruction, not the script that made the results.** Runs OGAA OFF and ADFM OFF on the 81 sequences after the first 40, on the lab computer, and saves and checks each finished sequence on a second drive |
| `score_lab.py` | **Reconstruction, not the script that made the results.** Partial and final scores of the full model, OGAA OFF and ADFM OFF, all from the lab computer |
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
| `test_start.ps1` | Clicks every button of the `START.bat` window and tests the MM-UAV actions |
| `test_weights.ps1` | Tests the download of the model files with small stand-in files |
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
