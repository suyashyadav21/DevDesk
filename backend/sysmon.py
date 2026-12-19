"""Lightweight Windows System Monitor using stdlib ctypes + optional nvidia-smi.

Never installs tools, never fabricates unavailable metrics, and uses bounded
timeouts when checking optional GPU status.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import time
from typing import Any

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_last_cpu_sample: tuple[int, int, int] | None = None
_gpu_cache: dict[str, Any] = {"ts": 0.0, "data": None}


def _get_memory_windows() -> dict[str, Any] | None:
    if os.name != "nt":
        return None
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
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
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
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
            _fields_ = [("dwLowDateTime", ctypes.c_ulong), ("dwHighDateTime", ctypes.c_ulong)]

        def to_int(ft: FILETIME) -> int:
            return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

        idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        cur = (to_int(idle), to_int(kernel), to_int(user))
        prev = _last_cpu_sample
        _last_cpu_sample = cur
        if prev is None:
            # First sample has no delta yet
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
        ms = ctypes.windll.kernel32.GetTickCount64()
        return int(ms // 1000)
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
                ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong),
            ]

        sps = SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(sps)):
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
    if os.name != "nt":
        return None
    try:
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
            return int(pmc.WorkingSetSize)
    except Exception:
        return None
    return None


def _get_nvidia_gpu() -> dict[str, Any] | None:
    now = time.time()
    if now - _gpu_cache["ts"] < 4.0:
        return _gpu_cache["data"]

    exe = shutil.which("nvidia-smi")
    if not exe:
        _gpu_cache.update({"ts": now, "data": None})
        return None
    try:
        proc = subprocess.run(
            [
                exe,
                "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            shell=False,
            capture_output=True,
            text=True,
            timeout=2,
            creationflags=CREATE_NO_WINDOW,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            data = None
        else:
            line = proc.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 4:
                data = {
                    "name": parts[0],
                    "utilization_percent": float(parts[1]),
                    "memory_used_mb": float(parts[2]),
                    "memory_total_mb": float(parts[3]),
                }
            else:
                data = None
    except Exception:
        data = None
    _gpu_cache.update({"ts": now, "data": data})
    return data


def get_system_snapshot(drive_path: str = "C:\\") -> dict[str, Any]:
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
        "gpu": _get_nvidia_gpu(),
    }
