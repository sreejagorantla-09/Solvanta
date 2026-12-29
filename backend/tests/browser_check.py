"""Optional Windows smoke test. Run with both development servers stopped."""
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

root = Path(__file__).resolve().parents[2]
chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
browser = chrome if chrome.is_file() else Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
frontend = "http://localhost:5173"
api = "http://localhost:8000"


def ready(url):
    for _ in range(50):
        try:
            with urlopen(url, timeout=1) as response:
                assert response.status == 200
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"Server failed to start at {url}")


def check(expected, path=""):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        result = subprocess.run(
            [browser, "--headless", "--disable-gpu", "--no-first-run",
             f"--user-data-dir={profile}", "--virtual-time-budget=8000",
             "--dump-dom", frontend + path],
            capture_output=True, timeout=35, check=True,
        )
        assert expected.encode() in result.stdout, result.stdout[-1300:]
        print("PASS", path, expected, flush=True)


if __name__ == "__main__":
    for port in (5173, 8000):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    vite = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--port", "5173", "--strictPort"],
        cwd=root / "frontend",
    )
    try:
        ready(frontend)
        check("Solvanta support", "/")
        check("Sign in</h1>", "/login")
        check("Create account</h1>", "/register")
        check("Page not found", "/status")
        check("Sign in</h1>", "/admin/status")
        for path in ("/ADMIN/status/", "/desk"):
            server = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app"],
                cwd=root / "backend",
            )
            try:
                ready(api + "/docs")
                ready(api + "/api/v1/health")
                check("Sign in</h1>", path)
            finally:
                server.terminate()
                server.wait()
    finally:
        vite.terminate()
        vite.wait()
