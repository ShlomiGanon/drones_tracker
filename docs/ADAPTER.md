# The adaptation layer (`repo\mmuav_adapter\`)

The authors' code does not run as shipped on Windows or on a modern Python. Every problem is fixed **from outside, at run time** (shims) or **with data** (how the frames are staged). No file of the authors' repository is changed, added or removed.

## Run path

```text
run_video.bat -> scripts\run_video.py          windows, probing, sync, staging, results
              -> python -m mmuav_adapter.tracker_run   (separate process)
                   shims.install()
                   import tools\masort-multi2-event.py as a module
                   cwd = weights folder, sys.argv = flags accepted by the authors' parser
                   authors' process_sequences(['seq01'], <work>, fp16, device, False)
                     -> authors' main(exp, args) -> authors' image_track(...)
```

The tracking loop is the authors' own. `tracker_run.py` only prepares the call: it sets the shims, the current folder, `sys.argv`, and `exp.output_dir`. For the last one it wraps the module's `get_exp` reference, so the experiment object the authors create points at the staging folder.

## Shims (`shims.py`, installed before any authors' import)

| Shim | Why it is needed |
|---|---|
| NumPy aliases `np.float`, `np.int`, `np.bool`, `np.object` | removed in NumPy 1.24; used by `tracker\ma_sort_event.py` (`np.float`, line 34) and `tracker\matching.py` |
| `cython_bbox` registered in `sys.modules` (pure NumPy `bbox_overlaps`) | `tracker\matching.py` imports `cython_bbox`, which needs a C compiler on Windows. Same formula, including the `+1` pixel convention; `check_package.py` compares it with a line-by-line transcription of the original loop on 200 random cases (max difference 0) |
| import hook for `yolox.models.yolo_pafpn2` -> alias of `yolox.models.yolo_pafpn2_base.YOLOPAFPN2` | imported by `yolox\models\__init__.py` and `yolox\models\yolox2.py`, but the file is not in the repository. `yolo_pafpn2_base.YOLOPAFPN2` is the class the authors' `Exp2.get_model()` uses for the stage-1 two-stream model, and the stage-1 checkpoint loads into it strictly. The hook sits at the end of `sys.meta_path`, so a real file would take precedence |
| stub `fast_reid.fast_reid_interfece` | imported by both MA-SORT trackers; its only use is commented out (`ma_sort_event.py:284`, `ma_sort2_event.py:281`); importing the real one pulls in the whole fast_reid package (yaml, yacs, …) |
| stub `tracker.gmc` | imported by both trackers; its only use is commented out (`ma_sort_event.py:286`, `ma_sort2_event.py:283`) |
| fallback stub `matplotlib` | imported (`plt`) by the trackers but never used on the run path. Here matplotlib is installed anyway (pycocotools depends on it), so the stub is only used if it is missing |
| `torch.load` default `map_location="cpu"` without CUDA, `weights_only=False` | the exp files call bare `torch.load()` for the stage-1 weights; on a CPU-only PC this fails for GPU-saved checkpoints. torch ≥ 2.6 (the cu128 build) changed the `weights_only` default |
| UTF-8 stdout/stderr | the exp files print emoji (`❄️`, `🔥`) while building the model, which crash legacy code-page consoles |
| silence of the build-time layer listing | the same exp code prints one line per network layer ("Will not train these layers" …). Only these lines are dropped (their count is logged); every warning, error and log line stays visible and goes to `run_log.txt` |

## Data preparation instead of code changes

| Behaviour of the original | Solution |
|---|---|
| Always reads an IR image (`img_path.replace("rgb", "ir")`) | without IR input, `ir_frame\` holds hard links to the RGB frames |
| `img_event=None` crashes: `get_crops2()` always crops the event image, even without `--use_event_3` | without event input, `event_frame\` holds **one** white image of RGB size, hard-linked under every frame name. White is the background colour of `EventExtractor`, so the event feature is neutral; `--use_event_3` stays off |
| Replaces **every** `rgb` in the whole path | frames are staged in `data\work\w<id>\test\seq01\{rgb_frame,ir_frame,event_frame}\`, and the run checks that `rgb` occurs exactly once in the full path |
| `cv2.imread` fails on non-ASCII paths | the staging path must be ASCII-only (checked); inputs on non-ASCII paths are read by ffmpeg, with an ASCII-copy fallback |
| Results go to `exp.output_dir` (`./YOLOX_outputs`) | `exp.output_dir` points at the staging folder; results are copied to `data\output\<name>\` afterwards |
| Loads weights by paths relative to the current folder (`pretrained/…`, `YOLOX_outputs/…`) | the current folder is set to the weights folder for the run |
| `--p 2` with one sequence gives a chunk size of 0 (`len(seqs) // 2`) | always `--p 1`, and our code calls `process_sequences` for the one sequence directly |
| Reads `exp_file` relative to the current folder | the absolute path of the authors' exp file is passed |

Kept as the authors wrote it: results only for frames 1, 21, 41, … (`frame_id % 20 == 1`); the drawn frames of both streams (`--save-frames`); `args.fps = 30` set inside `process_sequences`; `exp.test_conf` overwritten by `--conf 0.3`.

**Extra compute:** the IR detector head and the IR tracker run in every mode, including RGB only, where they process the RGB copy. Their output is not saved in that mode.

## Proof that the authors' files are untouched

- The official commit is tagged `upstream-original` (`5051e4451a2b66dba9128fb0f766832152e7d120`, 2026-03-18 17:21:47 +0800). INSTALL.bat fetches exactly this commit into `<install>\repo\`, verifies every file against `install\upstream_benchmark.sha1` and sets the tag. Our files are not committed there: they come from the master's `overlay\repo\`. The git history of our work (branch `portable-windows`, 4 commits) is kept as `install\history\ourwork.bundle` on the master (unbundle on top of commit 5051e44).
- The repository uses `core.autocrlf=false`, so files on disk are byte-identical to the blobs.
- `scripts\check_package.py` hashes every file of the tag that is present on disk as a git blob and compares: **640 files identical, 55 excluded by sparse checkout (`assets\`: 24 GIF, 24 MP4, 5 PNG, 2 JPEG shown in the README), 0 changed, 0 added** to the authors' folders (checked 08/11/2026).
- `git diff --stat upstream-original` over all the authors' paths is empty.
- Our local ignores (`/weights/`, `/evaluation/`, `/.venv/`, `/python_exe.txt`, …) are in `.git\info\exclude`; the authors' `.gitignore` is unchanged.

## Our files

```text
repo\mmuav_adapter\  __init__.py  paths.py  shims.py  runtime.py  tracker_run.py  mock_detector.py
repo\scripts\        run_video.py  pickers.py  mediatools.py  selftest.py  make_test_video.py  detect_gpu.py
                     check_package.py  check_checkpoints.py  check_pipeline.py
repo\                setup.bat  run_video.bat  PREFLIGHT.bat  requirements-portable.txt  requirements-core.txt
                     checksums.txt  .gitattributes
repo\evaluation\     evaluate_one_sequence.py   (copied only when the evaluation toolkit is installed: INSTALL -WithEvaluation)
```

On the master these files live in `overlay\repo\` (same relative paths); INSTALL.bat copies them on top of the authors' code and refuses if one would overwrite an authors' file.

`mock_detector.py` is for tests only (`--mock-detector`, hidden). It replaces the detector network returned by `exp.get_model()` with two moving boxes, so the authors' loop (image reading, preprocessing, NMS, both trackers, real ReID, drawing, result writing) can be tested without real detection.
