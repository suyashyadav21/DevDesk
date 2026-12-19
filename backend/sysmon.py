"""Lightweight Windows System Monitor using stdlib ctypes + optional nvidia-smi.

Fixes 64-bit HANDLE truncation for GetProcessMemoryInfo (uses wintypes.HANDLE
argtypes/restype and K32GetProcessMemoryInfo fallback). Never installs tools,
never fabricates unavailable metrics, and uses bounded timeouts.
"""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
import time
from ctypes import wintypes
from typing import Any

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_last_cpu_sample: tuple[int, int, int] | None = None
_last_proc_sample: tuple[float, float] | None = None
_gpu_cache: dict[str, Any] = {"ts": 0.0, "data": None, "refreshing": False}
_hw_info_cache: dict[str, Any] | None = None


def _get_hardware_info() -> dict[str, Any]:
    global _hw_info_cache
    if _hw_info_cache is not None:
        return _hw_info_cache
    mem = _get_memory_windows()
    _hw_info_cache = {
        "os": f"{platform.system()} {platform.release()}".strip(),
        "os_version": platform.version(),
        "architecture": platform.machine() or "Unknown",
        "cpu_cores": os.cpu_count() or None,
        "python_version": platform.python_version(),
        "total_ram_bytes": mem["total_bytes"] if mem else None,
    }
    return _hw_info_cache


def _get_memory_windows() -> dict[str, Any] | None:
    if os.name != "nt":
        return None
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", wintypes.DWORD),
                ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        fn = ctypes.windll.kernel32.GlobalMemoryStatusEx
        fn.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
        fn.restype = wintypes.BOOL
        if not fn(ctypes.byref(mem)):
            return None
        used = mem.ullTotalPhys - mem.ullAvailPhys
        return {
            "total_bytes": int(mem.ullTotalPhys),
            "used_bytes": int(used),
            "available_bytes": int(mem.ullAvailPhys),
            "percent": float(mem.dwMemoryLoad),
        }
    except Exception:
        return None


def _get_cpu_percent_windows() -> float | None:
    global _last_cpu_sample
    if os.name != "nt":
        return None
    try:
        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        def to_int(ft: FILETIME) -> int:
            return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

        idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
        fn = ctypes.windll.kernel32.GetSystemTimes
        fn.argtypes = [ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME)]
        fn.restype = wintypes.BOOL
        if not fn(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        cur = (to_int(idle), to_int(kernel), to_int(user))
        prev = _last_cpu_sample
        _last_cpu_sample = cur
        if prev is None:
            return None
        d_idle = cur[0] - prev[0]
        d_total = (cur[1] - prev[1]) + (cur[2] - prev[2])
        if d_total <= 0:
            return None
        busy = max(0.0, min(100.0, (1.0 - (d_idle / d_total)) * 100.0))
        return round(busy, 1)
    except Exception:
        return None


def _get_uptime_windows() -> int | None:
    if os.name != "nt":
        return None
    try:
        fn = ctypes.windll.kernel32.GetTickCount64
        fn.argtypes = []
        fn.restype = ctypes.c_ulonglong
        return int(fn() // 1000)
    except Exception:
        return None


def _get_battery_windows() -> dict[str, Any] | None:
    if os.name != "nt":
        return None
    try:
        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_ubyte),
                ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte),
                ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", wintypes.DWORD),
                ("BatteryFullLifeTime", wintypes.DWORD),
            ]

        sps = SYSTEM_POWER_STATUS()
        fn = ctypes.windll.kernel32.GetSystemPowerStatus
        fn.argtypes = [ctypes.POINTER(SYSTEM_POWER_STATUS)]
        fn.restype = wintypes.BOOL
        if not fn(ctypes.byref(sps)):
            return None
        if sps.BatteryFlag == 128:
            return {"present": False}
        pct = int(sps.BatteryLifePercent) if sps.BatteryLifePercent <= 100 else None
        return {
            "present": True,
            "percent": pct,
            "charging": sps.ACLineStatus == 1,
        }
    except Exception:
        return None


def _get_process_memory() -> int | None:
    """Read current Python process WorkingSetSize safely on 64-bit Windows."""
    if os.name != "nt":
        return None
    try:
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.windll.kernel32
        get_proc = kernel32.GetCurrentProcess
        get_proc.argtypes = []
        get_proc.restype = wintypes.HANDLE
        handle = get_proc()

        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)

        # Prefer K32GetProcessMemoryInfo (always available on Win 7+/10/11)
        fn = getattr(kernel32, "K32GetProcessMemoryInfo", None)
        if fn is None:
            fn = ctypes.windll.psapi.GetProcessMemoryInfo
        fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
        fn.restype = wintypes.BOOL
        if fn(handle, ctypes.byref(pmc), pmc.cb):
            return int(pmc.WorkingSetSize)
    except Exception:
        return None
    return None


def _get_process_cpu_percent() -> float | None:
    global _last_proc_sample
    now_wall = time.monotonic()
    cur_proc = time.process_time()
    prev = _last_proc_sample
    _last_proc_sample = (now_wall, cur_proc)
    if prev is None:
        return None
    dt_wall = now_wall - prev[0]
    if dt_wall <= 0.1:
        return None
    cores = max(1, os.cpu_count() or 1)
    pct = ((cur_proc - prev[1]) / (dt_wall * cores)) * 100.0
    return round(max(0.0, min(100.0, pct)), 2)


def _refresh_gpu_background() -> None:
    import threading

    def worker() -> None:
        try:
            exe = shutil.which("nvidia-smi")
            if not exe:
                _gpu_cache.update({"ts": time.time(), "data": None})
                return
            proc = subprocess.run(
                [exe, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                shell=False,
                capture_output=True,
                text=True,
                timeout=2,
                creationflags=CREATE_NO_WINDOW,
            )
            data = None
            if proc.returncode == 0 and proc.stdout.strip():
                parts = [p.strip() for p in proc.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 4:
                    temp_val = None
                    if len(parts) >= 5:
                        try:
                            temp_val = float(parts[4])
                        except ValueError:
                            temp_val = None
                    data = {
                        "name": parts[0],
                        "utilization_percent": float(parts[1]),
                        "memory_used_mb": float(parts[2]),
                        "memory_total_mb": float(parts[3]),
                        "temperature_c": temp_val,
                    }
            _gpu_cache.update({"ts": time.time(), "data": data})
        except Exception:
            _gpu_cache.update({"ts": time.time(), "data": None})
        finally:
            _gpu_cache["refreshing"] = False

    if not _gpu_cache.get("refreshing"):
        _gpu_cache["refreshing"] = True
        threading.Thread(target=worker, daemon=True).start()


def _get_nvidia_gpu() -> dict[str, Any] | None:
    """Return cached GPU metrics immediately; refresh in background if stale."""
    now = time.time()
    if now - _gpu_cache["ts"] >= 4.0:
        _refresh_gpu_background()
    return _gpu_cache["data"]


def get_system_snapshot(drive_path: str = "C:\\", *, include_gpu: bool = True) -> dict[str, Any]:
    disk = None
    try:
        usage = shutil.disk_usage(drive_path)
        disk = {
            "path": drive_path,
            "total_bytes": int(usage.total),
            "used_bytes": int(usage.used),
            "free_bytes": int(usage.free),
            "percent": round((usage.used / usage.total) * 100.0, 1) if usage.total else 0.0,
        }
    except OSError:
        disk = None

    return {
        "timestamp": time.time(),
        "cpu_percent": _get_cpu_percent_windows(),
        "memory": _get_memory_windows(),
        "disk": disk,
        "battery": _get_battery_windows(),
        "uptime_sec": _get_uptime_windows(),
        "devdesk_memory_bytes": _get_process_memory(),
        "devdesk_cpu_percent": _get_process_cpu_percent(),
        "gpu": _get_nvidia_gpu() if include_gpu else None,
        "hardware": _get_hardware_info(),
    }
