"""Entry point to launch DevDesk locally in standalone app window or default browser."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

from .config import APP_NAME, APP_VERSION, DEFAULT_PORT, HOST, MAX_PORT_ATTEMPTS
from .server import create_server


def find_available_server(start_port: int = DEFAULT_PORT):
    last_err: OSError | None = None
    for offset in range(MAX_PORT_ATTEMPTS):
        port = start_port + offset
        try:
            return create_server(HOST, port)
        except OSError as exc:
            last_err = exc
    raise RuntimeError(f"Could not bind {APP_NAME} to a local port: {last_err}")


def _find_chromium_app_browser() -> str | None:
    if os.name != "nt":
        return None
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return str(cand)
    return None


def _open_window(url: str, *, app_mode: bool = False) -> None:
    if app_mode:
        exe = _find_chromium_app_browser()
        if exe:
            try:
                subprocess.Popen([exe, f"--app={url}"], shell=False)
                return
            except OSError:
                pass
    webbrowser.open(url)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{APP_VERSION} local developer operating center")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Starting localhost port")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser window automatically")
    parser.add_argument("--app", action="store_true", help="Open in standalone Edge/Chrome app window if available")
    args = parser.parse_args()

    server = find_available_server(args.port)
    url = f"http://{HOST}:{server.server_port}"

    try:
        discovered = server.ensure_initial_discovery()
    except Exception:
        discovered = 0

    print(f"  {APP_NAME} v{APP_VERSION}")
    print(f"  Local URL : {url}")
    if discovered:
        print(f"  Discovered: {discovered} Git repository(ies)")
    print("  Press Ctrl+C to stop.\n")

    if not args.no_browser:
        threading.Timer(0.6, lambda: _open_window(url, app_mode=args.app)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down DevDesk...")
    finally:
        server.jobs.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
