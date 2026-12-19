"""Race-safe single-instance locking & ownership verification for DevDesk.

Uses an OS-kernel atomic lock scoped to the application data directory:
- Windows: Named Mutex (`Local\\DevDesk_<sha256>`) via `ctypes` kernel32.
  Automatically released by the OS if the backend process terminates unexpectedly.
- POSIX fallback: `fcntl.flock` on `<data_dir>/devdesk.instance.lock`.

Instance metadata (`devdesk.instance.json`) stores a per-instance random nonce and
a hash of the resolved data directory. Reusing an existing instance requires
`/api/health` to match both `instance_nonce` (constant-time) and `data_dir_hash`,
so a generic `app == "DevDesk"` response is never trusted alone.
"""

from __future__ import annotations

import ctypes
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import APP_NAME, APP_VERSION, DEFAULT_DATA_DIR, HOST

DEFAULT_INSTANCE_FILE = DEFAULT_DATA_DIR / "devdesk.instance.json"
ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0 = 0
WAIT_ABANDONED = 0x00000080


def hash_data_dir(data_dir: Path) -> str:
    """Return a stable SHA-256 prefix for a resolved data directory path (Unicode-safe)."""
    resolved = str(data_dir.resolve())
    if os.name == "nt":
        resolved = resolved.casefold()
    return hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:24]


def generate_instance_nonce() -> str:
    return secrets.token_hex(16)


class SingleInstanceLock:
    """Process-lifetime OS lock scoped to a DevDesk data directory."""

    def __init__(self, data_dir: Path = DEFAULT_DATA_DIR) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir_hash = hash_data_dir(self.data_dir)
        self.acquired = False
        self._handle: int | None = None
        self._lock_fp: Any = None
        self._mutex_name = f"Local\\DevDesk_{self.data_dir_hash}"

    def acquire(self) -> bool:
        """Attempt to acquire the lock without blocking. Returns True if acquired."""
        if self.acquired:
            return True
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            return self._acquire_windows_mutex()
        return self._acquire_posix_flock()

    def _acquire_windows_mutex(self) -> bool:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.WaitForSingleObject.restype = ctypes.c_uint32
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_bool

        handle = kernel32.CreateMutexW(None, False, self._mutex_name)
        if not handle:
            return False
        # Wait 0ms: acquires if free OR abandoned (previous owner crashed)
        wait_res = kernel32.WaitForSingleObject(handle, 0)
        if wait_res in (WAIT_OBJECT_0, WAIT_ABANDONED):
            self._handle = int(handle)
            self.acquired = True
            return True
        kernel32.CloseHandle(handle)
        return False

    def _acquire_posix_flock(self) -> bool:
        import fcntl  # type: ignore

        lock_path = self.data_dir / "devdesk.instance.lock"
        fp = open(lock_path, "a+", encoding="utf-8")
        try:
            fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fp.close()
            return False
        self._lock_fp = fp
        self.acquired = True
        return True

    def release(self) -> None:
        if not self.acquired:
            return
        if os.name == "nt" and self._handle is not None:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.ReleaseMutex.argtypes = [ctypes.c_void_p]
            kernel32.ReleaseMutex.restype = ctypes.c_bool
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle.restype = ctypes.c_bool
            try:
                kernel32.ReleaseMutex(ctypes.c_void_p(self._handle))
            finally:
                kernel32.CloseHandle(ctypes.c_void_p(self._handle))
                self._handle = None
        elif self._lock_fp is not None:
            try:
                self._lock_fp.close()
            finally:
                self._lock_fp = None
        self.acquired = False

    def __enter__(self) -> "SingleInstanceLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


def verify_devdesk_health(
    port: int,
    timeout: float = 0.8,
    *,
    expected_nonce: str | None = None,
    expected_data_dir_hash: str | None = None,
) -> dict[str, Any] | None:
    """Return health payload only if localhost:port responds as a verified DevDesk server."""
    if not port or port <= 0 or port > 65535:
        return None
    url = f"http://{HOST}:{port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if not (isinstance(data, dict) and data.get("app") == APP_NAME and data.get("status") == "ok"):
                return None
            if expected_nonce:
                actual_nonce = str(data.get("instance_nonce") or "")
                if not actual_nonce or not hmac.compare_digest(actual_nonce, expected_nonce):
                    return None
            if expected_data_dir_hash:
                actual_hash = str(data.get("data_dir_hash") or "")
                if not actual_hash or not hmac.compare_digest(actual_hash, expected_data_dir_hash):
                    return None
            return data
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def read_instance_file(path: Path = DEFAULT_INSTANCE_FILE) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def detect_existing_instance(
    path: Path = DEFAULT_INSTANCE_FILE,
    *,
    expected_data_dir_hash: str | None = None,
    require_nonce: bool = True,
) -> dict[str, Any] | None:
    """Return active verified instance info, or clear stale metadata file and return None."""
    meta = read_instance_file(path)
    if not meta:
        return None
    try:
        port = int(meta.get("port", 0))
    except (TypeError, ValueError):
        clear_instance_file(path)
        return None
    nonce = str(meta.get("instance_nonce") or "")
    meta_hash = str(meta.get("data_dir_hash") or "")
    if require_nonce and not nonce:
        # Refuse to trust legacy/unauthenticated metadata without an instance nonce
        clear_instance_file(path)
        return None
    target_hash = expected_data_dir_hash or meta_hash or None
    if expected_data_dir_hash and meta_hash and not hmac.compare_digest(expected_data_dir_hash, meta_hash):
        clear_instance_file(path)
        return None
    health = verify_devdesk_health(
        port,
        expected_nonce=nonce if nonce else None,
        expected_data_dir_hash=target_hash,
    )
    if health:
        return {
            "port": port,
            "url": f"http://{HOST}:{port}",
            "pid": meta.get("pid"),
            "instance_nonce": nonce,
            "data_dir_hash": meta_hash,
            "health": health,
        }
    # Stale metadata — remove safely without touching any process
    clear_instance_file(path)
    return None


def write_instance_file(
    port: int,
    path: Path = DEFAULT_INSTANCE_FILE,
    *,
    instance_nonce: str | None = None,
    data_dir_hash: str | None = None,
) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    nonce = instance_nonce or generate_instance_nonce()
    dd_hash = data_dir_hash or hash_data_dir(path.parent)
    payload = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "pid": os.getpid(),
        "host": HOST,
        "port": int(port),
        "instance_nonce": nonce,
        "data_dir_hash": dd_hash,
        "started_at": time.time(),
    }
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)
    return payload


def clear_instance_file(path: Path = DEFAULT_INSTANCE_FILE) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass
