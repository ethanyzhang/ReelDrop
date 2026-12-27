"""Exercise the actual release ZIP on a clean Windows or macOS runner."""

import hashlib
import os
import socket
import subprocess
import tempfile
import time
from contextlib import chdir
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

archive = Path("ReelDrop-Mac-Windows.zip").resolve()
if (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    != Path("SHA256SUMS").read_text().split()[0]
):
    raise SystemExit("Release archive checksum mismatch")

with tempfile.TemporaryDirectory(prefix="ReelDrop 测试 ") as temp:
    root = Path(temp) / "ReelDrop"
    if os.name == "nt":
        with ZipFile(archive) as bundle:
            bundle.extractall(temp)
        launcher = [r".\ReelDrop.cmd"]
        python = root / ".venv/Scripts/python.exe"
    else:
        subprocess.run(["unzip", "-q", archive, "-d", temp], check=True)
        launcher = ["./ReelDrop.command"]
        python = root / ".venv/bin/python"

    # Run from the extracted folder, never the checkout or an existing service.
    with socket.create_server(("127.0.0.1", 18731)):
        pass
    with chdir(root):
        subprocess.run([*launcher, "status"], check=True, timeout=180)
        subprocess.run(
            [python, "-m", "unittest", "-v", "test_app"], check=True, timeout=120
        )
        with subprocess.Popen([*launcher, "start"]) as server:
            try:
                deadline = time.monotonic() + 45
                while server.poll() is None and time.monotonic() < deadline:
                    try:
                        with urlopen("http://127.0.0.1:18731/", timeout=3) as response:
                            if "下载 MP4" not in response.read().decode("utf-8"):
                                raise SystemExit("Unexpected home page")
                        break
                    except OSError:
                        time.sleep(1)
                else:
                    raise SystemExit("ReelDrop did not start")
                subprocess.run([*launcher, "status"], check=True, timeout=15)
                subprocess.run([*launcher, "stop"], check=True, timeout=15)
                if server.wait(timeout=15):
                    raise SystemExit("Launcher exited with an error")
            finally:
                if server.poll() is None:
                    server.kill()
