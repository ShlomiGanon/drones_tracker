# Continue the OGAA and ADFM runs on an empty computer

The work: MMA-SORT on the 121 test sequences of MM-UAV in three versions: full model, OGAA OFF and ADFM OFF, both switched off at inference, not retrained. The first 40 sequences (`mmuav_eval/configs/eval_seqs.txt`) are finished, from the first computer. The 81 in `rest_seqs.txt` run on a second computer, again in all three versions. Do not repeat the 40, and do not mix files of two computers in one of the 81.

## Where things are

| What | Where |
| --- | --- |
| Code | This repository, branch `main` |
| Results, progress and scores | `F:\saved`; start with `PROGRESS.md` |
| Finished sequences of the 81 | `F:\saved\ablation_work\second_computer_81`; `progress.json` lists them |
| Weights, five files | [Google Drive folder of the authors](https://drive.google.com/drive/folders/1MaQk8MA_63wHam6Bwr44NYHIg4pPl1qd); size and SHA256 in `setup/dependencies.json` |
| Images | ModelScope, `JinjieGu/MM-UAV`; no sign-in. The run downloads them itself, a few sequences at a time |
| Evaluation toolkit with the labels | Address and commit in `setup/dependencies.json`; SHA1 of its files in `setup/upstream_toolkit.sha1` |

## What is needed

- Windows, an NVIDIA card (about 230 MB of graphics memory for each worker), 16 GB RAM, about 20 GB free on a local drive
- Python 3.10.11. The package `python` 3.10.11 from nuget.org only has to be unpacked
- PyTorch 2.5.1+cu124, torchvision 0.20.1+cu124, numpy 1.26.4, opencv-python 4.10.0.84, scipy 1.13.1, pillow 10.4.0, lap 0.5.12. The full list with versions is in `F:\saved\outputs\extra\environment\pip_freeze.txt`

## Steps

Use a work folder with English letters only, no spaces, and never the text `rgb` in its path. Below it is `C:\mmuav_work`.

1. Clone the repository to `C:\mmuav_work\drones_tracker` and check out the branch `main`.
2. Make the environment and install the packages:

   ```
   C:\mmuav_work\python310\tools\python.exe -m venv C:\mmuav_work\venv
   C:\mmuav_work\venv\Scripts\python.exe -m pip install -r F:\saved\outputs\extra\environment\pip_freeze.txt --extra-index-url https://download.pytorch.org/whl/cu124
   ```

3. Put the weights into `repo\weights\pretrained` and `repo\weights\YOLOX_outputs`, as named in `setup/dependencies.json`, and check their SHA256.
4. Unpack the evaluation toolkit into `C:\mmuav_work\toolkit`, so that `toolkit\MM-UAV-Evaluation-ToolKit-<commit>` exists.
5. See what is finished and which sequence is next:

   ```
   C:\mmuav_work\venv\Scripts\python.exe experiments\mmuav_comparison\second_computer\run81.py status
   ```

   By hand: the next sequence is the first name in `mmuav_eval/configs/rest_seqs.txt` that is not a key of `done` in `progress.json`.
6. Start, or continue after any stop:

   ```
   C:\mmuav_work\venv\Scripts\python.exe experiments\mmuav_comparison\second_computer\run81.py start
   ```

   It works in the background, skips finished sequences, and saves each new one to F: at once. Other drive: `--saved PATH`. The log is `C:\mmuav_work\second_computer_81\logs\run.log`, the milestones are in `events.log` beside that folder.

Another kind of graphics card gives slightly different boxes, and now and then another track ID. If the run continues on a third kind of card, say so in the report: `config.json` holds the card of the last start.

## After the 81

The run makes the scores itself: partial ones after 27 and 54 sequences, the final ones at the end, in `F:\saved\outputs\second_computer_ablation`. To repeat only the scoring:

```
C:\mmuav_work\venv\Scripts\python.exe experiments\mmuav_comparison\second_computer\score81.py final
```

Then `F:\saved\analysis_report` still has to be completed: its rows of OGAA OFF and ADFM OFF say RUNNING until then.
