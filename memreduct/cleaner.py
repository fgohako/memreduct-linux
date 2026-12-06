"""Cleanup engine for Linux memory management."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Flag, auto
from typing import List, Tuple
import os
import shutil
import signal
import subprocess
import time

from memreduct.core import MemoryMetrics, get_memory_info, format_bytes

def terminate_process(pid: int, force: bool = False) -> tuple[bool, str]:
    """Terminate a process by PID. First sends SIGTERM, or SIGKILL if force=True."""
    if pid <= 1:
        return False, "Cannot terminate system init process"
    if pid == os.getpid():
        return False, "Cannot terminate self"
    try:
        sig = signal.SIGKILL if force else signal.SIGTERM
        os.kill(pid, sig)
        return True, f"Sent signal {sig.name} to PID {pid}"
    except ProcessLookupError:
        return True, f"Process {pid} already exited"
    except PermissionError:
        return False, f"Permission denied to terminate PID {pid} (requires root)"
    except Exception as e:
        return False, str(e)

class CleanTarget(Flag):
    NONE = 0
    SYNC = auto()           # Flush dirty pages (like MemReduct Modified List)
    PAGECACHE = auto()      # Drop page cache (like MemReduct Standby List)
    SLAB = auto()           # Drop dentries and inodes (like Registry/File cache)
    CGROUP_RECLAIM = auto() # Proactive working set reclaim via cgroups v2 (Working Sets)
    COMPACT = auto()        # Memory compaction
    KSM = auto()            # Kernel Samepage Merging (Combine Memory Lists)

# Convenience bundles
CleanTarget.ALL_CACHES = CleanTarget.PAGECACHE | CleanTarget.SLAB
CleanTarget.ALL = (
    CleanTarget.SYNC | 
    CleanTarget.PAGECACHE | 
    CleanTarget.SLAB | 
    CleanTarget.CGROUP_RECLAIM | 
    CleanTarget.COMPACT
)

@dataclass
class CleanResult:
    success: bool
    bytes_freed: int
    before: MemoryMetrics
    after: MemoryMetrics
    targets_run: List[CleanTarget] = field(default_factory=list)
    message: str = ""

    def summary(self) -> str:
        freed_str = format_bytes(max(0, self.bytes_freed))
        if self.success:
            return (
                f"Cleaned {freed_str}\n"
                f"Free RAM: {format_bytes(self.before.free_bytes)} -> {format_bytes(self.after.free_bytes)} "
                f"(Reclaimable cache: {format_bytes(self.before.total_reclaimable_cache_bytes)} -> {format_bytes(self.after.total_reclaimable_cache_bytes)})"
            )
        return f"Cleanup failed: {self.message}"

class MemoryCleaner:
    def __init__(self, allow_elevation: bool = True, helper_path: str | None = None):
        self.allow_elevation = allow_elevation
        # Default helper location search order
        self.helper_path = helper_path or self._find_helper()

    def _find_helper(self) -> str | None:
        """Find the privileged helper script if installed or in local bin."""
        candidates = [
            "/usr/bin/memreduct-helper",
            "/usr/local/bin/memreduct-helper",
        ]
        # Root/pkexec cannot execute binaries inside a user-owned FUSE AppImage mount;
        # skipping the bundled helper lets _execute_privileged use its inline pkexec fallback.
        if not os.environ.get("APPIMAGE"):
            candidates.append(
                os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "bin", "memreduct-helper"))
            )
        for path in candidates:
            if os.path.exists(path) and os.access(path, os.X_OK):
                return path
        return None

    def clean(self, targets: List[CleanTarget] | CleanTarget | None = None, reclaim_mb: int = 512) -> CleanResult:
        """Execute memory cleanup for specified targets and measure before/after delta."""
        if targets is None:
            active_targets = [
                CleanTarget.SYNC, 
                CleanTarget.PAGECACHE, 
                CleanTarget.SLAB, 
                CleanTarget.CGROUP_RECLAIM, 
                CleanTarget.COMPACT
            ]
        elif isinstance(targets, CleanTarget):
            active_targets = [t for t in CleanTarget if t in targets and t != CleanTarget.NONE]
        else:
            active_targets = list(targets)

        before = get_memory_info()

        # Adaptive reclaim: if reclaim_mb <= 0 or not specified, size dynamically
        effective_reclaim_mb = reclaim_mb
        if effective_reclaim_mb <= 0:
            rec_mb = int(before.total_reclaimable_cache_bytes / (1024 * 1024) * 0.5)
            effective_reclaim_mb = max(256, min(2048, rec_mb))

        # Step 1: Always flush dirty file buffers first (unprivileged, native sync)
        if CleanTarget.SYNC in active_targets:
            try:
                os.sync()
            except Exception:
                pass

        # Step 2: Determine if privileged targets are requested
        privileged_targets = [
            t for t in active_targets 
            if t in (CleanTarget.PAGECACHE, CleanTarget.SLAB, CleanTarget.CGROUP_RECLAIM, CleanTarget.COMPACT, CleanTarget.KSM)
        ]

        success = True
        err_msg = ""

        if privileged_targets:
            if os.geteuid() == 0:
                success, err_msg = self._execute_direct(privileged_targets, effective_reclaim_mb)
            elif self.allow_elevation:
                success, err_msg = self._execute_privileged(privileged_targets, effective_reclaim_mb)
            else:
                success = False
                err_msg = "Privilege required for system cache dropping and cgroup memory reclamation."

        # Brief pause to let kernel counters update
        time.sleep(0.05)
        after = get_memory_info()
        
        # In Linux, dropping pagecache & slab moves memory directly into free_bytes.
        # cgroup reclamation moves cold process working sets into free_bytes or swap.
        free_surge = max(0, after.free_bytes - before.free_bytes)
        cache_reclaimed = max(0, before.total_reclaimable_cache_bytes - after.total_reclaimable_cache_bytes)
        used_drop = max(0, before.used_bytes - after.used_bytes)
        bytes_freed = max(free_surge, cache_reclaimed, used_drop)

        return CleanResult(
            success=success,
            bytes_freed=bytes_freed,
            before=before,
            after=after,
            targets_run=active_targets,
            message=err_msg or ("Success" if success else "Failed")
        )

    def _execute_direct(self, targets: List[CleanTarget], reclaim_mb: int) -> Tuple[bool, str]:
        """Execute kernel operations directly (when running as root)."""
        errors = []
        
        # Drop caches
        drop_val = 0
        if CleanTarget.PAGECACHE in targets and CleanTarget.SLAB in targets:
            drop_val = 3
        elif CleanTarget.PAGECACHE in targets:
            drop_val = 1
        elif CleanTarget.SLAB in targets:
            drop_val = 2

        if drop_val > 0:
            try:
                with open("/proc/sys/vm/drop_caches", "w") as f:
                    f.write(str(drop_val))
            except Exception as e:
                errors.append(f"drop_caches: {e}")

        # cgroups v2 proactive reclamation
        if CleanTarget.CGROUP_RECLAIM in targets:
            cgroup_reclaim_path = "/sys/fs/cgroup/memory.reclaim"
            if os.path.exists(cgroup_reclaim_path):
                try:
                    reclaim_bytes = reclaim_mb * 1024 * 1024
                    with open(cgroup_reclaim_path, "w") as f:
                        f.write(str(reclaim_bytes))
                except Exception as e:
                    errors.append(f"memory.reclaim: {e}")

        # Memory compaction
        if CleanTarget.COMPACT in targets:
            compact_path = "/proc/sys/vm/compact_memory"
            if os.path.exists(compact_path):
                try:
                    with open(compact_path, "w") as f:
                        f.write("1")
                except Exception as e:
                    errors.append(f"compact_memory: {e}")

        # KSM run
        if CleanTarget.KSM in targets:
            ksm_path = "/sys/kernel/mm/ksm/run"
            if os.path.exists(ksm_path):
                try:
                    with open(ksm_path, "w") as f:
                        f.write("1")
                except Exception as e:
                    errors.append(f"ksm: {e}")

        return (len(errors) == 0, "; ".join(errors))

    def _execute_privileged(self, targets: List[CleanTarget], reclaim_mb: int) -> Tuple[bool, str]:
        """Execute kernel operations via privileged helper (Polkit / sudo)."""
        args = []
        if CleanTarget.PAGECACHE in targets and CleanTarget.SLAB in targets:
            args.append("--drop-all")
        elif CleanTarget.PAGECACHE in targets:
            args.append("--drop-pagecache")
        elif CleanTarget.SLAB in targets:
            args.append("--drop-slab")

        if CleanTarget.CGROUP_RECLAIM in targets:
            args.extend(["--reclaim-mb", str(reclaim_mb)])

        if CleanTarget.COMPACT in targets:
            args.append("--compact")

        if CleanTarget.KSM in targets:
            args.append("--ksm")

        # 1. Try helper via sudo -n or pkexec if available
        helper = self.helper_path or shutil.which("memreduct-helper")

        sudo_cmd = shutil.which("sudo")
        pkexec_cmd = shutil.which("pkexec")

        sudo_candidates = []
        for candidate in (helper, "/usr/bin/memreduct-helper", "/usr/local/bin/memreduct-helper"):
            if candidate and os.path.exists(candidate):
                abs_candidate = os.path.abspath(candidate)
                if abs_candidate not in sudo_candidates:
                    sudo_candidates.append(abs_candidate)

        if sudo_cmd:
            for candidate in sudo_candidates:
                try:
                    ret = subprocess.run([sudo_cmd, "-n", candidate] + args, capture_output=True, text=True, timeout=15)
                    if ret.returncode == 0:
                        return (True, "")
                except (subprocess.TimeoutExpired, Exception):
                    pass

        if helper and os.path.exists(helper):
            # Then pkexec
            if pkexec_cmd:
                try:
                    ret = subprocess.run([pkexec_cmd, helper] + args, capture_output=True, text=True, timeout=30)
                    if ret.returncode == 0:
                        return (True, "")
                    return (False, ret.stderr.strip() or "Polkit authorization cancelled")
                except subprocess.TimeoutExpired:
                    return (False, "Authorization timed out")
                except Exception as e:
                    return (False, str(e))
        else:
            # Inline commands via sudo or pkexec
            cmd_str = []
            if CleanTarget.PAGECACHE in targets and CleanTarget.SLAB in targets:
                cmd_str.append("echo 3 > /proc/sys/vm/drop_caches")
            elif CleanTarget.PAGECACHE in targets:
                cmd_str.append("echo 1 > /proc/sys/vm/drop_caches")
            elif CleanTarget.SLAB in targets:
                cmd_str.append("echo 2 > /proc/sys/vm/drop_caches")

            if CleanTarget.CGROUP_RECLAIM in targets and os.path.exists("/sys/fs/cgroup/memory.reclaim"):
                cmd_str.append(f"echo {reclaim_mb * 1024 * 1024} > /sys/fs/cgroup/memory.reclaim")

            if CleanTarget.COMPACT in targets and os.path.exists("/proc/sys/vm/compact_memory"):
                cmd_str.append("echo 1 > /proc/sys/vm/compact_memory")

            if CleanTarget.KSM in targets and os.path.exists("/sys/kernel/mm/ksm/run"):
                cmd_str.append("echo 1 > /sys/kernel/mm/ksm/run")

            full_script = " && ".join(cmd_str)
            if sudo_cmd:
                try:
                    ret = subprocess.run([sudo_cmd, "-n", "sh", "-c", full_script], capture_output=True, text=True, timeout=15)
                    if ret.returncode == 0:
                        return (True, "")
                except (subprocess.TimeoutExpired, Exception):
                    pass
            if pkexec_cmd:
                try:
                    ret = subprocess.run([pkexec_cmd, "sh", "-c", full_script], capture_output=True, text=True, timeout=30)
                    if ret.returncode == 0:
                        return (True, "")
                    return (False, ret.stderr.strip() or "Authorization cancelled")
                except subprocess.TimeoutExpired:
                    return (False, "Authorization timed out")
                except Exception as e:
                    return (False, str(e))

        return (False, "Privilege required. Run as root or install memreduct-helper.")
