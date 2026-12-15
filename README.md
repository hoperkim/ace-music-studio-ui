# ACE Music Studio UI

[한국어](#한국어-안내) · [English](#english)

## 한국어 안내

ACE Music V1 Flash로 만든 음악을 들으면서 악보와 피아노 롤을 함께 볼 수 있는 로컬 웹 UI입니다. 음표를 클릭하면 해당 위치부터 재생됩니다. 실시간 코드와 건반 표시, 악보 확대와 패널 크기 조절, NVIDIA GPU 메모리 확인, 출력 폴더 열기를 지원합니다. 화면 언어를 한국어로 바꾸면 계이름도 도·레·미로 표시됩니다.

### Windows 원클릭 설치

**[ZIP 다운로드](https://github.com/hoperkim/ace-music-studio-ui/archive/refs/heads/main.zip) → 압축 풀기 → `install.bat` 더블클릭**

Windows x64와 지원되는 NVIDIA GPU, 최신 드라이버, 인터넷 연결이 필요합니다. Python을 미리 설치할 필요는 없습니다. 쓰기 가능한 폴더에 압축을 풀고 실행하세요.

1. 설치기가 [공식 엔진 v0.2.1](https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/tag/v0.2.1)을 받아 ZIP과 실행 파일의 SHA-256을 확인합니다.
2. GPU를 감지하고 모델 저장 위치와 추가 다운로드 용량을 표시합니다. 공식 CLI가 Python 환경을 준비하고 필요한 모델을 자동으로 받습니다. **RTX 4080 SUPER에서 모델만 약 8.63 GiB**이며, Python과 GPU 라이브러리에도 별도 공간이 필요합니다.
3. 설치가 끝나면 [스튜디오](http://127.0.0.1:23765)가 브라우저에서 열립니다. **다음부터는 `launch_studio.bat`**을 더블클릭하세요. 만든 곡은 기본적으로 `outputs`에 저장되며 상단의 **⏻ 종료**로 엔진까지 종료할 수 있습니다.

ZIP에는 모델이 포함되어 있지 않습니다. 모델에는 [공식 모델 라이선스](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE)가 적용됩니다.

### 기존 모델 재사용과 문제 해결

- **용량만 확인**하려면 압축을 푼 폴더에서 PowerShell을 열고 `.\install.bat --check`를 실행하세요. 엔진은 설치하지만 Python 환경과 모델은 받지 않습니다. 설치만 하고 실행하지 않으려면 `.\install.bat --no-launch`를 사용하세요.
- **이미 모델이 있으면** 공식 CLI의 저장 경로나 이 폴더의 `models`를 사용합니다. 다른 위치라면 아래 예시의 경로를 바꾸세요. `lm-int8`, `dit`, `decoder` 등이 들어 있는 상위 폴더입니다. 설치기는 경로를 `bin/studio.json`에 기억합니다.
- **설치가 중단되면** 오류 메시지와 네트워크, 모델 드라이브 및 시스템 드라이브의 여유 공간을 확인하고 `install.bat`을 다시 실행하세요. 기존 파일을 확인한 뒤 부족한 모델을 받습니다.
- **포트 사용 중** 메시지가 뜨면 기존 서비스를 종료하거나 `.\launch_studio.bat --port 23865 --backend-port 23866`처럼 다른 포트를 지정하세요.

```powershell
$env:ACEMUSIC_MODELS = "D:\Music\models"
.\install.bat
```

### 수동 설치 및 macOS / Linux

[공식 CLI 설치 안내](https://github.com/ACE-Music/ACE-Music-V1-Flash/blob/main/docs/INSTALL.md)에 따라 환경에 맞는 엔진을 설치하세요. UI 자체에는 Python 3.10 이상이 필요합니다. Windows AMD GPU는 공식 안내의 별도 ROCm 환경을 사용하세요.

**macOS / Linux**

```bash
~/.local/bin/acemusic setup
~/.local/bin/acemusic download
bash launch_studio.sh
```

Windows에서 엔진과 Python 환경, 모델을 이미 갖춘 경우 설치기를 건너뛰고 아래처럼 실행할 수 있습니다.

```powershell
.\launch_studio.bat --bin "D:\Music\bin\acemusic.exe" --python "D:\Music\.venv\Scripts\python.exe" --models "D:\Music\models"
```

## English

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

### One-click Windows setup

[Download ZIP](https://github.com/hoperkim/ace-music-studio-ui/archive/refs/heads/main.zip), extract it, then double-click **`install.bat`**. Requires Windows x64, a supported NVIDIA GPU and driver, and internet access. The installer verifies the official v0.2.1 CLI archive and executable, detects your GPU, prepares Python, downloads missing models and opens Studio. Allow space for both the models and the runtime. Use **`launch_studio.bat`** for later starts.

Run `install.bat --check` to install only the CLI and preview model storage, or `install.bat --no-launch` to install without starting the server. Set `ACEMUSIC_MODELS` before installation to reuse a custom folder. Set `ACEMUSIC_PYTHON` only for a working ACE inference environment. Local paths are saved in `bin/studio.json`. After an interruption, check available space and rerun the installer.

## Manual installation requirements

- Python **3.10+** (standard library only — no `pip install` required)
- Official **[ACE Music V1 Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash)** installed (`acemusic` / `acemusic.exe` in `PATH`, `~/.local/bin/`, or `./bin/`)

> **Note**: This repository contains only the UI wrapper. Model weights and the `acemusic` binary are **not** included and must be installed from the official repository.

## Manual quick start

The launcher starts `acemusic serve` and does not download weights. For a fresh installation, follow the [official CLI guide](https://github.com/ACE-Music/ACE-Music-V1-Flash/blob/main/docs/INSTALL.md), then run `acemusic setup` and `acemusic download` once. If the CLI is outside your PATH, use the full paths shown above.

```bash
git clone https://github.com/hoperkim/ace-music-studio-ui.git
cd ace-music-studio-ui
python ace_studio_ui.py
```

- **Windows**: Double-click `launch_studio.bat` (or pass arguments via terminal).
- **macOS / Linux**: Run `bash launch_studio.sh`.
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

The UI wrapper uses the [MIT License](LICENSE). The [official model license](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE) applies separately to the weights.
