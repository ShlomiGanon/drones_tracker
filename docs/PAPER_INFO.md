# Paper fact sheet

All values were read from the source in the last column, checked 08/11/2026.

| Item | Value | Source |
|---|---|---|
| Title | A Tri-Modal Dataset and a Baseline System for Tracking Unmanned Aerial Vehicles | https://arxiv.org/abs/2511.18344 |
| Authors | Tianyang Xu, Jinjie Gu, Xuefeng Zhu, Xiao-Jun Wu, Josef Kittler (Jiangnan University; Kittler: University of Surrey) | https://arxiv.org/html/2511.18344v3 |
| Paper link | https://arxiv.org/abs/2511.18344 – latest version v3 (17/03/2026); v1 23/11/2025 | https://arxiv.org/abs/2511.18344 |
| Journal / conference | arXiv preprint, not yet published in a journal or conference (Google Scholar: "arXiv preprint arXiv:2511.18344"; Semantic Scholar: "Published in arXiv") | Google Scholar search for the title; https://www.semanticscholar.org/paper/0d5fda216117058f941659b48f4daab32f00e9c3 |
| GitHub repo | https://github.com/JJGU2291/MM-UAV-Benchmark | linked from the project page (`index.html`, `README.md` of https://github.com/xuefeng-zhu5/MM-UAV at commit 5e79a57) and the evaluation toolkit README |
| GitHub stars | 38 (forks: 5) | https://api.github.com/repos/JJGU2291/MM-UAV-Benchmark |
| Repo creation date | 21/11/2025 (created_at 2025-11-21T18:12:28Z) | https://api.github.com/repos/JJGU2291/MM-UAV-Benchmark |
| Official commit used | `5051e4451a2b66dba9128fb0f766832152e7d120`, 18/03/2026 (tag `upstream-original`) | `git log` of the clone |
| Project page | https://xuefeng-zhu5.github.io/MM-UAV/ (source: https://github.com/xuefeng-zhu5/MM-UAV, commit `5e79a57c3358a049346dce4c26062b362d9c85e5`; the local copy formerly in `docs\archive\` was removed on 2026-11-09 because it is public) | repo README |
| Evaluation toolkit | https://github.com/JJGU2291/MM-UAV-Evaluation-ToolKit, commit `a468fb66db9e67c00357e1bd3f169745c389bab7` (27/11/2025) | repo README; `git log` of the clone |
| Weights | Google Drive folder https://drive.google.com/drive/folders/1MaQk8MA_63wHam6Bwr44NYHIg4pPl1qd (5 files, SHA256 in `setup\dependencies.json`) | repo README |
| Dataset | Baidu Disk https://pan.baidu.com/s/1xYzvams9X972rGBm-RgY_g?pwd=mmmm (extraction code `mmmm`), ~400 GB extracted; not downloaded | repo README |
| YouTube video | none found: no link on the project page, in the repo README or on arXiv; YouTube searches "MM-UAV tri-modal dataset tracking unmanned aerial vehicles" and "\"MMA-SORT\" UAV" returned no video of this work | youtube.com search; project page repo (xuefeng-zhu5/MM-UAV @ 5e79a57) |
| Citations – Google Scholar | 6 ("Cited by 6") | Google Scholar search for the exact title |
| Citations – Semantic Scholar | 4 | https://www.semanticscholar.org/paper/0d5fda216117058f941659b48f4daab32f00e9c3 |
| h-index – first author (Tianyang Xu) | 43 (citations 8921; i10-index 105) | https://scholar.google.com/citations?user=bbSNrAgAAAAJ (verified email at jiangnan.edu.cn) |
| h-index – corresponding author | **unconfirmed**: the paper (v3 PDF and HTML) marks no corresponding author. The arXiv submitter is Jinjie Gu; the only Google Scholar profile under that name belongs to a researcher at Ant Group (machine learning / recommendation), not the paper's author, so no h-index is given | arXiv abstract page ("From: Jinjie Gu"); Google Scholar author search "Jinjie Gu" |
| Reported results | MMA-SORT (DefConv) HOTA 56.15 RGB / 66.57 IR, 47 FPS; MMA-SORT (STN) HOTA 56.43 / 66.81, 81 FPS (RTX 4090) | Table II, arXiv v3 |
