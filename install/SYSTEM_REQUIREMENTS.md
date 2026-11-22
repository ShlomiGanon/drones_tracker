# System of the reference PC (recorded 2026-11-09)

| Item | Value |
|---|---|
| OS | Microsoft Windows 11 Enterprise 10.0.26100 (build 26100), 64-bit |
| GPU | NVIDIA RTX A4000, 16376 MiB |
| NVIDIA driver | 596.51 |
| CUDA Version (driver, from nvidia-smi) | 13.2 |
| Python (env `mmuav`) | 3.10.22, conda-forge |
| Env location | `C:\anaconda3\envs\mmuav` |
| PyTorch | torch 2.5.1+cu124, torchvision 0.20.1+cu124 (CUDA build 12.4, cuDNN 9.1.0) |
| `torch.cuda.is_available()` | True |
| ffmpeg / ffprobe | 9.0.2-full_build (www.gyan.dev), winget ID `Gyan.FFmpeg` |
| ffmpeg path | `C:\Users\ShlomiG\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\` (on the user PATH via `%LOCALAPPDATA%\Microsoft\WinGet\Links`) |
| Anaconda | Anaconda3 2025.12-2 (base Python 3.13.9), conda 26.1.1, at `C:\anaconda3` |
| Package build chosen by setup.bat | cu124 (from `repo\scripts\detect_gpu.py`) |

Minimum: Windows 10/11 64-bit, Anaconda or Miniconda (or Python 3.10-3.12 via the py launcher), ffmpeg on PATH, internet for the first setup.
An NVIDIA GPU is optional but strongly recommended (CPU runs are very slow).
