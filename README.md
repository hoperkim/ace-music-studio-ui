# ACE Music Studio UI

A lightweight, zero-dependency Studio UI wrapper for **[ACE Music V1 Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash)** (`v0.2.x`).

It runs the official `acemusic` binary as a managed local service and transparently enhances its web interface via a pure Python stdlib reverse-proxy — keeping **100% of official features** (real-time AudioWorklet streaming, ABC score editing, covers, retakes, LoRA, Plan preview) while adding studio quality-of-life controls.

## Features

- **Top-Bar Quit & VRAM Release (`⏻ Quit` / `⏻ 종료`)**: Cleanly stops `acemusic` and its GPU worker processes in one click and immediately releases VRAM.
- **60fps Main-Playback Score Sync**: Press the main audio player's **Play** button and watch both the **Piano Roll** and **Sheet Music (Staff)** follow the live audio timeline smoothly. Clicking a note in either view also seeks main playback.
- **Zoomed Piano Roll Follow Flow**: Rolling 12-second zoomed window that glides smoothly along the glowing blue playhead, with a left piano key gutter and active note highlights.
- **Logic Pro-Style Live Chord LCD**: Real-time chord recognition (`F#m7`, `Dmaj7`, `E`, etc.) + deduplicated pitch classes in a zero-jitter fixed-height HUD.
- **Synthesia-Style Live Mini-Keyboard**: Horizontal 4-octave+ piano bar beneath the score that lights up every sounding key simultaneously — handles dense 6–10 note chords without text clipping or layout shift.
- **Resizable Score Panel & Viewport**: Drag the left edge of the right-hand panel to widen the score view (saved in `localStorage`, double-click to reset), and drag the bottom edge of the score area to resize vertically.
- **Live NVIDIA VRAM Monitor & Quick Outputs Folder**: Shows live `nvidia-smi` VRAM usage in the top bar and opens your output directory in one click.
- **Auto English / Korean Localization**: Automatically follows the UI language selector (`en` / `ko`, including `C·D·E` vs `도·레·미` note labels).

## Requirements

- Python **3.10+** (standard library only — no `pip install` required)
- Official **[ACE Music V1 Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash)** installed (`acemusic` / `acemusic.exe` in `PATH`, `~/.local/bin/`, or `./bin/`)

> **Note**: This repository contains only the UI wrapper. Model weights and the `acemusic` binary are **not** included and must be installed from the official repository.

## Quick Start

```bash
git clone https://github.com/hoperkim/ace-music-studio-ui.git
cd ace-music-studio-ui
python ace_studio_ui.py
```

- **Windows**: Double-click `launch_studio.bat` (or pass arguments via terminal).
- **macOS / Linux**: Run `./launch_studio.sh`.
- Open `http://127.0.0.1:23765` (opens automatically by default).

## CLI Options & Environment Variables

| Option | Env Variable | Description |
| :--- | :--- | :--- |
| `--bin PATH` | `ACEMUSIC_BIN` | Path to `acemusic` / `acemusic.exe` (auto-detected by default) |
| `--python PATH` | `ACEMUSIC_PYTHON` | Python interpreter for ACE Music inference workers |
| `--models DIR` | `ACEMUSIC_MODELS` | Models directory (`lm-int8/`, `dit/`, `decoder/`, etc.) |
| `--out DIR` | `ACEMUSIC_OUT` | Generated songs output directory (default: `./outputs`) |
| `--port PORT` | `ACEMUSIC_UI_PORT` | Studio UI port (default: `23765`) |
| `--backend-port PORT` | `ACEMUSIC_BACKEND_PORT` | Internal `acemusic` port (default: `23766`) |
| `--no-browser` | `ACEMUSIC_NO_BROWSER=1` | Do not launch a browser tab automatically |

## License

MIT License — see [LICENSE](LICENSE).
