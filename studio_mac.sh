#!/bin/bash
# Compatible with the Bash 3.2 shipped with macOS. Run via the .command files.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUTF8=1
version=0.3.0
engine="$PWD/bin/acemusic-darwin-$version"
state="$PWD/bin/mac-$version.paths"
archive_sha=42950ee77f0559b39fddb3cfdf6944b9f76d157feb6385b30df16e827d1678cb
engine_sha=18b6667d4f335697accb6889ff2e6c06211327a00d55f2626186c84af03d9d7a
mode=$1
shift

fail() { printf '\n[오류 / Error] %s\n' "$*" >&2; exit 1; }
verify() {
    local hash
    hash=$(shasum -a 256 "$1" | awk '{print $1}')
    [[ "$hash" == "$2" ]] || fail "SHA-256 mismatch: $1"
}
field() { plutil -extract "$1" raw -o - -; }
cleanup() {
    if [[ -n "${stage:-}" && "$stage" == "$PWD"/bin/.mac.* ]]; then
        rm -f "$stage/engine.tgz" "$stage/engine" "$stage/paths"
        rmdir "$stage" || true
    fi
}
trap cleanup EXIT
trap 'echo "설치 또는 실행 실패. 위 오류와 README를 확인하세요. / Check the error above and README." >&2' ERR
[[ "$(uname -s)" == Darwin ]] || fail 'macOS 전용입니다. / Requires macOS.'
if [[ "$(uname -m)" != arm64 ]]; then
    if [[ "$(sysctl -n sysctl.proc_translated 2>/dev/null || true)" == 1 ]]; then
        exec /usr/bin/arch -arm64 /bin/bash "$0" "$mode" "$@"
    fi
    fail 'Apple Silicon (M 시리즈) Mac이 필요합니다. / Intel Macs are unsupported.'
fi

if [[ "$mode" == install ]]; then
    printf '[1/4] 공식 엔진 확인 / Checking ACE Music %s\n' "$version"
    mkdir -p bin
    stage=$(mktemp -d "$PWD/bin/.mac.XXXXXXXX")
    if [[ ! -f "$engine" ]]; then
        curl -fL --retry 3 --connect-timeout 25 -o "$stage/engine.tgz" \
            "https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/download/v$version/acemusic-darwin-arm64.tar.gz"
        verify "$stage/engine.tgz" "$archive_sha"
        tar -xOf "$stage/engine.tgz" acemusic > "$stage/engine"
        verify "$stage/engine" "$engine_sha"
        chmod 755 "$stage/engine"
        mv "$stage/engine" "$engine"
    fi
    verify "$engine" "$engine_sha"
    "$engine" --version
    echo '[2/4] Mac 및 모델 용량 확인 / Checking hardware and storage'
    "$engine" hardware
    folder=${ACEMUSIC_MODELS:-}
    if [[ -z "$folder" && -f "$state" ]]; then folder=$(sed -n '2p' "$state"); fi
    if [[ -z "$folder" && -d models ]]; then folder="$PWD/models"; fi
    if [[ -n "$folder" ]]; then
        plan=$("$engine" download --dry-run --json --models "$folder")
    else
        plan=$("$engine" download --dry-run --json)
    fi
    folder=$(printf '%s' "$plan" | field models)
    remaining=$(printf '%s' "$plan" | field remaining_bytes)
    [[ -n "$folder" && "$remaining" =~ ^[0-9]+$ ]] || fail 'Invalid model download plan.'
    [[ "$folder" == /* ]] || folder="$PWD/$folder"
    printf '모델 위치 / Models: %s\n' "$folder"
    awk -v n="$remaining" 'BEGIN {printf "추가 다운로드 / Download: %.2f GiB\n", n/1073741824}'
    parent=$folder
    while [[ ! -d "$parent" ]]; do parent=$(dirname "$parent"); done
    free_kb=$(df -Pk "$parent" | awk 'END {print $4}')
    [[ "$free_kb" =~ ^[0-9]+$ ]] && (( free_kb * 1024 >= remaining )) || fail '모델 저장 공간이 부족합니다. / Insufficient disk space.'
    if [[ "${1:-}" == --check ]]; then exit 0; fi
    echo '[3/4] Python 및 MLX 준비 / Preparing Python and MLX'
    py=${ACEMUSIC_PYTHON:-}
    if [[ -z "$py" ]]; then py=$("$engine" setup --json | field python); fi
    [[ -x "$py" ]] || fail 'Python 실행 경로를 확인하세요. / Check ACEMUSIC_PYTHON.'
    "$py" -I -c 'import sys, platform, acemusic, mlx.core; from importlib.metadata import version; sys.exit(0 if platform.machine()=="arm64" and version("acemusic")==sys.argv[1] else "Expected native arm64 ACE Music "+sys.argv[1])' "$version"
    echo '[4/4] 모델 준비 / Preparing models'
    if (( remaining > 0 )); then
        "$engine" download --models "$folder"
    else
        echo '기존 모델을 사용합니다. / Reusing existing models.'
    fi
    printf '%s\n%s\n' "$py" "$folder" > "$stage/paths"
    mv "$stage/paths" "$state"
    cleanup
    stage=''
    echo '설치 완료 / Ready. Next time open launch_mac.command.'
    if [[ "${1:-}" == --no-launch ]]; then exit 0; fi
fi

[[ -f "$state" && -x "$engine" ]] || fail '먼저 install_mac.command를 실행하세요. / Run install_mac.command first.'
verify "$engine" "$engine_sha"
py=$(sed -n '1p' "$state")
folder=$(sed -n '2p' "$state")
[[ -x "$py" && -d "${ACEMUSIC_MODELS:-$folder}" ]] || fail '설치 경로가 변경되었습니다. / Run install_mac.command again.'
export STUDIO_MANAGED=1 ACEMUSIC_BIN="$engine" ACEMUSIC_MODELS="${ACEMUSIC_MODELS:-$folder}" ACEMUSIC_PYTHON="$py"
exec "$py" -B "$PWD/ace_studio_ui.py" "$@"
