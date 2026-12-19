# ACE Music Studio UI

[한국어](#한국어-안내) · [English](#english) · [ZIP 다운로드 / Download ZIP](https://github.com/hoperkim/ace-music-studio-ui/archive/refs/heads/main.zip)

## 한국어 안내

[ACE Music V1 Flash 0.3.0](https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/tag/v0.3.0)용 비공식 로컬 스튜디오입니다. **스타일 찾기**에서 장르, 악기, 빠르기로 78개 프리셋을 검색하고 즐겨찾기에 담을 수 있습니다. 설명을 교체하거나 뒤에 추가해도 가사는 그대로 유지됩니다.

재생하면서 악보와 피아노 롤을 따라가고 음표를 클릭해 원하는 구간으로 이동하세요. 코드, 구성음, 미니 건반을 보면서 악보 영역의 크기를 조절할 수 있습니다. 화면에서 한국어와 영어를 전환할 수 있습니다.

### 처음 설치하기

[ZIP을 다운로드](https://github.com/hoperkim/ace-music-studio-ui/archive/refs/heads/main.zip)하고 쓰기 가능한 폴더에 압축을 푼 뒤, 아래 **처음 설치** 파일을 더블클릭하세요. 설치가 끝나면 브라우저에서 [스튜디오](http://127.0.0.1:23765)가 열립니다.

| 컴퓨터 | 처음 설치 | 다음 실행 | 메모리 표시 |
| --- | --- | --- | --- |
| 애플 실리콘 Mac (M 시리즈) | `install_mac.command` | `launch_mac.command` | Mac 전체 통합 메모리 사용량 추정치 |
| Windows x64 + 지원되는 NVIDIA GPU | `install.bat` | `launch_studio.bat` | NVIDIA VRAM |

설치기는 공식 엔진의 SHA-256을 확인하고 Python 환경과 모델을 준비합니다. 최초 설치에는 인터넷 연결과 여유 공간이 필요합니다. 모델과 라이브러리 용량은 기기마다 다릅니다. 모델은 ZIP에 포함되지 않으며 [모델 라이선스](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE)가 별도로 적용됩니다.

**예열 중**에는 처음 화면이 열린 뒤에도 모델을 불러옵니다. **준비 완료**가 표시될 때까지 실행 창을 열어 두세요. 생성한 곡은 기본적으로 `outputs`에 저장됩니다. 작업이 끝나면 상단 **⏻ 종료**를 누르고 실행 창에서 종료를 확인하세요.

### 맥북에서 막혔다면

1. ** → 이 Mac에 관하여**에서 칩이 Apple M 시리즈인지 확인하세요. 맥 설치기는 MLX를 사용합니다. Intel Mac은 지원하지 않습니다.
2. ZIP을 푼 폴더를 다운로드 폴더에 그대로 두었다면 터미널에서 아래 두 줄을 실행해 설치 로그를 볼 수 있습니다. 폴더 이름이 다르면 첫 줄의 경로를 바꾸세요.

```bash
cd ~/Downloads/ace-music-studio-ui-main
bash ./install_mac.command
```

3. 설치를 이미 마쳤다면 위 폴더에서 `bash ./launch_mac.command`로 실행하세요. macOS가 파일을 차단하면 다운로드 출처와 파일 이름을 확인하고 [Apple 안내](https://support.apple.com/ko-kr/guide/mac-help/mh40616/mac)를 참고하세요.
4. 문제가 계속되면 [Issues](https://github.com/hoperkim/ace-music-studio-ui/issues)에 칩 이름, 메모리 용량, macOS 버전과 오류 마지막 10줄을 남겨 주세요. 계정명과 개인 경로는 가려 주세요.

맥 설치 흐름은 모의 환경에서 확인했습니다. 실제 Apple Silicon 장비에서의 모델 생성은 아직 검증하지 못했습니다.

### 실행할 때 엔진 업데이트

Windows와 Mac에서 위 실행 파일을 열면 GitHub에서 공식 ACE Music 최신 정식 버전을 확인합니다. 새 버전이 있으면 버전 번호와 변경 내역 일부가 표시됩니다.

- **예 / Update**를 선택하면 공식 파일의 SHA-256을 검증하고 해당 버전의 Python 환경과 필요한 모델을 준비한 뒤 바로 실행합니다. 설치 중에는 창을 열어 두세요.
- **아니요 / Later**를 선택하거나 버전 확인에 실패하면 현재 버전으로 실행합니다. 다음 실행 때 다시 확인합니다.
- 설치가 실패하면 기존 엔진을 사용합니다. 새 버전에서 호환성 문제가 생기면 종료 후 `bin/studio-update.json`의 이름을 바꾸고 다시 실행해 업데이트를 거절하면 기본 버전으로 돌아갑니다. `ACEMUSIC_SKIP_UPDATE=1`로 실행하면 확인을 건너뜁니다.

### 이전 Studio UI에 이 기능 추가하기

먼저 스튜디오를 종료하세요. Git으로 설치했다면 `git pull --ff-only`를 실행하세요. ZIP 사용자는 새 ZIP을 별도 폴더에 풀고 **그 안의 파일**을 기존 폴더로 복사하세요. 기존 폴더 전체를 교체하면 저장한 곡이 사라질 수 있습니다. 직접 수정한 파일은 먼저 백업하세요.

위 표의 **처음 설치** 파일을 다시 실행하세요. 0.3.0용 엔진을 별도 파일에 설치하고 기존 모델을 확인합니다. 직접 지정한 Python 환경은 ACE Music 0.3.0과 일치해야 합니다. 이미 0.3.0 설치를 마쳤다면 파일을 복사한 뒤 **다음 실행** 파일만 열면 됩니다. Studio UI 자체는 수동으로 교체합니다.

### Windows에서 재생이 20초 부근에 멈출 때

16GB NVIDIA GPU에서는 Studio가 **절약 · VRAM** 모드로 시작합니다. 오디오 모델을 번갈아 GPU에 올리고 언어 모델 캐시를 1GiB로 제한합니다. 기존 모델을 그대로 사용하며 결과 음원은 이전과 조금 달라질 수 있습니다. 수동으로 설정한 `ACEMUSIC_LOW_VRAM` 값은 유지합니다. 엔진 기본 설정으로 비교하려면 명령 프롬프트에서 `set ACEMUSIC_LOW_VRAM=0`을 입력한 뒤 같은 창에서 `launch_studio.bat`를 실행하세요.

### 용량 확인 및 문제 해결

압축을 푼 폴더에서 터미널 또는 PowerShell을 열고 실행합니다.

| 작업 | Mac | Windows |
| --- | --- | --- |
| 엔진만 설치하고 추가 모델 용량 확인 | `bash install_mac.command --check` | `.\install.bat --check` |
| 설치 후 자동 실행 생략 | `bash install_mac.command --no-launch` | `.\install.bat --no-launch` |
| 포트 충돌 시 다른 포트로 실행 | `bash launch_mac.command --port 23865 --backend-port 23866` | `.\launch_studio.bat --port 23865 --backend-port 23866` |

- **기존 모델**은 공식 CLI 기본 경로나 압축을 푼 폴더 안의 `models`에서 찾습니다. 별도 위치라면 설치 전에 Mac에서 `export ACEMUSIC_MODELS="/Volumes/Music/models"`, Windows에서 `$env:ACEMUSIC_MODELS="D:\Music\models"`처럼 실제 경로를 지정하고 같은 창에서 설치하세요. 다른 운영체제에서 쓰던 모델은 추가 파일이 필요할 수 있습니다.
- **설치 중단** 시 시스템 드라이브와 모델 저장 위치의 여유 공간, 네트워크를 확인한 뒤 설치기를 다시 실행하세요. 설치기는 이미 받은 모델 파일을 확인합니다.
- **Linux 및 수동 설치**는 아래 [수동 설치](#manual-installation)를 참고하세요.

![스타일 프리셋 검색과 즐겨찾기 / Style browser and favorites](docs/styles.jpg)

## English

An unofficial local companion for [ACE Music V1 Flash v0.3.0](https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/tag/v0.3.0). Browse 78 presets by genre, instrument and tempo. Save favorites locally, append or replace a prompt and undo the change without editing lyrics. Follow playback in the piano roll and score, click notes to seek, and see live chords and a miniature keyboard.

Windows Studio uses a 1 GiB KV cache and loads audio models in turn on 16 GiB NVIDIA cards to reduce stalls during streamed generation. The VRAM badge shows **Eco**. Audio may differ slightly. Set `ACEMUSIC_LOW_VRAM=0` before launch to opt out.

### Quick start

[Download the ZIP](https://github.com/hoperkim/ace-music-studio-ui/archive/refs/heads/main.zip), extract it to a writable folder and double-click the installer. It verifies the pinned official engine, prepares Python and downloads missing models before opening [Studio](http://127.0.0.1:23765). Keep the terminal open during warm-up. Use **Quit** to stop the local service. Songs are stored in `outputs` by default.

| Platform | Install or upgrade | Launch later |
| --- | --- | --- |
| Apple Silicon Mac with MLX | `install_mac.command` | `launch_mac.command` |
| Windows x64 with supported NVIDIA GPU | `install.bat` | `launch_studio.bat` |

On Mac, run `bash install_mac.command` from the extracted folder to see errors. The memory badge estimates system-wide unified memory use. Mac installer tests used a simulated environment. Real Apple Silicon inference is unverified. Intel Macs are unsupported.

On launch, the Windows and Mac launchers check GitHub for a newer stable ACE Music engine. Choose **Yes / Update** to verify the archive SHA-256, prepare the matching Python runtime and missing models, and start Studio. Choose **No / Later** to keep this version until the next launch. A failed check or install keeps the current engine. Set `ACEMUSIC_SKIP_UPDATE=1` to skip checks. To return to the base engine, quit, rename `bin/studio-update.json` and decline the next offer.

To upgrade the Studio UI itself, quit Studio and back up local edits. Pull the latest code or copy the new ZIP contents into the existing folder, preserving `outputs`, `bin` and `models`. Rerun the installer. Use `--check` to install only the CLI and preview model storage or `--no-launch` for installation only. Set `ACEMUSIC_MODELS` before installation for a custom model directory. Set `ACEMUSIC_PYTHON` only for an existing matching 0.3.0 inference environment.

### Manual installation

Follow the [official CLI guide](https://github.com/ACE-Music/ACE-Music-V1-Flash/blob/v0.3.0/docs/INSTALL.md) for your hardware. With the 0.3.0 CLI in your PATH and Python 3.10+ for the wrapper, run these commands from the extracted folder. Skip setup and download if your runtime and models are ready.

```bash
acemusic setup
acemusic download
python3 ace_studio_ui.py
```

For an existing manual Windows installation, adjust these paths in PowerShell.

```powershell
python ace_studio_ui.py --bin "D:\Music\bin\acemusic.exe" --python "D:\Music\.venv\Scripts\python.exe" --models "D:\Music\models"
```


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
