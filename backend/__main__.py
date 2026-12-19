"""Entry point to launch DevDesk locally with single-instance management."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from .config import APP_NAME, APP_VERSION, DEFAULT_DATA_DIR, DEFAULT_DB_PATH, DEFAULT_PORT, HOST, MAX_PORT_ATTEMPTS
from .instance import (
    DEFAULT_INSTANCE_FILE,
    SingleInstanceLock,
    clear_instance_file,
    detect_existing_instance,
    hash_data_dir,
    verify_devdesk_health,
    write_instance_file,
)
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


def _wait_ready_and_open(
    port: int,
    url: str,
    *,
    app_mode: bool,
    expected_nonce: str | None = None,
    expected_data_dir_hash: str | None = None,
) -> None:
    deadline = time.time() + 5.0
    while time.time() < deadline:
        if verify_devdesk_health(
            port,
            timeout=0.4,
            expected_nonce=expected_nonce,
            expected_data_dir_hash=expected_data_dir_hash,
        ):
            _open_window(url, app_mode=app_mode)
            return
        time.sleep(0.15)
    _open_window(url, app_mode=app_mode)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{APP_VERSION} local developer operating center")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Starting localhost port")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser window automatically")
    parser.add_argument("--app", action="store_true", help="Open in standalone Edge/Chrome app window if available")
    args = parser.parse_args()

    data_dir = DEFAULT_DB_PATH.parent if DEFAULT_DB_PATH.parent else DEFAULT_DATA_DIR
    instance_file = data_dir / "devdesk.instance.json"
    dd_hash = hash_data_dir(data_dir)
    lock = SingleInstanceLock(data_dir)

    if not lock.acquire():
        # Another process holds the OS lock for this data directory — wait briefly for its verified health
        deadline = time.time() + 3.0
        existing = None
        while time.time() < deadline:
            existing = detect_existing_instance(instance_file, expected_data_dir_hash=dd_hash)
            if existing:
                break
            time.sleep(0.15)
        if existing:
            url = existing["url"]
            print(f"  {APP_NAME} is already running at {url} (PID {existing.get('pid')}).")
            if not args.no_browser:
                _open_window(url, app_mode=args.app)
            return 0
        print(f"  Another {APP_NAME} instance is starting for {data_dir}. Exiting to avoid duplicate server.")
        return 1

    server = None
    try:
        # Clean up any stale metadata left behind after a crash
        existing = detect_existing_instance(instance_file, expected_data_dir_hash=dd_hash)
        if existing:
            url = existing["url"]
            print(f"  {APP_NAME} is already running at {url} (PID {existing.get('pid')}).")
            if not args.no_browser:
                _open_window(url, app_mode=args.app)
            return 0

        server = find_available_server(args.port)
        url = f"http://{HOST}:{server.server_port}"
        write_instance_file(
            server.server_port,
            instance_file,
            instance_nonce=server.instance_nonce,
            data_dir_hash=server.data_dir_hash,
        )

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
            threading.Thread(
                target=_wait_ready_and_open,
                args=(server.server_port, url),
                kwargs={
                    "app_mode": args.app,
                    "expected_nonce": server.instance_nonce,
                    "expected_data_dir_hash": server.data_dir_hash,
                },
                daemon=True,
            ).start()

        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down DevDesk...")
    finally:
        clear_instance_file(instance_file)
        if server is not None:
            server.jobs.shutdown()
            server.server_close()
        lock.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
