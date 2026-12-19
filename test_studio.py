"""Offline smoke tests. Python runs a tiny stand-in for the engine's serve command."""
import http.client
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SERVER = """
import sys, http.server
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b'<body>Test</body>')
    def do_POST(self):
        self.send_response(200)
        self.end_headers()
        if self.path == '/api/shutdown':
            raise SystemExit(0)
http.server.HTTPServer(('127.0.0.1', int(sys.argv[2])), Handler).serve_forever()
"""


class MemoryTest(unittest.TestCase):
    def test_windows_memory_profile(self):
        import ace_studio_ui as studio
        from unittest.mock import patch
        for windows, memory, override, enabled in [
            (True, 16376, None, True), (True, 16384, "0", False),
            (True, 12288, None, False), (True, 24576, None, False),
            (False, 16384, None, False), (True, 0, None, False),
        ]:
            with self.subTest(windows=windows, memory=memory, override=override):
                cmd = ["acemusic", "serve"]
                env = {} if override is None else {"ACEMUSIC_LOW_VRAM": override}
                with patch.object(studio, "IS_WINDOWS", windows):
                    studio.tune_windows_gpu(cmd, env, {"ok": bool(memory), "total_mb": memory})
                self.assertEqual(env.get("ACEMUSIC_LOW_VRAM"), "1" if enabled else override)
                self.assertEqual(cmd[2:], ["--kv-cache-memory-bytes", "1073741824"] if enabled else [])


class StudioTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="studio test ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ("ace_studio_ui.py", "studio_styles.js"):
            shutil.copy(Path(__file__).with_name(name), self.root)
        (self.root / "serve").write_text(SERVER)
        with socket.socket() as ui, socket.socket() as backend:
            for sock in (ui, backend):
                sock.bind(("127.0.0.1", 0))
            self.port = ui.getsockname()[1]
            self.backend = backend.getsockname()[1]
        self.cmd = [sys.executable, "ace_studio_ui.py", "--bin", sys.executable,
                    "--no-browser", "--port", str(self.port), "--backend-port", str(self.backend)]

    def run_ui(self):
        return subprocess.run(self.cmd, cwd=self.root, timeout=10, capture_output=True, text=True)

    def request(self, method, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            conn.request(method, path, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_unified_memory_estimate(self):
        from ace_studio_ui import mac_memory_stats
        sample = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
                  "Pages free:  65536.\nPages inactive:  32768.\nPages speculative: 32768.\n")
        stats = mac_memory_stats(16 * 2**30, sample)
        self.assertEqual(stats["kind"], "unified")
        self.assertEqual(stats["total_mb"], 16384)
        self.assertEqual(stats["used_mb"], 14336)
        with self.assertRaises(ValueError):
            mac_memory_stats(16 * 2**30, sample.split("Pages inactive")[0])

    def test_occupied_ports(self):
        for port in (self.port, self.backend):
            with socket.socket() as other:
                other.bind(("127.0.0.1", port))
                other.listen()
                result = self.run_ui()
                self.assertEqual(result.returncode, 1)
                self.assertIn("Cannot use port", result.stdout)
                self.assertFalse((self.root / "outputs").exists())

    def test_engine_failure(self):
        (self.root / "serve").write_text("raise SystemExit(5)")
        result = self.run_ui()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Engine exited (code 5)", result.stdout)

    def test_launch_reopen_quit(self):
        proc = subprocess.Popen(self.cmd, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            for _ in range(80):
                time.sleep(.1)
                try:
                    if b'"backend_up": true' in self.request("GET", "/_studio/status")[1]:
                        break
                except OSError:
                    pass
            else:
                self.fail("Studio did not start")
            self.assertIn(b"/_studio/enhance.js", self.request("GET", "/")[1])
            self.assertIn(b"os-presets", self.request("GET", "/_studio/enhance.js")[1])
            self.assertIn("already running", self.run_ui().stdout)
            self.assertEqual(self.request("POST", "/_studio/shutdown", {"Origin": "https://example.org"})[0], 403)
            self.assertEqual(self.request("POST", "/_studio/shutdown")[0], 200)
            self.assertEqual(proc.wait(timeout=10), 0)
        finally:
            if proc.poll() is None:
                try:
                    self.request("POST", "/_studio/shutdown")
                    proc.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    proc.terminate()
            output = proc.communicate(timeout=5)[0]
            if proc.returncode:
                print(output)


if __name__ == "__main__":
    unittest.main()
