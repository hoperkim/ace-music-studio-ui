"""Opt-in stable ACE Music engine upgrades for Studio launchers."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

SLUG = "ACE-Music/ACE-Music-V1-Flash"
URL = "https://github.com/" + SLUG
WINDOWS = sys.platform == "win32"
ASSET = "acemusic-windows-amd64.zip" if WINDOWS else "acemusic-darwin-arm64.tar.gz"
EXE = "acemusic.exe" if WINDOWS else "acemusic"


def number(v):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", v):
        raise ValueError("Expected a stable release")
    return tuple(map(int, v.split(".")))


def latest():
    req = urllib.request.Request(f"https://api.github.com/repos/{SLUG}/releases/latest",
                                 headers={"User-Agent": "ACE-Studio-Launcher"})
    with urllib.request.urlopen(req, timeout=4) as response:
        return json.loads(response.read(2_000_000))


def confirm(current, info):
    tag = info["tag_name"]
    if info["draft"] or info["prerelease"] or not tag.startswith("v"):
        return False
    if number(tag[1:]) <= number(current):
        return False
    asset = next(a for a in info["assets"] if a["name"] == ASSET)
    if not re.fullmatch("sha256:[0-9a-f]{64}", asset.get("digest") or ""):
        raise ValueError("Missing official SHA-256")
    summary = " ".join("".join(c if c.isprintable() else " " for c in
                                (info.get("body") or "")[:1200]).split())[:300]
    msg = (f"ACE Music {current} → {tag[1:]}\n\n{summary}\n\n"
           "지금 업데이트 후 실행할까요? 추가 다운로드가 필요할 수 있습니다.\n"
           "아니요 또는 나중에를 누르면 기존 버전으로 실행합니다.\n"
           "Update and launch now? Additional downloads may be needed.")
    print(f"{URL}/releases/tag/{tag}", flush=True)
    if WINDOWS:
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None, msg, "ACE Music Studio", 0x10000 | 0x124) == 6
    if sys.platform == "darwin":
        script = '''on run argv
            display dialog (item 1 of argv) with title "ACE Music Studio" buttons {"나중에 / Later", "업데이트 / Update"} default button 1 cancel button 1
            return button returned of result
        end run'''
        answer = subprocess.run(["/usr/bin/osascript", "-e", script, msg],
                                capture_output=True, encoding="utf-8")
        return answer.returncode == 0 and answer.stdout.strip() == "업데이트 / Update"
    return False


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(info, folder):
    asset = next(a for a in info["assets"] if a["name"] == ASSET)
    archive = folder / "archive"
    address = f"{URL}/releases/download/{info['tag_name']}/{ASSET}"
    with urllib.request.urlopen(address, timeout=90) as response, archive.open("wb") as out:
        shutil.copyfileobj(response, out)
    if "sha256:" + digest(archive) != asset["digest"]:
        raise ValueError("Archive SHA-256 mismatch")
    engine = folder / EXE
    if WINDOWS:
        with zipfile.ZipFile(archive) as z:
            entry, = [n for n in z.namelist() if n.split("/")[-1] == EXE]
            with z.open(entry) as src, engine.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    else:
        with tarfile.open(archive, "r:gz") as tar:
            entry, = [m for m in tar if m.isfile() and m.name.split("/")[-1] == EXE]
            with tar.extractfile(entry) as src, engine.open("wb") as dst:
                shutil.copyfileobj(src, dst)
        engine.chmod(0o755)
    return engine


def install(info, state, models):
    version = info["tag_name"][1:]
    number(version)
    print(f"업데이트 중 / Installing ACE Music {version} ...", flush=True)
    env = os.environ.copy()
    for key in ("ACEMUSIC_PYTHON", "ACEMUSIC_BIN", "VIRTUAL_ENV", "CONDA_PREFIX"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(dir=state.parent) as tmp:
        folder = Path(tmp)
        staged = fetch(info, folder)
        def cli(*args, timeout=1800):
            return subprocess.check_output([staged, *args], env=env, timeout=timeout)
        if cli("--version", timeout=10).decode().split()[:2] != ["acemusic", version]:
            raise ValueError("Engine version mismatch")
        cli("serve", "--help", timeout=15)
        python = Path(json.loads(cli("setup", "--json"))["python"])
        module = "torch" if WINDOWS else "mlx.core"
        subprocess.run([python, "-I", "-c", f"import acemusic, {module}; "
                        "from importlib.metadata import version; import sys; "
                        "sys.exit(version('acemusic') != sys.argv[1])", version],
                       check=True, timeout=120, env=env)
        plan = json.loads(cli("download", "--dry-run", "--json", "--models", models))
        if plan["remaining_bytes"]:
            subprocess.run([staged, "download", "--models", models], check=True, env=env)
        sha = digest(staged)
        engine = state.parent / f"studio-{version}-{EXE}"
        staged.replace(engine)
        config = folder / "ready.json"
        config.write_text(json.dumps(dict(version=version, sha=sha, python=str(python))))
        config.replace(state)
        print(f"업데이트 완료 / Updated to {version}", flush=True)
        return engine, python


def choose(engine, python, models):
    state = engine.parent / "studio-update.json"
    current = "0.3.0"
    if state.exists():
        try:
            saved = json.loads(state.read_bytes())
            v = saved["version"]
            if number(v) > number(current):
                candidate = state.parent / f"studio-{v}-{EXE}"
                runtime = Path(saved["python"])
                if not runtime.is_file() or digest(candidate) != saved["sha"]:
                    raise ValueError("Missing runtime or invalid engine")
                engine, python, current = candidate, runtime, v
        except Exception as exc:
            print("기본 버전 사용 / Using base engine:", exc, flush=True)
    if os.getenv("ACEMUSIC_SKIP_UPDATE") != "1":
        try:
            print(f"ACE Music {current} · 업데이트 확인 중 / Checking for updates ...", flush=True)
            info = latest()
            if confirm(current, info):
                return install(info, state, models)
        except Exception as exc:
            print(f"기존 버전으로 실행 / Continuing with {current}: {exc}", flush=True)
    return engine, python
