"""Entry point to launch DevDesk locally and open it in the default browser."""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser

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


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{APP_VERSION} local developer workspace")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Starting localhost port")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    args = parser.parse_args()

    server = find_available_server(args.port)
    url = f"http://{HOST}:{server.server_port}"

    # Auto-discover immediate Git repositories on first launch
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
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down DevDesk...")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
