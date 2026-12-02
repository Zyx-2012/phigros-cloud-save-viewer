"""Windows distribution launcher: use bundled tools and prepare a browser if needed."""

import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def edge_available():
    for name in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(name)
        if base and (Path(base) / "Microsoft/Edge/Application/msedge.exe").is_file():
            return True
    return False


def install_chromium():
    print("Microsoft Edge not found. Preparing Chromium; internet is required on first use.", flush=True)
    return (
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"],
            cwd=ROOT,
            check=False,
        ).returncode
        == 0
    )


def ensure_browser(install=install_chromium):
    if edge_available():
        return "msedge"
    return "chromium" if install() else None


def main():
    os.chdir(ROOT)
    runtime = ROOT / "runtime"
    os.environ["PATH"] = str(runtime / "node") + os.pathsep + os.environ.get("PATH", "")
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(runtime / "browsers")
    browser = ensure_browser()
    if browser:
        os.environ["PHI_BROWSER_CHANNEL"] = browser
    else:
        print("Browser setup failed. The dashboard can start, but PNG export may not work.", flush=True)
    port = os.environ.get("PHI_PORT", "8765")
    if not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError("PHI_PORT must be a valid TCP port")
    if os.environ.get("PHI_NO_OPEN") != "1":
        timer = threading.Timer(2, webbrowser.open, args=(f"http://127.0.0.1:{port}",))
        timer.daemon = True
        timer.start()
    sys.path.insert(0, str(ROOT))
    from run import main as run_main

    sys.argv = [str(ROOT / "run.py"), "--port", port]
    run_main()


if __name__ == "__main__":
    main()
