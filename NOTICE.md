# Credits and licenses

## The tracker (authors' code)

The folder `repo/` contains the tracking code written by the authors of the paper:

> T. Xu, J. Gu, X. Zhu, X.-J. Wu, J. Kittler,
> *A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles*,
> arXiv 2511.18344 - https://arxiv.org/abs/2511.18344

- Source: https://github.com/JJGU2291/MM-UAV-Benchmark, commit `5051e4451a2b66dba9128fb0f766832152e7d120`
  (the `assets/` folder with demo pictures and videos is left out).
- License: Apache License 2.0 - see `repo/LICENSE`. The included `repo/fast_reid/` keeps its own license file.
- These files are **not changed**. `setup/upstream_benchmark.sha1` lists a fingerprint of every file, and
  `repo/scripts/check_package.py` checks that they still match.

## The evaluation toolkit (optional download)

Downloaded only if you ask for it, from https://github.com/JJGU2291/MM-UAV-Evaluation-ToolKit,
commit `a468fb66db9e67c00357e1bd3f169745c389bab7` (Apache License 2.0).

## The model files (weights)

The 5 model files were published by the same authors (Google Drive folder linked from their GitHub page).
For this project they are attached to a GitHub Release. If it is not visible without a login, `START.bat` opens the
authors' page instead.

## OC-SORT (used only for the comparison)

`mmuav_eval/third_party/ocsort/` holds files of OC-SORT, commit `8462e7e`, MIT License (the licence text is in that
folder). `mmuav_eval/detect.py` and `mmuav_eval/mmasort/tracker.py` follow parts of the authors' MMA-SORT code; the
changes are described at the top of each file.

## Our own additions

Everything that makes the authors' code run on Windows with a modern Python:
`repo/mmuav_adapter/`, `repo/scripts/`, `repo/evaluation/evaluate_one_sequence.py`, `repo/checksums.txt`,
`START.bat`, `setup/`, `docs/`, and the files at the top of this project.
