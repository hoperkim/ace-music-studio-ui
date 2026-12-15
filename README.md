# ACE Music Studio UI

[한국어](#한국어-안내) · [English](#english)

## 한국어 안내

ACE Music V1 Flash로 만든 음악을 들으면서 악보와 피아노 롤을 함께 볼 수 있는 로컬 웹 UI입니다. 음표를 클릭하면 해당 위치부터 재생됩니다. 실시간 코드와 건반 표시, 악보 확대와 패널 크기 조절, NVIDIA GPU 메모리 확인, 출력 폴더 열기를 지원합니다. 화면 언어를 한국어로 바꾸면 계이름도 도·레·미로 표시됩니다.

> **ZIP을 받으면 모델도 자동으로 설치되나요?** 아니요. 이 저장소에는 UI와 실행 스크립트만 있습니다. 실행기는 공식 엔진을 찾아 `acemusic serve`로 시작합니다. 엔진이 없으면 오류 메시지를 표시하고 종료합니다. 처음 설치할 때는 아래 방법으로 모델을 한 번 받아 주세요.

### 처음 설치하기

1. GitHub에서 **Code → Download ZIP**을 선택하고 압축을 풉니다. UI 실행에는 Python 3.10 이상이 필요합니다.
2. [공식 CLI 설치 안내](https://github.com/ACE-Music/ACE-Music-V1-Flash/blob/main/docs/INSTALL.md)를 따라 운영체제에 맞는 `acemusic` 명령줄 도구를 설치합니다. 이 UI는 공식 엔진 v0.2.x용입니다.
3. 압축을 푼 폴더에서 터미널을 열고 아래 명령을 차례로 실행합니다. 첫 번째 명령은 음악 생성 환경을 준비하고 두 번째 명령은 컴퓨터에 맞는 모델을 받습니다. 다운로드에는 인터넷 연결이 필요하며 용량은 모델 구성에 따라 달라집니다.

**Windows PowerShell** (공식 CLI 기본 설치 경로)

```powershell
& "$HOME\.local\bin\acemusic.exe" setup
& "$HOME\.local\bin\acemusic.exe" download
.\launch_studio.bat
```

**macOS / Linux**

```bash
~/.local/bin/acemusic setup
~/.local/bin/acemusic download
bash launch_studio.sh
```

설치가 끝나면 다음부터는 Windows에서 `launch_studio.bat`을 더블클릭하거나 macOS / Linux에서 `bash launch_studio.sh`만 실행하세요. 브라우저가 열리지 않으면 [스튜디오 열기](http://127.0.0.1:23765)를 클릭하세요. 생성한 곡은 기본적으로 UI 폴더의 `outputs`에 저장됩니다.

### 이미 모델이 있다면

공식 CLI의 기본 경로에 설치했다면 다운로드를 건너뛰고 실행하세요. 다른 폴더에 설치했다면 아래 예시에서 실제 경로로 바꾸세요. `--models`에는 `lm-int8`, `dit`, `decoder` 등이 들어 있는 상위 폴더를 지정합니다. 별도 Python 환경을 쓰지 않는다면 `--python` 옵션은 생략하세요.

```powershell
.\launch_studio.bat --bin "D:\Music\bin\acemusic.exe" --python "D:\Music\.venv\Scripts\python.exe" --models "D:\Music\models"
```

기존 ACE Music 화면만 보이면 기본 포트(23765)를 사용 중인 공식 서비스를 먼저 종료한 뒤 실행하세요. 스튜디오 상단의 **⏻ 종료** 버튼으로 UI와 함께 실행한 엔진을 종료할 수 있습니다.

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

## Requirements

- Python **3.10+** (standard library only — no `pip install` required)
- Official **[ACE Music V1 Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash)** installed (`acemusic` / `acemusic.exe` in `PATH`, `~/.local/bin/`, or `./bin/`)

> **Note**: This repository contains only the UI wrapper. Model weights and the `acemusic` binary are **not** included and must be installed from the official repository.

## Quick Start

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

MIT License — see [LICENSE](LICENSE).
