"""
ACE Music Studio UI — Companion UI Wrapper for ACE Music V1 Flash

Runs the official `acemusic` service as a managed child process and serves a
lightweight local reverse-proxy with quality-of-life studio enhancements:
  - Top-bar Quit & VRAM Release button (cleanly stops backend & GPU workers)
  - Live NVIDIA GPU VRAM monitor badge
  - One-click Open Outputs Folder button
  - 60fps Main-Playback sync for Piano Roll & Sheet Music (Staff)
  - Zoomed Piano Roll follow-playhead flow + active note glow
  - Logic Pro-style live Chord LCD + Synthesia-style live horizontal mini-keyboard
  - Resizable right-hand score panel & score viewport
  - Automatic English / Korean UI localization (zero external Python dependencies)
"""

from __future__ import annotations

import argparse
import http.client
import socket
import re
import http.server
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}

IS_WINDOWS = platform.system() == "Windows"

# Runtime configuration populated in main()
CFG: dict[str, object] = {
    "base_dir": Path(__file__).resolve().parent,
    "bin_exe": None,
    "venv_python": None,
    "models_dir": None,
    "outputs_dir": None,
    "hf_cache_dir": None,
    "proxy_host": "127.0.0.1",
    "proxy_port": 23765,
    "backend_host": "127.0.0.1",
    "backend_port": 23766,
}

_backend_proc: subprocess.Popen | None = None
_http_server: http.server.ThreadingHTTPServer | None = None
_shutdown_lock = threading.Lock()
_shutting_down = False
_backend_logs: list[str] = []
_logs_lock = threading.Lock()


def _log(msg: str) -> None:
    line = f"[ACE Studio] {msg}"
    print(line, flush=True)
    with _logs_lock:
        _backend_logs.append(line)
        if len(_backend_logs) > 200:
            del _backend_logs[: len(_backend_logs) - 200]


def _pipe_reader(stream) -> None:
    try:
        for raw in iter(stream.readline, ""):
            if not raw:
                break
            text = raw.rstrip("\r\n")
            print(text, flush=True)
            with _logs_lock:
                _backend_logs.append(text)
                if len(_backend_logs) > 200:
                    del _backend_logs[: len(_backend_logs) - 200]
    except Exception:
        pass


def _find_acemusic_binary(base_dir: Path, explicit: str | None) -> Path | None:
    exe_name = "acemusic.exe" if IS_WINDOWS else "acemusic"
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_bin = os.environ.get("ACEMUSIC_BIN")
    if env_bin:
        candidates.append(Path(env_bin).expanduser())
    candidates.extend(
        [
            base_dir / "bin" / exe_name,
            base_dir / exe_name,
            Path.home() / ".local" / "bin" / exe_name,
        ]
    )
    for c in candidates:
        if c.is_file():
            return c.resolve()
    found = shutil.which("acemusic")
    return Path(found).resolve() if found else None


def _find_venv_python(base_dir: Path, explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser()
        return p.absolute() if p.is_file() else None
    env_py = os.environ.get("ACEMUSIC_PYTHON")
    if env_py:
        p = Path(env_py).expanduser()
        if p.is_file():
            return p.absolute()
    rel = Path(".venv/Scripts/python.exe") if IS_WINDOWS else Path(".venv/bin/python")
    local_py = base_dir / rel
    return local_py.absolute() if local_py.is_file() else None


def _open_folder(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if IS_WINDOWS:
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def tune_windows_gpu(cmd, env, stats):
    """Leave room for the second streaming decode on Windows 16 GiB cards."""
    if not IS_WINDOWS or "ACEMUSIC_LOW_VRAM" in env:
        return
    if not stats.get("ok") or not 15 * 1024 <= stats["total_mb"] <= 17 * 1024:
        return
    env["ACEMUSIC_LOW_VRAM"] = "1"
    cmd.extend(["--kv-cache-memory-bytes", str(1024**3)])


def start_backend() -> subprocess.Popen:
    global _backend_proc
    base_dir: Path = CFG["base_dir"]  # type: ignore[assignment]
    bin_exe: Path = CFG["bin_exe"]  # type: ignore[assignment]
    venv_python: Path | None = CFG["venv_python"]  # type: ignore[assignment]
    models_dir: Path | None = CFG["models_dir"]  # type: ignore[assignment]
    outputs_dir: Path = CFG["outputs_dir"]  # type: ignore[assignment]
    hf_cache_dir: Path | None = CFG["hf_cache_dir"]  # type: ignore[assignment]
    backend_port: int = CFG["backend_port"]  # type: ignore[assignment]

    outputs_dir.mkdir(parents=True, exist_ok=True)
    if models_dir is not None:
        models_dir.mkdir(parents=True, exist_ok=True)
    if hf_cache_dir is not None:
        hf_cache_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if venv_python is not None:
        env["ACEMUSIC_PYTHON"] = str(venv_python)
    if hf_cache_dir is not None:
        env["HF_HOME"] = str(hf_cache_dir)

    cmd = [str(bin_exe), "serve", "--port", str(backend_port), "--out", str(outputs_dir)]
    if models_dir is not None:
        cmd.extend(["--models", str(models_dir)])

    if IS_WINDOWS:
        tune_windows_gpu(cmd, env, get_gpu_stats())
    CFG["low_vram"] = env.get("ACEMUSIC_LOW_VRAM") == "1"
    if CFG["low_vram"]:
        _log("VRAM saving mode enabled. Audio models will share GPU memory in turns.")
    _log(f"Starting backend: {' '.join(cmd)}")
    popen_kwargs: dict[str, object] = {
        "cwd": str(base_dir),
        "env": env,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if IS_WINDOWS:
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        popen_kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **popen_kwargs)  # type: ignore[arg-type]
    _backend_proc = proc
    threading.Thread(target=_pipe_reader, args=(proc.stdout,), daemon=True).start()
    return proc


def stop_backend() -> None:
    global _backend_proc
    proc = _backend_proc
    if proc is None or proc.poll() is not None:
        return
    backend_host: str = CFG["backend_host"]  # type: ignore[assignment]
    backend_port: int = CFG["backend_port"]  # type: ignore[assignment]

    # 1. Ask acemusic gracefully via HTTP API so it saves state & releases GPU workers
    try:
        conn = http.client.HTTPConnection(backend_host, backend_port, timeout=3)
        conn.request(
            "POST",
            "/api/shutdown",
            body=b"{}",
            headers={
                "Host": f"{backend_host}:{backend_port}",
                "Origin": f"http://{backend_host}:{backend_port}",
                "Content-Type": "application/json",
            },
        )
        conn.getresponse().read()
        conn.close()
        _log("Sent graceful /api/shutdown to acemusic backend.")
    except Exception:
        pass

    # 2. Wait for process exit, then terminate process tree if still alive
    if proc is not None and proc.poll() is None:
        try:
            proc.wait(timeout=100)
            _log("Backend exited cleanly.")
        except subprocess.TimeoutExpired:
            _log("Backend did not exit in 100s; terminating process tree...")
            if IS_WINDOWS:
                try:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=10,
                    )
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            else:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                    proc.wait(timeout=4)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
    _backend_proc = None


def trigger_full_shutdown() -> None:
    global _shutting_down
    with _shutdown_lock:
        if _shutting_down:
            return
        _shutting_down = True

    def _worker() -> None:
        time.sleep(0.25)
        _log("Shutdown requested from Studio UI. Releasing model memory...")
        stop_backend()
        if _http_server is not None:
            try:
                _http_server.shutdown()
            except Exception:
                pass
        _log("ACE Music Studio stopped completely.")
        os._exit(0)

    threading.Thread(target=_worker, daemon=True).start()


def mac_memory_stats(total_bytes: int, vm: str) -> dict:
    # Estimate system-wide occupied pages. This is not per-process GPU allocation.
    page_size = int(re.search(r"page size of (\d+) bytes", vm).group(1))
    pages = {key: int(n) for key, n in re.findall(r"^Pages (free|inactive|speculative):\s+(\d+)", vm, re.M)}
    if len(pages) != 3 or total_bytes <= 0:
        raise ValueError("Incomplete vm_stat data")
    used = max(0, total_bytes - page_size * sum(pages.values()))
    return {"ok": True, "kind": "unified", "used_mb": used / 2**20, "total_mb": total_bytes / 2**20}


def get_gpu_stats() -> dict:
    try:
        if sys.platform == "darwin":
            total = subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"], timeout=2)
            vm = subprocess.check_output(["/usr/bin/vm_stat"], text=True, timeout=2)
            return mac_memory_stats(int(total), vm)
        kwargs: dict[str, object] = {"text": True, "timeout": 2, "stderr": subprocess.DEVNULL}
        if IS_WINDOWS:
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            **kwargs,  # type: ignore[arg-type]
        ).strip()
        if out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if len(parts) >= 4:
                return {
                    "ok": True,
                    "name": parts[0],
                    "used_mb": int(float(parts[1])),
                    "total_mb": int(float(parts[2])),
                    "util": int(float(parts[3])),
                }
    except Exception:
        pass
    return {"ok": False}


LOADING_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>ACE Music Studio — Starting...</title>
  <style>
    :root { color-scheme: dark; }
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; display: grid; place-items: center;
      background: #0d0f14; color: #e8ecf4;
      font-family: "Pretendard", "Segoe UI", system-ui, sans-serif;
    }
    .card {
      width: min(560px, 92vw); padding: 28px 30px; border-radius: 18px;
      background: #151923; border: 1px solid #262d3d;
      box-shadow: 0 20px 60px rgba(0,0,0,0.45);
    }
    .top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    h1 { margin: 0; font-size: 20px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
    .dot {
      width: 10px; height: 10px; border-radius: 50%; background: #f59e0b;
      box-shadow: 0 0 12px #f59e0b; animation: pulse 1.2s infinite;
    }
    @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }
    p { margin: 12px 0 16px; color: #9aa4b8; font-size: 14px; line-height: 1.55; }
    pre {
      margin: 0; padding: 12px 14px; border-radius: 10px; background: #0c0e13;
      border: 1px solid #1f2533; color: #9fb0cc; font-size: 12px; line-height: 1.45;
      max-height: 220px; overflow: auto; white-space: pre-wrap; word-break: break-all;
    }
    .btn-stop {
      border: 1px solid rgba(239,68,68,0.45); background: rgba(239,68,68,0.16);
      color: #fca5a5; padding: 7px 14px; border-radius: 10px; cursor: pointer;
      font-size: 13px; font-weight: 600;
    }
    .btn-stop:hover { background: rgba(239,68,68,0.28); color: #fff; }
  </style>
</head>
<body>
  <div class="card">
    <div class="top">
      <h1 id="title"><span class="dot"></span>ACE Music V1 Flash Starting...</h1>
      <button class="btn-stop" id="btn-stop">⏻ Quit</button>
    </div>
    <p id="desc">Preparing the local music generation engine. This page will open automatically once ready.</p>
    <pre id="logs">Waiting for backend...</pre>
  </div>
  <script>
    const isKo = (navigator.language || "").toLowerCase().startsWith("ko") || new URLSearchParams(location.search).get("lang") === "ko";
    if (isKo) {
      document.getElementById("title").innerHTML = '<span class="dot"></span>ACE Music V1 Flash 시작 중...';
      document.getElementById("desc").textContent = "로컬 음악 생성 엔진을 준비하고 있습니다. 준비가 완료되면 자동으로 스튜디오 화면으로 전환됩니다.";
      document.getElementById("btn-stop").textContent = "⏻ 종료";
    }
    const logsEl = document.getElementById("logs");
    document.getElementById("btn-stop").addEventListener("click", async () => {
      const msg = isKo ? "ACE Music 서비스를 종료할까요?" : "Stop the ACE Music service?";
      if (!confirm(msg)) return;
      try {
        const r = await fetch("/_studio/shutdown", {method: "POST"});
        if (!r.ok) throw Error();
        document.getElementById("btn-stop").disabled = true;
        document.getElementById("desc").textContent = isKo
          ? "종료 요청을 보냈습니다. 실행 창에서 종료를 확인하세요."
          : "Shutdown requested. Check the terminal for completion.";
      } catch (e) {
        logsEl.textContent = isKo ? "종료 요청 실패. 실행 창을 확인하세요." : "Shutdown failed. Check the terminal.";
      }
    });
    async function poll() {
      try {
        const r = await fetch("/_studio/status");
        const d = await r.json();
        if (d.logs && d.logs.length) {
          logsEl.textContent = d.logs.slice(-18).join("\\n");
          logsEl.scrollTop = logsEl.scrollHeight;
        }
        if (d.backend_up && !document.getElementById("btn-stop").disabled) {
          location.replace(isKo ? "/?lang=ko" : "/");
          return;
        }
      } catch (e) {}
      setTimeout(poll, 900);
    }
    poll();
  </script>
</body>
</html>
"""

ENHANCE_JS = r"""
(() => {
  if (window.__ACE_STUDIO_ENHANCED__) return;
  window.__ACE_STUDIO_ENHANCED__ = true;

  function detectKo() {
    const sel = document.getElementById("language");
    if (sel && sel.value) return sel.value.toLowerCase().startsWith("ko");
    const q = new URLSearchParams(location.search).get("lang");
    if (q) return q.toLowerCase().startsWith("ko");
    const saved = localStorage.getItem("acemusic.lang");
    if (saved) return saved.toLowerCase().startsWith("ko");
    return (navigator.language || "").toLowerCase().startsWith("ko");
  }

  const STR = {
    ko: {
      outputs: "📁 출력 폴더",
      outputsTip: "생성된 음악 출력 폴더 열기",
      quit: "⏻ 종료",
      quitTip: "ACE Music 서비스 종료 및 모델 메모리 해제",
      quitConfirm: "ACE Music V1 Flash 서비스를 종료하고 모델 메모리를 해제할까요?",
      stoppingTitle: "서비스 종료 중...",
      stoppingDesc: "모델 프로세스를 정리하고 모델 메모리를 해제하고 있습니다...",
      stoppedTitle: "종료 완료",
      stoppedDesc: "ACE Music V1 Flash 서비스가 안전하게 종료되고 GPU VRAM이 해제되었습니다.<br>이 브라우저 탭을 닫으셔도 됩니다.",
      presetLabel: "빠른 프리셋:",
      barPrefix: "마디",
      waitPlay: "재생하면 실시간 코드·계명이 표시됩니다",
      noScore: '악보 없음 ("악보 + 오디오"로 생성)',
      rest: "쉼표 / 간주",
      notesCount: (n) => `${n}음`,
      syncOn: "🔗 연동",
      syncOff: "🔗 꺼짐",
      syncTip: "하단 메인 재생 버튼과 피아노 롤·오선보를 실시간 동기화",
      zoomOn: "🔍 줌",
      zoomOff: "🔍 전체",
      zoomTip: "파란 지시선을 따라 피아노 롤 화면이 자동으로 흐릅니다 (끄면 전체 보기)",
      resizeTip: "좌우로 드래그해 악보 패널 폭 조절 (더블클릭 시 초기화)",
      vramTip: "NVIDIA GPU VRAM 사용량",
      chordTip: "현재 연주 중인 코드(화음) / 음정",
    },
    en: {
      outputs: "📁 Outputs",
      outputsTip: "Open generated songs folder",
      quit: "⏻ Quit",
      quitTip: "Stop ACE Music service and release model memory",
      quitConfirm: "Stop ACE Music V1 Flash and release model memory?",
      stoppingTitle: "Stopping service...",
      stoppingDesc: "Shutting down model workers and releasing model memory...",
      stoppedTitle: "Stopped",
      stoppedDesc: "ACE Music V1 Flash stopped cleanly and GPU VRAM has been released.<br>You may close this tab.",
      presetLabel: "Quick Presets:",
      barPrefix: "Bar",
      waitPlay: "Play a song to see live chords & notes",
      noScore: 'No score (generate with "Score + audio")',
      rest: "Rest / Break",
      notesCount: (n) => `${n}n`,
      syncOn: "🔗 Sync",
      syncOff: "🔗 Off",
      syncTip: "Sync Piano Roll & Staff with main audio playback",
      zoomOn: "🔍 Zoom",
      zoomOff: "🔍 Full",
      zoomTip: "Follow the blue playhead in a zoomed window (off = full overview)",
      resizeTip: "Drag to resize the score panel (double-click to reset)",
      vramTip: "NVIDIA GPU VRAM usage",
      chordTip: "Live detected chord / pitch",
    },
  };

  const L = () => (detectKo() ? STR.ko : STR.en);

  const style = document.createElement("style");
  style.textContent = `
    .ace-studio-group {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      margin-left: 4px;
    }
    .ace-studio-vram {
      font-size: 12px;
      font-variant-numeric: tabular-nums;
      padding: 4px 9px;
      border-radius: 999px;
      background: rgba(255,255,255,0.06);
      border: 1px solid rgba(255,255,255,0.12);
      color: #b7c3d9;
      white-space: nowrap;
      user-select: none;
    }
    .ace-studio-btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 30px;
      padding: 0 11px;
      border-radius: 8px;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.15s, border-color 0.15s, transform 0.1s;
      white-space: nowrap;
    }
    .ace-studio-btn:active { transform: translateY(1px); }
    .ace-studio-folder {
      background: rgba(255,255,255,0.07);
      border: 1px solid rgba(255,255,255,0.15);
      color: #dbe3f2;
    }
    .ace-studio-folder:hover {
      background: rgba(255,255,255,0.14);
      color: #fff;
    }
    .ace-studio-quit {
      background: rgba(239,68,68,0.18);
      border: 1px solid rgba(239,68,68,0.55);
      color: #fecaca;
    }
    .ace-studio-quit:hover {
      background: #dc2626;
      border-color: #ef4444;
      color: #fff;
    }
    .ace-preset-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin: 6px 0 10px;
      align-items: center;
    }
    .ace-preset-label {
      font-size: 11.5px;
      color: #8f9bb3;
      margin-right: 2px;
      font-weight: 600;
    }
    .ace-preset-chip {
      font-size: 11.5px;
      padding: 4px 9px;
      border-radius: 999px;
      background: rgba(137,173,255,0.10);
      border: 1px solid rgba(137,173,255,0.25);
      color: #c7d8ff;
      cursor: pointer;
      transition: background 0.15s, border-color 0.15s;
    }
    .ace-preset-chip:hover {
      background: rgba(137,173,255,0.22);
      border-color: rgba(137,173,255,0.55);
      color: #fff;
    }
    .ace-shutdown-overlay {
      position: fixed;
      inset: 0;
      z-index: 99999;
      background: rgba(10,12,17,0.92);
      backdrop-filter: blur(8px);
      display: grid;
      place-items: center;
      font-family: "Pretendard", "Segoe UI", system-ui, sans-serif;
    }
    .ace-shutdown-card {
      width: min(440px, 90vw);
      padding: 28px;
      border-radius: 18px;
      background: #161b26;
      border: 1px solid #2b3347;
      text-align: center;
      color: #e8ecf4;
      box-shadow: 0 24px 64px rgba(0,0,0,0.55);
    }
    .ace-shutdown-card h2 { margin: 0 0 10px; font-size: 20px; }
    .ace-shutdown-card p { margin: 0; color: #9ba6bc; font-size: 14px; line-height: 1.6; }

    /* Live Score Follow HUD, Chord LCD, Synthesia Mini-Keyboard & Resizable Stage */
    .ace-score-sync-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: nowrap;
      gap: 8px;
      height: 38px;
      margin: 0 0 8px;
      padding: 0 10px;
      border-radius: 10px;
      background: rgba(15, 23, 42, 0.9);
      border: 1px solid rgba(56, 189, 248, 0.28);
      font-size: 12.5px;
      color: #dbeafe;
      overflow: hidden;
    }
    .ace-score-live-wrap {
      display: flex;
      align-items: center;
      gap: 7px;
      flex: 1 1 auto;
      min-width: 0;
      overflow: hidden;
      white-space: nowrap;
    }
    .ace-chord-lcd {
      flex-shrink: 0;
      min-width: 56px;
      padding: 2px 9px;
      border-radius: 7px;
      background: linear-gradient(135deg, rgba(37,99,235,0.45), rgba(14,165,233,0.35));
      border: 1px solid rgba(56, 189, 248, 0.65);
      color: #ffffff;
      font-weight: 800;
      font-size: 13px;
      text-align: center;
      letter-spacing: 0.02em;
      font-variant-numeric: tabular-nums;
    }
    .ace-chord-lcd.rest {
      background: rgba(255,255,255,0.05);
      border-color: rgba(255,255,255,0.12);
      color: #64748b;
      font-weight: 600;
    }
    .ace-solfege-text {
      flex: 1 1 auto;
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      color: #bae6fd;
      font-size: 12px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .ace-solfege-text.rest {
      color: #7c8aa5;
      font-weight: 400;
    }
    .ace-bar-badge {
      flex-shrink: 0;
      padding: 2px 7px;
      border-radius: 6px;
      background: rgba(255,255,255,0.08);
      color: #93c5fd;
      font-size: 11.5px;
      font-weight: 600;
      min-width: 52px;
      text-align: center;
      font-variant-numeric: tabular-nums;
    }
    .ace-sync-controls {
      display: inline-flex;
      align-items: center;
      flex-shrink: 0;
      gap: 5px;
    }
    .ace-sync-toggle {
      padding: 3px 9px;
      border-radius: 7px;
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      border: 1px solid rgba(255,255,255,0.16);
      background: rgba(255,255,255,0.06);
      color: #94a3b8;
    }
    .ace-sync-toggle.active {
      background: rgba(37, 99, 235, 0.28);
      border-color: rgba(56, 189, 248, 0.65);
      color: #e0f2fe;
    }
    .ace-mini-kbd-wrap {
      margin: 6px 0 8px;
      border-radius: 8px;
      overflow: hidden;
      border: 1px solid rgba(56, 189, 248, 0.25);
      background: #070a10;
      height: 48px;
      position: relative;
    }
    #ace-mini-kbd {
      display: block;
      width: 100%;
      height: 100%;
    }
    #score-panel .score-area {
      resize: vertical;
      min-height: 220px;
      max-height: 75vh;
    }
    .stage {
      position: relative;
    }
    .ace-stage-resizer {
      position: absolute;
      left: 0;
      top: 0;
      bottom: 0;
      width: 8px;
      cursor: col-resize;
      z-index: 40;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: background 0.15s;
    }
    .ace-stage-resizer::after {
      content: "";
      width: 3px;
      height: 44px;
      border-radius: 99px;
      background: rgba(148, 163, 184, 0.28);
      transition: background 0.15s, height 0.15s;
    }
    .ace-stage-resizer:hover::after,
    .ace-stage-resizer.dragging::after {
      background: #38bdf8;
      height: 72px;
    }
    body.ace-resizing-col {
      cursor: col-resize !important;
      user-select: none !important;
    }
    .sheet-cursor {
      stroke: #2563eb !important;
      stroke-width: 3 !important;
      filter: drop-shadow(0 0 3px rgba(56, 189, 248, 0.85));
    }
    #sheet-view .ace-active-note,
    #sheet-view .ace-active-note path,
    #sheet-view .ace-active-note ellipse,
    #sheet-view .ace-active-note circle {
      fill: #2563eb !important;
      stroke: #2563eb !important;
    }
  `;
  document.head.appendChild(style);

  const PRESETS = [
    {
      ko: "다큐 BGM (인스트)",
      en: "Documentary BGM",
      caption: "Warm cinematic documentary underscore, intimate felt piano, subtle cello legato, soft analog tape texture, reflective and intelligent mood, 84 BPM, instrumental",
      lyrics: ""
    },
    {
      ko: "얼터너티브 록",
      en: "Alt Rock",
      caption: "Modern alternative rock balancing emotional depth with forward motion, clean arpeggiated verses shifting to wide distorted choruses, tight drums, warm bass, clear expressive lead vocal, 122 BPM",
      lyrics: ""
    },
    {
      ko: "Lo-Fi 칠",
      en: "Lo-Fi Study",
      caption: "Cozy late-night lo-fi jazzhop study beat, dusty Rhodes electric piano chords, mellow boom-bap drums, soft vinyl crackle, warm upright bass, 78 BPM, instrumental",
      lyrics: ""
    },
    {
      ko: "시티팝",
      en: "City Pop",
      caption: "1980s city pop, funky slap bass, glossy analog FM electric piano, shimmering chorus rhythm guitar, crisp gated snare groove, nostalgic midnight highway vibe, 114 BPM",
      lyrics: ""
    },
    {
      ko: "재즈 피아노 트리오",
      en: "Jazz Piano Trio",
      caption: "Intimate acoustic jazz piano trio in a small club, warm upright double bass walking line, brushed snare drums, tasteful piano improvisation, 108 BPM, instrumental",
      lyrics: ""
    },
    {
      ko: "신스웨이브",
      en: "Synthwave",
      caption: "Retro futuristic synthwave, driving arpeggiated analog bassline, punchy gated reverb drums, soaring lead synth melody, neon midnight atmosphere, 118 BPM, instrumental",
      lyrics: ""
    }
  ];

  function showShutdownScreen(title, msg) {
    let overlay = document.getElementById("ace-shutdown-overlay");
    if (!overlay) {
      overlay = document.createElement("div");
      overlay.id = "ace-shutdown-overlay";
      overlay.className = "ace-shutdown-overlay";
      document.body.appendChild(overlay);
    }
    overlay.innerHTML = `<div class="ace-shutdown-card"><h2>${title}</h2><p>${msg}</p></div>`;
  }

  async function handleShutdown() {
    const s = L();
    if (!confirm(s.quitConfirm)) return;
    showShutdownScreen(s.stoppingTitle, s.stoppingDesc);
    try {
      const r=await fetch('/_studio/shutdown',{method:'POST'});
      if(!r.ok)throw Error();
      for(let i=0;i<145;i++){
        await new Promise(resolve=>setTimeout(resolve,850));
        try {await fetch('/_studio/status',{cache:'no-store',signal:AbortSignal.timeout(4500)})}
        catch(e){if(e.name==='TimeoutError')continue;
          showShutdownScreen(s.stoppedTitle,detectKo()?'스튜디오 연결이 종료되었습니다. 탭을 닫아도 됩니다.':'Studio disconnected. You can close this tab.');return}
      }
    }catch(e){}
    showShutdownScreen('ACE Music',detectKo()?'종료 상태를 확인할 수 없습니다. 실행 창을 확인하세요.':'Check the service window for shutdown status.');
  }

  let topRefs = null;
  function mountTopControls() {
    const topRight = document.querySelector("header.top .top-right");
    if (!topRight || document.getElementById("ace-studio-group")) return;

    const s = L();
    const group = document.createElement("div");
    group.id = "ace-studio-group";
    group.className = "ace-studio-group";

    const vramPill = document.createElement("span");
    vramPill.id = "ace-studio-vram";
    vramPill.className = "ace-studio-vram";
    vramPill.textContent = "VRAM —";
    vramPill.title = s.vramTip;
    vramPill.hidden = true;

    const folderBtn = document.createElement("button");
    folderBtn.type = "button";
    folderBtn.className = "ace-studio-btn ace-studio-folder";
    folderBtn.textContent = s.outputs;
    folderBtn.title = s.outputsTip;
    folderBtn.addEventListener("click", () => {
      fetch("/_studio/open-outputs", { method: "POST" }).catch(() => {});
    });

    const quitBtn = document.createElement("button");
    quitBtn.type = "button";
    quitBtn.id = "ace-studio-quit";
    quitBtn.className = "ace-studio-btn ace-studio-quit";
    quitBtn.textContent = s.quit;
    quitBtn.title = s.quitTip;
    quitBtn.addEventListener("click", handleShutdown);

    group.appendChild(vramPill);
    group.appendChild(folderBtn);
    group.appendChild(quitBtn);
    topRight.appendChild(group);
    fetch("/_studio/status").then(r=>r.json()).then(d=>{
      if(d.version) document.title = "ACE Music " + d.version + " | Studio";
    }).catch(()=>{});
    topRefs = { vramPill, folderBtn, quitBtn };

    async function refreshGpu() {
      try {
        const res = await fetch("/_studio/gpu");
        if (!res.ok) return;
        const d = await res.json();
        if (d.ok) {
          vramPill.hidden = false;
          const usedGb = (d.used_mb / 1024).toFixed(1);
          const totalGb = (d.total_mb / 1024).toFixed(1);
          if (d.kind === "unified") {
            vramPill.textContent = `${detectKo() ? "통합 메모리" : "Unified"} ${usedGb}/${totalGb} GiB`;
            vramPill.title = detectKo() ? "Mac 전체 메모리 사용량 추정치" : "Estimated system-wide memory use";
            return;
          }
          const mode = d.low_vram ? (detectKo() ? "절약 · " : "Eco · ") : "";
          vramPill.textContent = `${mode}VRAM ${usedGb}/${totalGb} GB`;
          vramPill.title = `${d.name} · GPU ${d.util}% · VRAM ${usedGb} / ${totalGb} GB`;
        }
      } catch (e) {}
    }
    refreshGpu();
    setInterval(refreshGpu, 5000);
  }

/* STUDIO_STYLES */
  let scoreLangRefresh = null;

  function mountScoreLiveFollow() {
    const bridge = window.__ACE_BRIDGE;
    if (!bridge || window.__ACE_SCORE_FOLLOW_MOUNTED__) return;
    window.__ACE_SCORE_FOLLOW_MOUNTED__ = true;

    const { player, score, moveSheetCursor } = bridge;
    const NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
    const SOLFEGE_KO = ["도", "도#", "레", "레#", "미", "파", "파#", "솔", "솔#", "라", "라#", "시"];

    function pitchInfo(midi) {
      const idx = ((midi % 12) + 12) % 12;
      const oct = Math.floor(midi / 12) - 1;
      const pc = NOTE_NAMES[idx];
      const label = detectKo() ? SOLFEGE_KO[idx] : pc;
      return { name: pc + oct, pc, ko: SOLFEGE_KO[idx], label, idx };
    }

    function fmtClock(sec) {
      const s = Math.max(0, Math.floor(sec || 0));
      const m = Math.floor(s / 60);
      const r = s % 60;
      return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
    }

    const CHORD_PATTERNS = [
      { iv: [0, 4, 7, 11], suf: "maj7" },
      { iv: [0, 3, 7, 10], suf: "m7" },
      { iv: [0, 4, 7, 10], suf: "7" },
      { iv: [0, 3, 6, 10], suf: "m7b5" },
      { iv: [0, 3, 6, 9], suf: "dim7" },
      { iv: [0, 4, 7, 9], suf: "6" },
      { iv: [0, 3, 7, 9], suf: "m6" },
      { iv: [0, 2, 4, 7], suf: "add9" },
      { iv: [0, 2, 3, 7], suf: "madd9" },
      { iv: [0, 4, 7], suf: "" },
      { iv: [0, 3, 7], suf: "m" },
      { iv: [0, 5, 7], suf: "sus4" },
      { iv: [0, 2, 7], suf: "sus2" },
      { iv: [0, 3, 6], suf: "dim" },
      { iv: [0, 4, 8], suf: "aug" },
      { iv: [0, 7], suf: "5" },
    ];

    function detectChord(sortedPitches) {
      if (!sortedPitches.length) return null;
      const pcs = [...new Set(sortedPitches.map((p) => ((p % 12) + 12) % 12))];
      if (pcs.length === 1) return pitchInfo(sortedPitches[0]).name;
      const bassPc = ((sortedPitches[0] % 12) + 12) % 12;
      let best = null;
      let bestScore = -1;
      for (const root of pcs) {
        const rel = new Set(pcs.map((pc) => (pc - root + 12) % 12));
        for (const pat of CHORD_PATTERNS) {
          if (pat.iv.every((x) => rel.has(x))) {
            let sc = pat.iv.length * 10 - (rel.size - pat.iv.length) * 3;
            if (root === bassPc) sc += 4;
            if (sc > bestScore) {
              bestScore = sc;
              best = NOTE_NAMES[root] + pat.suf + (root !== bassPc && pcs.length >= 3 ? `/${NOTE_NAMES[bassPc]}` : "");
            }
          }
        }
      }
      return best || pitchInfo(sortedPitches[0]).name;
    }

    let followMain = true;
    let zoomFollow = true;
    const WINDOW_SEC = 12.0;
    const PLAYHEAD_RATIO = 0.28;
    const KEY_GUTTER_PX = 42;
    window.__ACE_FOLLOW_MAIN = true;

    // 0. Horizontally resizable right-hand .stage column
    const shellEl = document.querySelector("main.shell");
    const stageEl = document.querySelector("section.stage");
    let handleEl = null;
    if (shellEl && stageEl && !document.getElementById("ace-stage-resizer")) {
      const savedW = Number(localStorage.getItem("ace.stageWidth") || "0");
      const applyStageWidth = (px) => {
        if (!px || px < 320) {
          shellEl.style.removeProperty("grid-template-columns");
          localStorage.removeItem("ace.stageWidth");
          return;
        }
        const maxW = Math.max(420, Math.floor(window.innerWidth * 0.68));
        const clamped = Math.max(320, Math.min(maxW, Math.round(px)));
        shellEl.style.gridTemplateColumns = `minmax(240px,1fr) minmax(220px,0.9fr) ${clamped}px`;
        localStorage.setItem("ace.stageWidth", String(clamped));
      };
      if (savedW >= 320 && !document.documentElement.classList.contains("song-full")) {
        applyStageWidth(savedW);
      }

      handleEl = document.createElement("div");
      handleEl.id = "ace-stage-resizer";
      handleEl.className = "ace-stage-resizer";
      handleEl.title = L().resizeTip;
      stageEl.prepend(handleEl);

      handleEl.addEventListener("dblclick", () => applyStageWidth(0));
      handleEl.addEventListener("pointerdown", (e) => {
        if (document.documentElement.classList.contains("song-full")) return;
        e.preventDefault();
        handleEl.classList.add("dragging");
        document.body.classList.add("ace-resizing-col");
        const startX = e.clientX;
        const startW = stageEl.getBoundingClientRect().width;
        const onMove = (ev) => applyStageWidth(startW + (startX - ev.clientX));
        const onUp = () => {
          handleEl.classList.remove("dragging");
          document.body.classList.remove("ace-resizing-col");
          window.removeEventListener("pointermove", onMove);
          window.removeEventListener("pointerup", onUp);
        };
        window.addEventListener("pointermove", onMove);
        window.addEventListener("pointerup", onUp);
      });
    }

    // 1. Live Chord LCD bar + Synthesia Mini-Keyboard
    const scoreArea = document.querySelector("#score-panel .score-area");
    let chordLcdEl = null;
    let solfegeTextEl = null;
    let barBadgeEl = null;
    let miniKbdCanvas = null;
    let syncBtn = null;
    let zoomBtn = null;

    if (scoreArea && !document.getElementById("ace-score-sync-bar")) {
      const s = L();
      const bar = document.createElement("div");
      bar.id = "ace-score-sync-bar";
      bar.className = "ace-score-sync-bar";

      const left = document.createElement("div");
      left.className = "ace-score-live-wrap";

      barBadgeEl = document.createElement("span");
      barBadgeEl.className = "ace-bar-badge";
      barBadgeEl.textContent = `${s.barPrefix} —`;

      chordLcdEl = document.createElement("span");
      chordLcdEl.className = "ace-chord-lcd rest";
      chordLcdEl.textContent = "—";
      chordLcdEl.title = s.chordTip;

      solfegeTextEl = document.createElement("span");
      solfegeTextEl.className = "ace-solfege-text rest";
      solfegeTextEl.textContent = s.waitPlay;

      left.appendChild(barBadgeEl);
      left.appendChild(chordLcdEl);
      left.appendChild(solfegeTextEl);

      const right = document.createElement("div");
      right.className = "ace-sync-controls";

      syncBtn = document.createElement("button");
      syncBtn.type = "button";
      syncBtn.className = "ace-sync-toggle active";
      syncBtn.textContent = s.syncOn;
      syncBtn.title = s.syncTip;
      syncBtn.addEventListener("click", () => {
        followMain = !followMain;
        window.__ACE_FOLLOW_MAIN = followMain;
        syncBtn.classList.toggle("active", followMain);
        syncBtn.textContent = followMain ? L().syncOn : L().syncOff;
      });

      zoomBtn = document.createElement("button");
      zoomBtn.type = "button";
      zoomBtn.className = "ace-sync-toggle active";
      zoomBtn.textContent = s.zoomOn;
      zoomBtn.title = s.zoomTip;
      zoomBtn.addEventListener("click", () => {
        zoomFollow = !zoomFollow;
        zoomBtn.classList.toggle("active", zoomFollow);
        zoomBtn.textContent = zoomFollow ? L().zoomOn : L().zoomOff;
        score.draw();
      });

      right.appendChild(syncBtn);
      right.appendChild(zoomBtn);
      bar.appendChild(left);
      bar.appendChild(right);
      scoreArea.parentNode.insertBefore(bar, scoreArea);

      const kbdWrap = document.createElement("div");
      kbdWrap.className = "ace-mini-kbd-wrap";
      miniKbdCanvas = document.createElement("canvas");
      miniKbdCanvas.id = "ace-mini-kbd";
      kbdWrap.appendChild(miniKbdCanvas);
      scoreArea.parentNode.insertBefore(kbdWrap, scoreArea.nextSibling);
      new ResizeObserver(() => drawMiniKeyboard(lastActivePitches)).observe(kbdWrap);
    }

    let lastActivePitches = [];
    const BLACK_SET = new Set([1, 3, 6, 8, 10]);

    function drawMiniKeyboard(activePitches) {
      if (!miniKbdCanvas) return;
      const dpr = window.devicePixelRatio || 1;
      const w = Math.round(miniKbdCanvas.clientWidth * dpr);
      const h = Math.round(miniKbdCanvas.clientHeight * dpr);
      if (!w || !h) return;
      if (miniKbdCanvas.width !== w || miniKbdCanvas.height !== h) {
        miniKbdCanvas.width = w;
        miniKbdCanvas.height = h;
      }
      const c = miniKbdCanvas.getContext("2d");
      c.clearRect(0, 0, w, h);

      const low = Math.min(36, ...(activePitches.length ? activePitches : [36]));
      const high = Math.max(84, ...(activePitches.length ? activePitches : [84]));
      const startMidi = Math.floor(low / 12) * 12;
      const endMidi = Math.ceil(high / 12) * 12;
      const activeSet = new Set(activePitches);

      const whites = [];
      for (let m = startMidi; m <= endMidi; m++) {
        if (!BLACK_SET.has(m % 12)) whites.push(m);
      }
      const keyW = w / whites.length;
      const whiteX = new Map();

      whites.forEach((m, i) => {
        const x = i * keyW;
        whiteX.set(m, x);
        const on = activeSet.has(m);
        c.fillStyle = on ? "#38bdf8" : "#dce3ee";
        c.fillRect(x + 0.5, 0, Math.max(1, keyW - 1), h);
        c.strokeStyle = "#1e293b";
        c.lineWidth = 1;
        c.strokeRect(x + 0.5, 0.5, Math.max(1, keyW - 1), h - 1);

        if (on) {
          const info = pitchInfo(m);
          c.fillStyle = "#082f49";
          c.font = `800 ${Math.max(8, Math.min(Math.round(keyW * 0.72), Math.round(11 * dpr)))}px system-ui, sans-serif`;
          c.textAlign = "center";
          c.fillText(info.label, x + keyW / 2, h - 5 * dpr);
        } else if (m % 12 === 0 && keyW >= 9 * dpr) {
          c.fillStyle = "#64748b";
          c.font = `600 ${Math.round(8.5 * dpr)}px system-ui, sans-serif`;
          c.textAlign = "center";
          c.fillText(`C${Math.floor(m / 12) - 1}`, x + keyW / 2, h - 4 * dpr);
        }
      });

      const blackW = keyW * 0.64;
      const blackH = h * 0.6;
      for (let m = startMidi; m <= endMidi; m++) {
        if (!BLACK_SET.has(m % 12)) continue;
        const prevX = whiteX.get(m - 1);
        if (prevX === undefined) continue;
        const x = prevX + keyW - blackW / 2;
        const on = activeSet.has(m);
        c.fillStyle = on ? "#0284c7" : "#0f172a";
        c.fillRect(x, 0, blackW, blackH);
        c.strokeStyle = on ? "#bae6fd" : "#334155";
        c.lineWidth = on ? 1.5 * dpr : 1;
        c.strokeRect(x, 0, blackW, blackH);
        if (on && blackW >= 10 * dpr) {
          c.fillStyle = "#ffffff";
          c.font = `800 ${Math.max(7, Math.min(Math.round(blackW * 0.75), Math.round(9.5 * dpr)))}px system-ui, sans-serif`;
          c.textAlign = "center";
          c.fillText(pitchInfo(m).label.replace("#", ""), x + blackW / 2, blackH - 4 * dpr);
        }
      }
      c.textAlign = "left";
    }

    function getRollWindow(s) {
      const total = Math.max(8, s.model?.limit || 0);
      if (!zoomFollow || total <= WINDOW_SEC) return { start: 0, span: total };
      const anchor = WINDOW_SEC * PLAYHEAD_RATIO;
      const maxStart = Math.max(0, total - WINDOW_SEC);
      const start = Math.max(0, Math.min(maxStart, s.position - anchor));
      return { start, span: WINDOW_SEC };
    }

    score.draw = function () {
      const el = this.canvas;
      const dpr = window.devicePixelRatio || 1;
      const width = Math.round(el.clientWidth * dpr);
      const height = Math.round(el.clientHeight * dpr);
      if (!width || !height) return;
      if (el.width !== width || el.height !== height) {
        el.width = width;
        el.height = height;
      }
      const c = el.getContext("2d");
      c.clearRect(0, 0, width, height);

      const notes = this.model?.notes || [];
      const pitches = notes.map((n) => n.pitch);
      this.low = Math.min(48, ...pitches);
      this.high = Math.max(75, ...pitches);
      this.rows = this.high - this.low + 1;
      this.duration = Math.max(8, this.model?.limit || 0);

      const gutter = Math.round(KEY_GUTTER_PX * dpr);
      const plotW = Math.max(10, width - gutter);
      const stride = height / this.rows;
      const { start: viewStart, span: viewSpan } = getRollWindow(this);
      this._viewStart = viewStart;
      this._viewSpan = viewSpan;
      this._gutterPx = KEY_GUTTER_PX;

      for (let i = 0; i < this.rows; i++) {
        const midi = this.high - i;
        const isBlack = BLACK_SET.has(((midi % 12) + 12) % 12);
        const y = i * stride;
        c.fillStyle = isBlack ? "#0a0d14" : "#111622";
        c.fillRect(gutter, y, plotW, Math.ceil(stride));
        if (((midi % 12) + 12) % 12 === 0) {
          c.fillStyle = "rgba(148, 163, 184, 0.14)";
          c.fillRect(gutter, y + stride - 1, plotW, 1);
        }
      }

      const beat = (this.model?.scale || 2) / 4;
      const barDur = 4 * beat;
      const firstBar = Math.floor(viewStart / barDur);
      const lastBar = Math.ceil((viewStart + viewSpan) / barDur);
      for (let b = firstBar; b <= lastBar; b++) {
        const t = b * barDur;
        const x = gutter + ((t - viewStart) / viewSpan) * plotW;
        if (x < gutter || x > width) continue;
        c.strokeStyle = "rgba(148, 163, 184, 0.22)";
        c.lineWidth = 1;
        c.beginPath();
        c.moveTo(x, 0);
        c.lineTo(x, height);
        c.stroke();

        c.fillStyle = "rgba(148, 163, 184, 0.55)";
        c.font = `${Math.max(9, Math.round(10 * dpr))}px system-ui, sans-serif`;
        c.fillText(String(b + 1), x + 3 * dpr, 11 * dpr);
      }

      const pos = this.position;
      const activePitches = new Set();
      for (const note of notes) {
        const endT = note.time + note.length;
        const isActive = pos >= note.time - 0.02 && pos <= endT + 0.02;
        if (isActive) activePitches.add(note.pitch);
        if (endT < viewStart || note.time > viewStart + viewSpan) continue;

        const rawX = gutter + ((note.time - viewStart) / viewSpan) * plotW;
        const rawW = Math.max(3 * dpr, (note.length / viewSpan) * plotW - 1);
        const x = Math.max(gutter, rawX);
        const w = Math.max(2 * dpr, rawX + rawW - x);
        const y = (this.high - note.pitch) * stride;
        const h = Math.max(3 * dpr, stride - 2);

        if (note === this.selected) {
          c.fillStyle = "#ffffff";
        } else if (isActive) {
          c.fillStyle = "#38bdf8";
          c.shadowColor = "rgba(56, 189, 248, 0.85)";
          c.shadowBlur = 10 * dpr;
        } else {
          c.fillStyle = note.track % 2 ? "#7c93e6" : "#2563eb";
          c.shadowBlur = 0;
        }
        c.fillRect(x, y + 1, w, h);
        c.shadowBlur = 0;

        if (isActive) {
          c.strokeStyle = "#e0f2fe";
          c.lineWidth = 1.5 * dpr;
          c.strokeRect(x + 0.5, y + 1.5, Math.max(1, w - 1), Math.max(1, h - 1));
        }

        if (w >= 24 * dpr && h >= 9 * dpr) {
          const info = pitchInfo(note.pitch);
          c.fillStyle = isActive ? "#082f49" : "rgba(255,255,255,0.92)";
          c.font = `700 ${Math.min(Math.round(h * 0.78), Math.round(10.5 * dpr))}px system-ui, sans-serif`;
          const text = w >= 46 * dpr && detectKo() ? `${info.ko} ${info.name}` : info.label;
          c.fillText(text, x + 3 * dpr, y + h - 2 * dpr);
        }
      }

      c.fillStyle = "#090c12";
      c.fillRect(0, 0, gutter, height);
      for (let i = 0; i < this.rows; i++) {
        const midi = this.high - i;
        const idx = ((midi % 12) + 12) % 12;
        const isBlack = BLACK_SET.has(idx);
        const isActiveKey = activePitches.has(midi);
        const y = i * stride;
        c.fillStyle = isActiveKey ? "#38bdf8" : isBlack ? "#1e2433" : "#cbd5e1";
        c.fillRect(1, y + 0.5, gutter - 3, Math.max(1, stride - 1));

        if (idx === 0 || isActiveKey) {
          const info = pitchInfo(midi);
          c.fillStyle = isActiveKey ? "#082f49" : "#0f172a";
          c.font = `700 ${Math.max(8, Math.min(Math.round(stride * 0.85), Math.round(9.5 * dpr)))}px system-ui, sans-serif`;
          c.fillText(isActiveKey ? info.label : info.name, 4 * dpr, y + stride - 2 * dpr);
        }
      }
      c.strokeStyle = "#334155";
      c.lineWidth = 1;
      c.beginPath();
      c.moveTo(gutter, 0);
      c.lineTo(gutter, height);
      c.stroke();

      const px = gutter + ((pos - viewStart) / viewSpan) * plotW;
      if (px >= gutter && px <= width) {
        c.save();
        c.strokeStyle = "#38bdf8";
        c.lineWidth = 2.2 * dpr;
        c.shadowColor = "rgba(56, 189, 248, 0.9)";
        c.shadowBlur = 8 * dpr;
        c.beginPath();
        c.moveTo(px, 0);
        c.lineTo(px, height);
        c.stroke();

        c.fillStyle = "#38bdf8";
        c.beginPath();
        c.moveTo(px - 6 * dpr, 0);
        c.lineTo(px + 6 * dpr, 0);
        c.lineTo(px, 9 * dpr);
        c.closePath();
        c.fill();
        c.restore();
      }
    };

    score.coordinates = function (event) {
      const box = this.canvas.getBoundingClientRect();
      const gutter = this._gutterPx ?? KEY_GUTTER_PX;
      const plotW = Math.max(1, box.width - gutter);
      const viewStart = this._viewStart ?? 0;
      const viewSpan = this._viewSpan ?? this.duration;
      const relX = Math.max(0, Math.min(plotW, event.clientX - box.left - gutter));
      return {
        time: viewStart + (relX / plotW) * viewSpan,
        pitch: this.high - Math.floor(((event.clientY - box.top) / box.height) * this.rows),
      };
    };

    let internalSync = false;
    const origSeek = score.seek.bind(score);
    score.seek = function (seconds) {
      origSeek(seconds);
      updateHud(this.position);
      if (!internalSync && followMain && !score.wanted && player.frontier > 0) {
        player.seek(Math.max(0, Math.min(seconds, player.frontier)));
      }
    };

    let lastHudKey = "";
    function updateHud(pos) {
      if (!chordLcdEl || !solfegeTextEl || !barBadgeEl) return;
      const s = L();
      const model = score.model;
      if (!model || !model.notes || !model.notes.length) {
        const emptyKey = `empty|${detectKo()}`;
        if (lastHudKey !== emptyKey) {
          lastHudKey = emptyKey;
          lastActivePitches = [];
          barBadgeEl.textContent = `${s.barPrefix} —`;
          chordLcdEl.textContent = "—";
          chordLcdEl.classList.add("rest");
          solfegeTextEl.textContent = s.noScore;
          solfegeTextEl.classList.add("rest");
          drawMiniKeyboard([]);
        }
        return;
      }
      const beat = (model.scale || 2) / 4;
      const barNum = Math.floor(pos / (4 * beat)) + 1;
      const active = [];
      const seen = new Set();
      for (const n of model.notes) {
        if (pos >= n.time - 0.03 && pos <= n.time + n.length + 0.03) {
          if (!seen.has(n.pitch)) {
            seen.add(n.pitch);
            active.push(n.pitch);
          }
        }
      }
      active.sort((a, b) => a - b);
      const key = `${barNum}|${detectKo()}|${active.join(",")}`;
      if (key === lastHudKey) return;
      lastHudKey = key;
      lastActivePitches = active;

      barBadgeEl.textContent = `${s.barPrefix} ${barNum}`;
      if (!active.length) {
        chordLcdEl.textContent = "—";
        chordLcdEl.classList.add("rest");
        solfegeTextEl.textContent = s.rest;
        solfegeTextEl.classList.add("rest");
      } else {
        chordLcdEl.textContent = detectChord(active) || "—";
        chordLcdEl.classList.remove("rest");

        const uniqueLabels = [];
        const seenPc = new Set();
        for (const p of active) {
          const info = pitchInfo(p);
          if (!seenPc.has(info.idx)) {
            seenPc.add(info.idx);
            uniqueLabels.push(info.label);
          }
        }
        solfegeTextEl.textContent = `${uniqueLabels.join(" · ")} (${s.notesCount(active.length)})`;
        solfegeTextEl.classList.remove("rest");
      }
      drawMiniKeyboard(active);
    }

    scoreLangRefresh = () => {
      const s = L();
      if (syncBtn) {
        syncBtn.textContent = followMain ? s.syncOn : s.syncOff;
        syncBtn.title = s.syncTip;
      }
      if (zoomBtn) {
        zoomBtn.textContent = zoomFollow ? s.zoomOn : s.zoomOff;
        zoomBtn.title = s.zoomTip;
      }
      if (handleEl) handleEl.title = s.resizeTip;
      if (chordLcdEl) chordLcdEl.title = s.chordTip;
      lastHudKey = "";
      updateHud(score.position);
      score.draw();
    };

    let lastAudioState = "idle";
    let lastAudioPos = 0;
    let lastAudioFrontier = 0;
    let lastTickPerf = performance.now();

    function syncVisualsTo(pos) {
      if (!score.model || !score.model.limit) {
        updateHud(pos);
        return;
      }
      const clamped = Math.max(0, Math.min(pos, score.model.limit));
      internalSync = true;
      score.position = clamped;
      score.draw();
      moveSheetCursor(clamped);
      const seekScore = document.getElementById("seek-score");
      if (seekScore && document.activeElement !== seekScore) {
        seekScore.max = score.model.limit;
        seekScore.value = clamped;
      }
      const posLabel = document.getElementById("score-position");
      if (posLabel) {
        posLabel.textContent = `${fmtClock(clamped)} / ${fmtClock(score.model.limit)}`;
      }
      updateHud(clamped);
      internalSync = false;
    }

    window.__ACE_ON_AUDIO_TICK = (state, position, frontier) => {
      lastAudioState = state;
      lastAudioPos = position || 0;
      lastAudioFrontier = frontier || 0;
      lastTickPerf = performance.now();
      if (followMain && !score.wanted) {
        syncVisualsTo(lastAudioPos);
      }
    };

    function rafLoop() {
      if (followMain && !score.wanted && player.requested && lastAudioState === "playing") {
        const elapsed = (performance.now() - lastTickPerf) / 1000;
        const smoothPos = Math.min(lastAudioFrontier || Infinity, lastAudioPos + Math.max(0, Math.min(elapsed, 0.35)));
        syncVisualsTo(smoothPos);
      } else if (score.wanted) {
        updateHud(score.position);
      }
      requestAnimationFrame(rafLoop);
    }
    requestAnimationFrame(rafLoop);
    score.draw();
  }

  function refreshAllLabels() {
    const s = L();
    if (topRefs) {
      topRefs.folderBtn.textContent = s.outputs;
      topRefs.folderBtn.title = s.outputsTip;
      topRefs.quitBtn.textContent = s.quit;
      topRefs.quitBtn.title = s.quitTip;
    }
    presetRefs?.refresh();
    scoreLangRefresh?.();
  }

  function init() {
    mountTopControls();
    mountPresetBar();
    mountScoreLiveFollow();
    const langSel = document.getElementById("language");
    if (langSel && !langSel.dataset.aceStudioBound) {
      langSel.dataset.aceStudioBound = "1";
      langSel.addEventListener("change", () => setTimeout(refreshAllLabels, 30));
    }
  }

  window.addEventListener("ace-bridge-ready", mountScoreLiveFollow);
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
"""


def studio_code() -> str:
    styles = Path(__file__).with_name("studio_styles.js").read_text(encoding="utf8")
    return ENHANCE_JS.replace("/* STUDIO_STYLES */", styles)


def _is_backend_up() -> bool:
    backend_host: str = CFG["backend_host"]  # type: ignore[assignment]
    backend_port: int = CFG["backend_port"]  # type: ignore[assignment]
    try:
        conn = http.client.HTTPConnection(backend_host, backend_port, timeout=1.0)
        conn.request("GET", "/api/identity", headers={"Host": f"{backend_host}:{backend_port}"})
        resp = conn.getresponse()
        resp.read()
        conn.close()
        return resp.status == 200
    except Exception:
        return False


class StudioProxyHandler(http.server.BaseHTTPRequestHandler):
    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            self.close_connection = True

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def _send_bytes(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, obj: dict) -> None:
        self._send_bytes(status, "application/json; charset=utf-8", json.dumps(obj).encode("utf-8"))

    def _handle_studio_route(self, method: str) -> bool:
        path = urllib.parse.urlsplit(self.path).path
        if not path.startswith("/_studio/"):
            return False

        if path == "/_studio/enhance.js" and method == "GET":
            self._send_bytes(200, "application/javascript; charset=utf-8", studio_code().encode("utf-8"))
            return True

        if path == "/_studio/gpu" and method == "GET":
            self._send_json(200, {**get_gpu_stats(), "low_vram": CFG.get("low_vram", False)})
            return True

        if path == "/_studio/status" and method == "GET":
            with _logs_lock:
                logs = list(_backend_logs[-30:])
            self._send_json(200, {"backend_up": _is_backend_up(), "logs": logs, "studio": "ace-music", "version": CFG.get("engine_version")})
            return True

        if path == "/_studio/open-outputs" and method == "POST":
            outputs_dir: Path = CFG["outputs_dir"]  # type: ignore[assignment]
            try:
                _open_folder(outputs_dir)
                self._send_json(200, {"ok": True})
            except Exception as e:
                self._send_json(500, {"ok": False, "error": str(e)})
            return True

        if path == "/_studio/shutdown" and method == "POST":
            self._send_json(200, {"ok": True, "shutting_down": True})
            trigger_full_shutdown()
            return True

        self._send_json(404, {"error": "not found"})
        return True

    def _proxy(self, method: str) -> None:
        hosts = {f"{host}:{CFG['proxy_port']}" for host in ("localhost", "127.0.0.1")}
        origin = self.headers.get("Origin")
        if (self.headers.get("Host") not in hosts
                or (origin and origin not in {f"http://{host}" for host in hosts})
                or self.headers.get("Sec-Fetch-Site") == "cross-site" and method != "GET"):
            self.close_connection = True
            self._send_json(403, {"error": "Local Studio requests only"})
            return
        if self._handle_studio_route(method):
            return

        proxy_host: str = CFG["proxy_host"]  # type: ignore[assignment]
        proxy_port: int = CFG["proxy_port"]  # type: ignore[assignment]
        backend_host: str = CFG["backend_host"]  # type: ignore[assignment]
        backend_port: int = CFG["backend_port"]  # type: ignore[assignment]

        parsed = urllib.parse.urlsplit(self.path)
        is_root_html = method == "GET" and parsed.path in ("/", "/index.html")
        is_app_js = method == "GET" and parsed.path == "/app.js"
        is_patched = is_root_html or is_app_js

        body = None
        content_len = self.headers.get("Content-Length")
        if content_len is not None:
            try:
                n = int(content_len)
                body = self.rfile.read(n) if n > 0 else b""
            except ValueError:
                body = b""

        fwd_headers: dict[str, str] = {}
        for k, v in self.headers.items():
            lk = k.lower()
            if lk in HOP_BY_HOP or lk == "host":
                continue
            if is_patched and lk in ("accept-encoding", "if-none-match", "if-modified-since"):
                continue
            if lk == "origin":
                fwd_headers[k] = f"http://{backend_host}:{backend_port}"
                continue
            if lk == "referer":
                fwd_headers[k] = v.replace(
                    f"http://{proxy_host}:{proxy_port}", f"http://{backend_host}:{backend_port}"
                ).replace(
                    f"http://localhost:{proxy_port}", f"http://{backend_host}:{backend_port}"
                )
                continue
            fwd_headers[k] = v
        fwd_headers["Host"] = f"{backend_host}:{backend_port}"

        conn = http.client.HTTPConnection(backend_host, backend_port, timeout=600)
        try:
            conn.request(method, self.path, body=body, headers=fwd_headers)
            resp = conn.getresponse()
        except Exception:
            conn.close()
            if is_root_html:
                self._send_bytes(200, "text/html; charset=utf-8", LOADING_HTML.encode("utf-8"))
            else:
                self._send_json(503, {"error": "backend starting", "ready": False})
            return

        try:
            ctype = resp.getheader("Content-Type", "")
            if is_root_html and resp.status == 200 and "text/html" in ctype.lower():
                raw_html = resp.read()
                text = raw_html.decode("utf-8", errors="replace")
                inject = '<script src="/_studio/enhance.js" defer></script>\n</body>'
                if "</body>" in text:
                    text = text.replace("</body>", inject, 1)
                else:
                    text += '\n<script src="/_studio/enhance.js" defer></script>'
                out = text.encode("utf-8")
                self.send_response(200)
                for k, v in resp.getheaders():
                    lk = k.lower()
                    if lk in HOP_BY_HOP or lk in ("content-length", "content-encoding", "etag", "last-modified"):
                        continue
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
                return

            if is_app_js and resp.status == 200:
                raw_js = resp.read()
                text = raw_js.decode("utf-8", errors="replace")
                text = text.replace(
                    'const score = new Score($("roll"),showScore,onScore,error);',
                    'const score = new Score($("roll"),showScore,onScore,error);\n'
                    'window.__ACE_BRIDGE = { player, score, getView: () => view, moveSheetCursor, drawSheet };\n'
                    'window.dispatchEvent(new CustomEvent("ace-bridge-ready"));',
                    1,
                )
                text = text.replace(
                    'function showAudio(state, position, frontier) {',
                    'function showAudio(state, position, frontier) {\n'
                    '  window.__ACE_ON_AUDIO_TICK?.(state, position, frontier);',
                    1,
                )
                text = text.replace(
                    '  sheetEvent=event;\n'
                    '  sheetCursor.setAttribute("x1",event.left);',
                    '  if(sheetEvent?.elements) sheetEvent.elements.flat().forEach((n)=>n?.classList?.remove("ace-active-note"));\n'
                    '  sheetEvent=event;\n'
                    '  if(event.elements) event.elements.flat().forEach((n)=>n?.classList?.add("ace-active-note"));\n'
                    '  sheetCursor.setAttribute("x1",event.left);',
                    1,
                )
                text = text.replace(
                    '  if(newLine && score.wanted) {\n'
                    '    const viewport=$("sheet-view").parentElement;\n'
                    '    const bounds=viewport.getBoundingClientRect(), cursor=sheetCursor.getBoundingClientRect();\n'
                    '    if(cursor.bottom>bounds.bottom||cursor.top<bounds.top) viewport.scrollTop+=cursor.top-bounds.top-24;\n'
                    '  }',
                    '  if(newLine && (score.wanted || (window.__ACE_FOLLOW_MAIN !== false && player.requested))) {\n'
                    '    const viewport=$("sheet-view").parentElement;\n'
                    '    const bounds=viewport.getBoundingClientRect(), cursor=sheetCursor.getBoundingClientRect();\n'
                    '    const targetTop = viewport.scrollTop + (cursor.top - bounds.top) - Math.max(24, bounds.height * 0.3);\n'
                    '    if(cursor.bottom>bounds.bottom-16||cursor.top<bounds.top+16) viewport.scrollTo({top: Math.max(0, targetTop), behavior: "smooth"});\n'
                    '  }',
                    1,
                )
                out = text.encode("utf-8")
                self.send_response(200)
                for k, v in resp.getheaders():
                    lk = k.lower()
                    if lk in HOP_BY_HOP or lk in ("content-length", "content-encoding", "etag", "last-modified"):
                        continue
                    self.send_header(k, v)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
                return

            self.send_response(resp.status, resp.reason)
            resp_cl = resp.getheader("Content-Length")
            use_chunked = resp_cl is None and method != "HEAD" and resp.status not in (204, 304)
            for k, v in resp.getheaders():
                lk = k.lower()
                if lk in HOP_BY_HOP:
                    continue
                self.send_header(k, v)
            if use_chunked:
                self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()

            if method == "HEAD" or resp.status in (204, 304):
                resp.read()
                return

            while True:
                chunk = resp.read(32768)
                if not chunk:
                    break
                if use_chunked:
                    self.wfile.write(f"{len(chunk):x}\r\n".encode("ascii"))
                    self.wfile.write(chunk)
                    self.wfile.write(b"\r\n")
                else:
                    self.wfile.write(chunk)
                self.wfile.flush()
            if use_chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        finally:
            conn.close()

    def do_GET(self) -> None:
        self._proxy("GET")

    def do_POST(self) -> None:
        self._proxy("POST")

    def do_PUT(self) -> None:
        self._proxy("PUT")

    def do_DELETE(self) -> None:
        self._proxy("DELETE")

    def do_HEAD(self) -> None:
        self._proxy("HEAD")

    def do_OPTIONS(self) -> None:
        self._proxy("OPTIONS")


class ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = not IS_WINDOWS
    daemon_threads = True


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ACE Music Studio UI — Companion wrapper for ACE Music V1 Flash")
    p.add_argument("--bin", dest="bin_exe", default=None, help="Path to acemusic executable")
    p.add_argument("--python", dest="venv_python", default=None, help="Python interpreter for ACE Music workers")
    p.add_argument("--models", dest="models_dir", default=os.environ.get("ACEMUSIC_MODELS"), help="Models directory")
    p.add_argument("--out", dest="outputs_dir", default=os.environ.get("ACEMUSIC_OUT"), help="Songs output directory")
    p.add_argument("--port", type=int, default=int(os.environ.get("ACEMUSIC_UI_PORT", "23765")), help="Studio UI port")
    p.add_argument(
        "--backend-port",
        type=int,
        default=int(os.environ.get("ACEMUSIC_BACKEND_PORT", "23766")),
        help="Internal acemusic backend port",
    )
    p.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    return p.parse_args()


def existing_studio(port: int) -> bool:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("GET", "/_studio/status")
        response = conn.getresponse()
        status = json.loads(response.read(65536))
        return response.status == 200 and isinstance(status, dict) and status.get("studio") == "ace-music"
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        conn.close()


def main() -> int:
    global _http_server
    args = parse_args()
    base_dir = Path(__file__).resolve().parent

    bin_exe = _find_acemusic_binary(base_dir, args.bin_exe)
    if bin_exe is None:
        print(
            "[ERROR] Could not find the `acemusic` executable.\n"
            "Install ACE Music V1 Flash first (https://github.com/ACE-Music/ACE-Music-V1-Flash)\n"
            "or pass --bin /path/to/acemusic (or set ACEMUSIC_BIN).",
            file=sys.stderr,
        )
        return 1

    venv_python = _find_venv_python(base_dir, args.venv_python)
    models_dir = Path(args.models_dir).expanduser().resolve() if args.models_dir else (
        (base_dir / "models").resolve() if (base_dir / "models").is_dir() else None
    )
    outputs_dir = Path(args.outputs_dir).expanduser().resolve() if args.outputs_dir else (base_dir / "outputs").resolve()
    hf_cache_dir = (
        Path(os.environ["HF_HOME"]).expanduser().resolve()
        if os.environ.get("HF_HOME")
        else ((base_dir / "hf_cache").resolve() if (base_dir / "hf_cache").is_dir() else None)
    )

    CFG.update(
        {
            "base_dir": base_dir,
            "bin_exe": bin_exe,
            "venv_python": venv_python,
            "models_dir": models_dir,
            "outputs_dir": outputs_dir,
            "hf_cache_dir": hf_cache_dir,
            "proxy_port": args.port,
            "backend_port": args.backend_port,
        }
    )

    def _on_signal(signum, frame) -> None:
        _log(f"Received signal {signum}, shutting down...")
        stop_backend()
        os._exit(0)

    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    url = f"http://{CFG['proxy_host']}:{args.port}/"
    no_browser = args.no_browser or os.environ.get("ACEMUSIC_NO_BROWSER", "0") == "1"
    if not (0 < args.port <= 65535 and 0 < args.backend_port <= 65535) or args.port == args.backend_port:
        _log("Choose two different ports between 1 and 65535.")
        return 1
    try:
        _http_server = ReusableThreadingHTTPServer((str(CFG["proxy_host"]), args.port), StudioProxyHandler)
    except OSError:
        if existing_studio(args.port):
            _log(f"Studio already running at {url}")
            if not no_browser:
                webbrowser.open(url)
            return 0
        _log(f"Cannot use port {args.port}. Close the other app or change --port.")
        return 1
    try:
        with socket.socket() as probe:
            probe.bind((str(CFG["backend_host"]), args.backend_port))
    except OSError:
        _http_server.server_close()
        _log(f"Cannot use port {args.backend_port}. Close the other app or change --backend-port.")
        return 1
    if (os.environ.get("STUDIO_MANAGED") == "1" and not args.bin_exe
            and not args.venv_python and models_dir and venv_python):
        from studio_update import choose
        bin_exe, venv_python = choose(bin_exe, venv_python, models_dir)
        CFG.update(bin_exe=bin_exe, venv_python=venv_python)
        os.environ.update(ACEMUSIC_BIN=str(bin_exe), ACEMUSIC_PYTHON=str(venv_python))
    failed = threading.Event()
    try:
        try:
            result = subprocess.run([str(bin_exe), "--version"], capture_output=True, timeout=5)
            match = re.search(rb"acemusic (\d+\.\d+\.\d+)", result.stdout)
            if match:
                CFG["engine_version"] = match[1].decode()
        except (OSError, subprocess.TimeoutExpired):
            pass
        proc = start_backend()

        def watch_backend() -> None:
            code = proc.wait()
            if not _shutting_down:
                _log(f"Engine exited (code {code}). Check the messages above and your model path.")
                failed.set()
                _http_server.shutdown()

        threading.Thread(target=watch_backend, daemon=True).start()
        _log(f"ACE Music Studio UI listening at {url}")
        if not no_browser:
            threading.Timer(0.8, lambda: None if failed.is_set() else webbrowser.open(url)).start()
        _http_server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        _http_server.server_close()
        stop_backend()
    return 1 if failed.is_set() else 0


if __name__ == "__main__":
    raise SystemExit(main())
