"""Core system memory reader and metrics calculator for Linux / Arch."""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict
import os

@dataclass(frozen=True)
class MemoryMetrics:
    total_bytes: int
    free_bytes: int
    available_bytes: int
    used_bytes: int
    used_percent: float
    
    # Cache and Reclaimable regions (Windows Standby / File Cache equivalents)
    cached_bytes: int
    buffers_bytes: int
    slab_reclaimable_bytes: int
    dirty_bytes: int
    
    # Swap metrics (Windows Pagefile equivalent)
    swap_total_bytes: int
    swap_free_bytes: int
    swap_used_bytes: int
    swap_used_percent: float

    @property
    def total_reclaimable_cache_bytes(self) -> int:
        """Total memory that can be reclaimed by dropping pagecache and reclaimable slab."""
        return self.cached_bytes + self.buffers_bytes + self.slab_reclaimable_bytes

def get_memory_pressure(path: str = "/proc/pressure/memory") -> dict[str, float] | None:
    """Read memory pressure stall information (PSI) if supported by kernel."""
    if not os.path.exists(path):
        return None
    try:
        results = {}
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                kind = parts[0]
                for p in parts[1:]:
                    if "=" in p:
                        k, v = p.split("=", 1)
                        results[f"{kind}_{k}"] = float(v)
        return results
    except Exception:
        return None

@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    name: str
    rss_bytes: int
    is_user_owned: bool
    cmdline: str = ""

    @property
    def formatted_rss(self) -> str:
        return format_bytes(self.rss_bytes)

def get_top_processes(limit: int = 6) -> list[ProcessInfo]:
    """Return top memory consuming processes, skipping self."""
    my_uid = os.getuid()
    my_pid = os.getpid()
    procs = []
    try:
        for pid_str in os.listdir("/proc"):
            if not pid_str.isdigit():
                continue
            pid = int(pid_str)
            if pid == my_pid:
                continue
            try:
                st = os.stat(f"/proc/{pid}")
                is_mine = (st.st_uid == my_uid)
                with open(f"/proc/{pid}/statm", "r") as f:
                    parts = f.read().split()
                    rss_bytes = int(parts[1]) * 4096
                
                # Skip tiny processes (< 15 MB) to keep list meaningful
                if rss_bytes < 15 * 1024 * 1024:
                    continue

                with open(f"/proc/{pid}/comm", "r") as f:
                    comm = f.read().strip()
                
                cmdline = ""
                try:
                    with open(f"/proc/{pid}/cmdline", "rb") as f:
                        cmdline = f.read().decode("utf-8", errors="ignore").replace("\x00", " ").strip()
                except Exception:
                    pass

                procs.append(ProcessInfo(
                    pid=pid,
                    name=comm,
                    rss_bytes=rss_bytes,
                    is_user_owned=is_mine,
                    cmdline=cmdline
                ))
            except (IOError, OSError, IndexError, ValueError):
                pass

        procs.sort(key=lambda p: p.rss_bytes, reverse=True)
        return procs[:limit]
    except Exception:
        return []

def parse_meminfo_string(content: str) -> MemoryMetrics:
    """Parse raw /proc/meminfo text into a typed MemoryMetrics dataclass."""
    raw: Dict[str, int] = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.strip().split()
        if parts:
            try:
                # /proc/meminfo values are in kB unless specified otherwise
                val_kb = int(parts[0])
                raw[key] = val_kb * 1024
            except ValueError:
                continue

    total = raw.get("MemTotal", 0)
    free = raw.get("MemFree", 0)
    available = raw.get("MemAvailable", free)
    used = max(0, total - available)
    used_pct = (used / total * 100.0) if total > 0 else 0.0

    cached = raw.get("Cached", 0)
    buffers = raw.get("Buffers", 0)
    slab_rec = raw.get("SReclaimable", raw.get("KReclaimable", 0))
    dirty = raw.get("Dirty", 0)

    swap_total = raw.get("SwapTotal", 0)
    swap_free = raw.get("SwapFree", 0)
    swap_used = max(0, swap_total - swap_free)
    swap_used_pct = (swap_used / swap_total * 100.0) if swap_total > 0 else 0.0

    return MemoryMetrics(
        total_bytes=total,
        free_bytes=free,
        available_bytes=available,
        used_bytes=used,
        used_percent=used_pct,
        cached_bytes=cached,
        buffers_bytes=buffers,
        slab_reclaimable_bytes=slab_rec,
        dirty_bytes=dirty,
        swap_total_bytes=swap_total,
        swap_free_bytes=swap_free,
        swap_used_bytes=swap_used,
        swap_used_percent=swap_used_pct,
    )

def get_memory_info(path: str = "/proc/meminfo") -> MemoryMetrics:
    """Read and parse the current system memory metrics."""
    with open(path, "r", encoding="utf-8") as f:
        return parse_meminfo_string(f.read())

def format_bytes(bytes_count: int | float) -> str:
    """Format bytes count into human-readable string (KiB, MiB, GiB, TiB)."""
    if bytes_count < 0:
        return f"-{format_bytes(-bytes_count)}"
    units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
    val = float(bytes_count)
    unit_idx = 0
    while val >= 1024.0 and unit_idx < len(units) - 1:
        val /= 1024.0
        unit_idx += 1
    if unit_idx == 0:
        return f"{int(val)} {units[unit_idx]}"
    return f"{val:.2f} {units[unit_idx]}"

def get_status_level(percent: float, warning: float = 70.0, danger: float = 90.0) -> str:
    """Return 'normal', 'warning', or 'danger' depending on memory usage percentage."""
    if percent >= danger:
        return "danger"
    elif percent >= warning:
        return "warning"
    return "normal"
