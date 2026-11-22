# MM-UAV / MMA-SORT portable package

Runs the tracker from the paper **"A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles"** (arXiv 2511.18344) on your own videos, on Windows, without changing a single file of the authors' code.

**Start here: double-click `INSTALL.bat` in the master folder** (installs everything onto a local disk, for PCs whose C: is wiped on boot; see [RUN_STEPS.md](RUN_STEPS.md), first section). Manual install: [RUN_STEPS.md](RUN_STEPS.md).

| Document | What it is |
|---|---|
| `..\INSTALL.bat` | One-click install from the master: pinned, verified downloads; creates RUN_VIDEO.bat, SAVE_RESULTS.bat, CLAUDE.bat |
| `..\PORTABLE_PLAN.md` | What is stored on the master and what is downloaded on every install |
| [RUN_STEPS.md](RUN_STEPS.md) | Numbered checklist for the target PC (install, preflight, first run) |
| [README_RUN.md](README_RUN.md) | Full run reference: windows, modes, outputs, command line, speed, troubleshooting |
| [ADAPTER.md](ADAPTER.md) | How the adaptation layer works, why each fix is needed, proof the authors' files are untouched |
| [GUIDE.md](GUIDE.md) | The paper, the method, checkpoint-to-result mapping, verdict for your own video, open questions |
| [PAPER_INFO.md](PAPER_INFO.md) | Fact sheet with sources and check dates |
| [SUMMARY.md](SUMMARY.md) | Paper selection: requirements and result |
| `paper\` | The arXiv PDF (v3) |

## Folder layout

```text
mmuav_portable\
  repo\            the authors' repository (unchanged) + our adapter, scripts and weights
    setup.bat        install / check the Python environment
    PREFLIGHT.bat    one-time check on a new PC
    run_video.bat    run the tracker (double-click)
  data\
    input\         put your videos here (optional)
    output\        results, one folder per run
    work\          temporary frames during a run (created and cleaned automatically)
  docs\            this documentation
```
