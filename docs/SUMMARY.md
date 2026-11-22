# Paper search: summary

## Result

**Selected paper:** *A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles* (Xu, Gu, Zhu, Wu, Kittler), arXiv 2511.18344 v3, with the official code https://github.com/JJGU2291/MM-UAV-Benchmark (MMA-SORT) and the MM-UAV dataset.

Facts with sources and check dates: [PAPER_INFO.md](PAPER_INFO.md). Method and results: [GUIDE.md](GUIDE.md).

## What this package establishes about the selected paper (checked 08/11/2026)

| Requirement-relevant property | Status |
|---|---|
| Public code | yes: Apache-2.0, 38 stars |
| Public trained weights | yes: 5 files on Google Drive; all load strictly into the authors' models |
| Public dataset | yes: Baidu Disk, ~400 GB (Google Drive mirror announced, not yet available) |
| Runs on Windows without changing the authors' code | yes, through the adapter in `repo\mmuav_adapter\` (see [ADAPTER.md](ADAPTER.md)) |
| Own-video use | yes: RGB only, RGB + IR, RGB + Event, RGB + IR + Event; RGB-only accuracy may be lower than reported |
| Published results reproducible from released material | the authors' raw results for test sequence 0001 score HOTA 0.5546 / MOTA 0.7433 / IDF1 0.6815 with their toolkit, matching their published per-sequence file |
| Peer-reviewed venue | not yet: arXiv preprint |

## Selection requirements and near-miss table

The original paper-search notes (the list of selection requirements and the table of near-miss papers) were not among the material available to this build. The build was given only the selected paper, so these two parts are not reproduced here rather than reconstructed from memory.

| Requirement | Met by the selected paper? |
|---|---|
| *(to be filled in from the original search notes)* | |

| Near-miss paper | Why it was not selected |
|---|---|
| *(to be filled in from the original search notes)* | |
