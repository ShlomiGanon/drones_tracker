# Run reference

## The three selection windows

Double-click `START.bat` and click **Track Drones in a Video**. START.bat opens its own Windows file pickers (RGB video, then optional IR and EVENT input) and then this program's confirmation window. If you run `repo\scripts\run_video.py` without arguments instead, the three selection windows below open. Every window stays on top and opens in `data\input\`, though any folder may be chosen. One file per window. The filter shows video files (mp4, avi, mov, mkv); "All files" is also available.

| Window | Title | Cancel |
|---|---|---|
| 1 | Step 1 of 3: Select the RGB (normal colour) video - REQUIRED | exits with a message: RGB is required, nothing is done |
| 2 | Step 2 of 3: Select the IR (thermal) video - OPTIONAL, Cancel to skip | no IR |
| 3 | Step 3 of 3: Select the EVENT video (rendered event frames, as in the MM-UAV dataset) - OPTIONAL, Cancel to skip | asks "Use a folder of event frame images instead? (Yes/No)"; Yes opens a folder picker |

The windows use tkinter. If tkinter is missing, Windows dialogs are opened through PowerShell; failing that, the console asks for paths. `repo\scripts\pickers.py` prints which method will be used. With the PowerShell method the folder picker's title bar reads "Browse For Folder" and the instruction is shown inside the window.

### Which input goes where

- **RGB**: a normal colour camera. Required.
- **IR**: a thermal camera filming the same scene at the same time. Optional.
- **EVENT**: *rendered* event frames, i.e. images made from an event camera's stream, as in the MM-UAV dataset (white background, dark/coloured pixels where brightness changed). Normal cameras do not produce these. Optional. Either a video or a folder of images (sorted in natural order: `ev_2` before `ev_10`).

Only RGB is required. There is no IR-only mode.

## The four modes

| Selected | What the authors' code receives | Event association | Expected quality |
|---|---|---|---|
| RGB | RGB in both streams (the IR stream holds hard links to the RGB frames), blank event frames | off | works; accuracy may be lower than the paper (the detector was trained with a real IR stream) |
| RGB + IR | real RGB + real IR, blank event frames | off | closest to the paper's detector; no event cue |
| RGB + Event | RGB in both streams, real event frames | `--use_event_3` | as RGB, plus the event cue in the third association stage |
| RGB + IR + Event | real RGB + real IR + real event frames | `--use_event_3` | the full setup of the paper |

In every mode the authors' code runs both detector heads and both trackers (RGB and IR); with RGB only, the IR half works on the RGB copy. Its output is not saved.

## Synchronisation

- All inputs are extracted with ffmpeg at the **RGB video's frame rate** into identically numbered frames (`000001.jpg`, …). An IR or event video at another rate is resampled (a warning says so).
- Durations may differ by **up to 2 seconds**: all inputs are trimmed to the shortest, with a warning that lists all frame counts.
- More than 2 seconds: the run is **refused** ("probably not the same recording") and nothing is created.
- Before tracking, the three frame folders must hold identical file lists.

## The confirmation window

After the selection windows, a Yes/No window shows:

- the inputs (full names, or "none")
- the mode, with a quality note
- each input's resolution, fps, frame count and duration
- warnings: portrait video, very long video, trimming, fps resampling, a frame rate far from 30
- the estimated disk use
- the checkpoint (DefConv by default)
- the output folder

**No** exits and changes nothing. The same summary goes to the console and to `run_log.txt`. In command-line mode the window is skipped unless `--confirm` is given.

## Outputs

`data\output\<rgb file name>_<mode>_<variant>\` with `<mode>` = `rgb`, `rgb-ir`, `rgb-ev` or `rgb-ir-ev`. An existing folder is never overwritten: the next run gets `_2`, `_3`, and so on. A file name made only of non-Latin characters (e.g. Hebrew) becomes `video_1`, `video_2`, and so on. The folder is created only after every input has been read successfully.

| File | Content |
|---|---|
| `tracks_rgb_<variant>.txt` | RGB tracks, MOT format `frame,id,x,y,w,h,score,-1,-1,-1` |
| `tracks_ir_<variant>.txt` | IR tracks (only when an IR video was given) |
| `tracked_rgb_<variant>.mp4` | **every** frame of the RGB video with boxes and IDs, drawn by the authors' code |
| `tracked_ir_<variant>.mp4` | the same for IR (only with an IR video) |
| `inputs.txt` | original paths, which input went to which stream, mode, event settings, fps, trimming, warnings |
| `run_log.txt` | the full console output |

**Result files contain only frames 1, 21, 41, …** This is the authors' code (results are saved when `frame_id % 20 == 1`), matching the test-set annotation every 20 frames. The tracker itself runs on every frame, and the videos show every frame.

Staged frames (`data\work\w<id>\`) are deleted after a successful run, unless `--keep-frames` is given. After a failure they are kept for inspection and the message says where.

## Command line (advanced)

Run these from the project folder, after the installation:

```bat
tools\python\python.exe repo\scripts\run_video.py --rgb <path> [--ir <path>] [--event <video or folder>]
              [--variant defconv|stn] [--device auto|gpu|cpu] [--fp16]
              [--keep-frames] [--no-video] [--confirm] [--dry-run] [--frames-only]
              [--weights-dir DIR] [--output-root DIR]
tools\python\python.exe repo\scripts\run_video.py <video> [stn]     old form: RGB only
tools\python\python.exe repo\scripts\run_video.py --help
```

ffmpeg must be on the PATH, or in `tools\ffmpeg\` (where START.bat puts it).

| Option | Meaning |
|---|---|
| `--rgb/--ir/--event` | inputs; a bare file name is looked up in `data\input\` |
| `--variant` | `defconv` (default) or `stn` |
| `--device` | `auto` (GPU if CUDA works), `gpu`, `cpu` |
| `--fp16` | half precision on the GPU |
| `--keep-frames` | keep the staged and drawn frames in `data\work\` |
| `--no-video` | result files only, no mp4 |
| `--confirm` | show the confirmation window in command-line mode |
| `--dry-run` | probe and check everything, create nothing |
| `--frames-only` | extract and stage the frames, then stop (frames kept in `data\work\`) |
| `--weights-dir` | other weights folder (also: environment variable `MMUAV_WEIGHTS_DIR`) |
| `--output-root` | other parent folder for the run folder |

Exit codes: 0 done, 1 error, 2 refused (inputs do not match), 3 cancelled.

## Expected speed

The paper reports **47 FPS (DefConv)** and **81 FPS (STN)** for the full tracker on one NVIDIA RTX 4090 (Table II). Expect less end to end: this package also extracts frames, writes a drawn JPEG for every frame of both streams (`--save-frames`), and builds the videos. On a CPU it is much slower: on the build PC one detector forward pass on the CPU took 0.2–0.3 s in the self-test (checked 08/11/2026), before tracking, ReID and frame writing.

## Tracker settings used

Exactly those of the authors' `script\final_def.sh` / `final_stn.sh`: `--track_high_thresh 0.1 --track_low_thresh 0.1 --new_track_thresh 0.7 --conf 0.3 --appearance_thresh 0.20 --proximity_thresh 0.9 --use_recent True --with-reid --fuse --use_iou_3 --use_app_3`, plus `--use_event_3` only with a real event input (`--event_thresh` stays at the authors' 0.4), `--p 1`, and `--save-frames`. The authors' code fixes the tracker frame rate at 30 (lost tracks are kept for 240 frames).

## Troubleshooting

| Message | Cause / fix |
|---|---|
| `... cannot start, because this is missing` | click **Install Dependencies** in the main window and tick the missing parts |
| `ffmpeg/ffprobe not found` | click **Install Dependencies** in START.bat (it downloads ffmpeg into `tools\ffmpeg\`) |
| `ffprobe cannot read …` | the file is not a readable video; try converting it with ffmpeg |
| `REFUSED: durations differ …` | inputs are not the same recording; trim them to the same span first |
| `the package path is not usable by the authors' code` | the authors' code replaces every `rgb` in the full path and OpenCV needs ASCII paths: move the project to a simple folder such as `C:\drone-tracker` |
| `--fp16 needs a CUDA GPU` | drop `--fp16` or fix the CUDA install (click **Install Dependencies** in START.bat) |
| `missing weight files` | click **Install Dependencies** in START.bat (downloads the missing model files from the GitHub Release and checks their SHA256); verify with `tools\python\python.exe repo\scripts\check_checkpoints.py` |
| `the tracker failed (exit code …)` | read `run_log.txt` in the output folder; staged frames are kept in `data\work\w<id>\` |
| `CUDA out of memory` | close other GPU programs; as a last resort `--device cpu` |
| PyTorch says no GPU is available although the PC has an NVIDIA card | update the NVIDIA driver, then click **Install Dependencies** (delete `dependencies\pytorch_build.txt` first, so that the PyTorch build is chosen again) |
| A dialog does not appear | it may be behind another window only if tkinter is unavailable; check the console; `tools\python\python.exe repo\scripts\pickers.py` shows the dialog method |

Checks that can be run at any time (from `repo\`, with `..\tools\python\python.exe`):
`scripts\selftest.py`, `scripts\check_package.py`, `scripts\check_checkpoints.py`, `scripts\check_pipeline.py`.
