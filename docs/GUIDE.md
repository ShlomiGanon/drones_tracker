# Guide: the paper, the method, and your own video

Paper: T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler, *A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles*, arXiv 2511.18344 (v3, 17 Mar 2026). PDF: https://arxiv.org/abs/2511.18344

## 1. The dataset (MM-UAV)

- 1,321 synchronised sequences (1,200 train, 121 test), > 2.8 million frames per modality, over 30 scenarios, 1–4 UAVs per sequence.
- Annotations every 100 frames (train) and **every 20 frames (test)**, separately for RGB and IR. The event modality has no annotations and is an auxiliary input.
- Very small targets: average 12.4×5.4 px (RGB) and 15.4×6.8 px (IR).

### Camera set-up (quotes from the paper)

> "the UAV targets are simultaneously captured using an infrared camera (infiRay LG6122), an RGB camera (Stereolabs ZED), and an event camera (DAVIS 346), with all modalities synchronised to generate video sequences at 30 frames per second" (Sec. III-A)

> "the resolutions of RGB, IR, and event modalities are 640 × 360, 640 × 512, and 346 × 260 pixels, respectively" (Sec. III-A)

> "Since the relative positions of the RGB and IR cameras remain fixed during data collection, the same matrix can be applied across all sequences" (Sec. V-A, about the STN's initial affine matrix)

The paper also lists "discrepancies caused by sensor placement" among the limitations of the alignment modules (Sec. V-D).

## 2. The method (MMA-SORT)

Tracking-by-detection in two stages:

1. **Detector:** a two-stream YOLOX-S. Separate backbones for RGB and IR. Between backbone and FPN:
   - **OGAA** (Offset-Guided Adaptive Alignment) aligns the RGB features to IR and IR to RGB, in one of two variants:
     - **DefConv:** deformable convolution with learned offsets.
     - **STN:** a spatial transformer starting from a fixed affine matrix computed once from the authors' camera rig (stored in the checkpoint), plus a small learned correction.
   - **ADFM** (Adaptive Dynamic Fusion) mixes each stream with the aligned other stream by channel attention plus a residual.
   - Each stream has its own head and outputs boxes in its own image coordinates. Inputs are letterboxed to 640×640.
2. **Tracker:** separate trackers for RGB and IR (BoT-SORT style: Kalman filter + ReID), each with three association stages:
   - Stage 1: IoU combined with appearance, `d = min(d_iou, d_app)`.
   - Stage 2: appearance only, for leftovers.
   - Stage 3: unconfirmed tracks, combining IoU, appearance and the **event motion embedding**: a training-free 7-D statistic of the non-background event pixels in the box (count, mean/std/range of x and y), compared by cosine distance with threshold 0.4.

## 3. Results and the checkpoints

Table II of the paper (test set, 121 sequences), with the checkpoint in this package that produced each row:

| Checkpoint (repo\weights\…) | Variant | RGB MOTA | RGB HOTA | RGB IDF1 | RGB IDs | IR MOTA | IR HOTA | IR IDF1 | IR IDs | FPS (RTX 4090) |
|---|---|---|---|---|---|---|---|---|---|---|
| `YOLOX_outputs\yolox_s_2_def-tuning-fusion-head\best_ckpt.pth.tar` | MMA-SORT (DefConv) | 63.26 | **56.15** | 74.92 | 159 | 79.48 | **66.57** | 83.75 | 131 | 47 |
| `YOLOX_outputs\yolox_s_2_stn-tuning-fusion-head\best_ckpt.pth.tar` | MMA-SORT (STN) | 63.08 | **56.43** | 74.99 | 151 | 79.91 | **66.81** | 84.62 | 138 | 81 |

For comparison, BoT-SORT in the same table reaches HOTA 44.37 (RGB) and 53.93 (IR).

| Other files | Role |
|---|---|
| `YOLOX_outputs\yolox_s_2_stream\best_ckpt.pth.tar` | stage-1 two-stream YOLOX without alignment/fusion; the exp files load it inside `get_model()` before the final checkpoint replaces all weights |
| `pretrained\multi_uav-rgb.t7`, `multi_uav-ir.t7` | ReID models for the RGB and IR trackers (2915 / 2913 training identities) |

All five load strictly, with 0 missing and 0 unexpected keys (`scripts\check_checkpoints.py`, checked 08/11/2026).

Check against the authors' own numbers (needs the optional evaluation toolkit: START.bat > **Score Results**, then **No** = quick check): `repo\evaluation\evaluate_one_sequence.py --seq 0001` evaluates the authors' published MMA-SORT-Def result for test sequence 0001 with their toolkit and reproduces **HOTA 0.5546, MOTA 0.7433, IDF1 0.6815** (checked 08/11/2026).

## 4. Verdict for your own video

- **It runs.** RGB only works: the authors' code requires an IR stream, so it gets a copy of the RGB frames, plus a blank (white) event stream with event association switched off.
- **Accuracy may be lower than reported**, for these reasons:
  - The detector was trained on paired RGB + IR footage from one specific rig, with tiny drones, 640×360 RGB and 640×512 IR.
  - With RGB only, the fusion module receives two identical streams. That case never occurs in training.
  - The STN variant's built-in RGB↔IR offset belongs to the authors' rig, and in RGB-only mode it is applied between two identical images. This is why **DefConv is the default** in this package. It is reasoning from the code, not a measurement.
  - A real IR video from another rig has a different geometry from the authors' rig.
  - Event frames must be rendered like the dataset's (white background) for the event cue to mean the same thing.
- **The result files hold every 20th frame only.** The videos show every frame.
- **Frame rate:** the authors' code fixes the tracker's frame rate at 30 fps. Lost tracks are kept for 240 frames, which is 8 s at 30 fps.
- **The real check:** run a dataset test sequence (e.g. 0001, from the Baidu download) through the package and score it with `evaluate_one_sequence.py --seq 0001 --result <tracks_rgb_defconv.txt>`.

## 5. Open questions for the authors

1. `yolox/models/yolo_pafpn2.py` is imported by `yolox/models/__init__.py` and `yolox2.py` but is not in the repository. Is it identical to `yolo_pafpn2_base.py`? (Here it is aliased to `yolo_pafpn2_base.YOLOPAFPN2`.)
2. What is the recommended handling when only RGB (or RGB + IR) is available? Is feeding the RGB frames as the IR stream acceptable, and should the STN variant be avoided then?
3. The STN's initial RGB↔IR matrices are fixed to your rig. For another camera rig, should they be recomputed (and how), or is DefConv the better choice?
4. How exactly were the event frames rendered from the DAVIS 346 stream (time window, colours, background)? This is needed to produce compatible event frames from other event cameras.
5. `process_sequences()` sets `args.fps = 30` for every sequence. Should the true frame rate be used for other videos?
6. `--p 2` (as in `final_def.sh`) with a single test sequence gives a chunk size of 0 and fails. Is `--p 1` the intended setting for single sequences?
7. Results are written only for frames with `frame_id % 20 == 1`, matching the test annotation. Is there an intended option to write every frame?
8. The README lists a Google Drive mirror of the dataset as "will be released soon". Is there a date?
