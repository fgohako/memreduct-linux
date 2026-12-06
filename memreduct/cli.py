"""Command line interface and daemon for Mem Reduct on Arch Linux."""

from __future__ import annotations
import argparse
import os
import shutil
import subprocess
import sys
import time

from memreduct.core import get_memory_info, format_bytes, get_status_level
from memreduct.cleaner import MemoryCleaner, CleanTarget

def send_notification(title: str, body: str, urgency: str = "normal") -> None:
    """Send a desktop notification via notify-send if available."""
    notify_bin = shutil.which("notify-send")
    if notify_bin:
        try:
            subprocess.run([
                notify_bin,
                "-a", "Mem Reduct",
                "-u", urgency,
                "-i", "memreduct",
                title,
                body
            ], check=False, timeout=2)
        except Exception:
            pass

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memreduct",
        description="Mem Reduct: memory monitor and cache cleaner for Arch Linux"
    )
    subparsers = parser.add_subparsers(dest="command")
    parser.set_defaults(command="status")

    # Status command
    subparsers.add_parser("status", help="Show current system memory statistics")

    # Clean command
    clean_p = subparsers.add_parser("clean", help="Clean memory caches and working sets")
    clean_p.add_argument("--all", action="store_true", default=True, help="Clean all caches (default)")
    clean_p.add_argument("--pagecache", action="store_true", help="Drop pagecache only")
    clean_p.add_argument("--slab", action="store_true", help="Drop slab/dentries/inodes only")
    clean_p.add_argument("--sync-only", action="store_true", help="Flush dirty buffers only (unprivileged)")
    clean_p.add_argument("--compact", action="store_true", help="Compact memory zones")
    clean_p.add_argument("--reclaim-mb", type=int, default=1024, help="Proactive cgroup reclaim in MB (default: 1024)")
    clean_p.add_argument("--no-elevation", action="store_true", help="Do not prompt for sudo/pkexec")
    clean_p.add_argument("--notify", action="store_true", default=True, help="Show desktop notification")
    clean_p.add_argument("--quiet", action="store_true", help="Suppress console output")

    # Daemon command
    daemon_p = subparsers.add_parser("daemon", help="Run background monitor with auto-cleanup")
    daemon_p.add_argument("--threshold", type=float, default=85.0, help="Clean when RAM percent >= X (default: 85)")
    daemon_p.add_argument("--interval", type=int, default=0, help="Clean every N minutes (0 = disabled)")
    daemon_p.add_argument("--cooldown", type=int, default=30, help="Minimum seconds between threshold cleans (default: 30)")
    daemon_p.add_argument("--reclaim-mb", type=int, default=1024, help="Cgroups reclaim size in MB (default: 1024)")
    daemon_p.add_argument("--no-notify", action="store_true", help="Disable desktop notifications")

    # GUI / Tray command
    subparsers.add_parser("gui", help="Launch the GUI control window")
    subparsers.add_parser("tray", help="Launch system tray icon (StatusNotifierItem)")
    subparsers.add_parser("stop", help="Stop running Mem Reduct background/tray instances")

    return parser

def run_status() -> None:
    m = get_memory_info()
    level = get_status_level(m.used_percent)
    
    # ANSI color codes
    colors = {
        "normal": "\033[92m",   # Green
        "warning": "\033[93m",  # Yellow
        "danger": "\033[91m",   # Red
        "bold": "\033[1m",
        "cyan": "\033[96m",
        "reset": "\033[0m"
    }

    c_level = colors.get(level, colors["normal"])
    is_root = os.geteuid() == 0

    print(f"{colors['bold']}Mem Reduct status (Arch Linux){colors['reset']}")
    print(f"Privilege: {'root' if is_root else 'user (helper/Polkit supported)'}")
    print()
    print(f"{colors['bold']}Physical Memory:{colors['reset']}")
    print(f"  Used:       {c_level}{format_bytes(m.used_bytes)} ({m.used_percent:.1f}%){colors['reset']}")
    print(f"  Available:  {format_bytes(m.available_bytes)}")
    print(f"  Free:       {format_bytes(m.free_bytes)}")
    print(f"  Total:      {format_bytes(m.total_bytes)}")
    print()
    print(f"{colors['bold']}System Caches (Reclaimable):{colors['reset']}")
    print(f"  Page Cache: {format_bytes(m.cached_bytes)}")
    print(f"  Buffers:    {format_bytes(m.buffers_bytes)}")
    print(f"  Slab (rec): {format_bytes(m.slab_reclaimable_bytes)}")
    print(f"  Total Rec:  {colors['cyan']}{format_bytes(m.total_reclaimable_cache_bytes)}{colors['reset']}")
    print(f"  Dirty:      {format_bytes(m.dirty_bytes)}")
    print()
    print(f"{colors['bold']}Swap Space:{colors['reset']}")
    if m.swap_total_bytes > 0:
        print(f"  Used:       {format_bytes(m.swap_used_bytes)} ({m.swap_used_percent:.1f}%)")
        print(f"  Free:       {format_bytes(m.swap_free_bytes)}")
        print(f"  Total:      {format_bytes(m.swap_total_bytes)}")
    else:
        print("  Swap is disabled on this system.")

def run_clean(args) -> int:
    targets = [CleanTarget.SYNC]
    if args.sync_only:
        pass
    elif args.pagecache and not args.slab:
        targets.append(CleanTarget.PAGECACHE)
    elif args.slab and not args.pagecache:
        targets.append(CleanTarget.SLAB)
    else:
        targets.extend([CleanTarget.PAGECACHE, CleanTarget.SLAB, CleanTarget.CGROUP_RECLAIM])

    if args.compact and not args.sync_only:
        targets.append(CleanTarget.COMPACT)

    cleaner = MemoryCleaner(allow_elevation=not args.no_elevation)
    result = cleaner.clean(targets=targets, reclaim_mb=args.reclaim_mb)

    if not args.quiet:
        if result.success:
            print(f"\033[92m[SUCCESS]\033[0m {result.summary()}")
        else:
            print(f"\033[91m[ERROR]\033[0m {result.message}")

    if args.notify:
        title = "Mem Reduct: Memory Cleaned" if result.success else "Mem Reduct: Cleanup Notice"
        send_notification(title, result.summary() if result.success else result.message)

    return 0 if result.success else 1

def run_daemon(args) -> None:
    print(f"Starting Mem Reduct Daemon...")
    print(f"  Threshold Trigger: >= {args.threshold:.1f}% RAM")
    if args.interval > 0:
        print(f"  Interval Trigger:  Every {args.interval} minutes")
    print(f"  Cooldown:          {args.cooldown}s")
    print(f"Press Ctrl+C to stop.")

    cleaner = MemoryCleaner(allow_elevation=True)
    last_cleaned_time = 0.0

    try:
        while True:
            time.sleep(1.0)
            now = time.time()
            m = get_memory_info()

            should_clean = False
            reason = ""

            # Threshold check
            if m.used_percent >= args.threshold:
                if (now - last_cleaned_time) >= args.cooldown:
                    should_clean = True
                    reason = f"Usage reached {m.used_percent:.1f}% (threshold: {args.threshold}%)"

            # Interval check
            if not should_clean and args.interval > 0:
                if (now - last_cleaned_time) >= (args.interval * 60):
                    should_clean = True
                    reason = f"Interval timer elapsed ({args.interval}m)"

            if should_clean:
                print(f"[{time.strftime('%X')}] Triggering cleanup: {reason}")
                res = cleaner.clean(
                    targets=[CleanTarget.SYNC, CleanTarget.PAGECACHE, CleanTarget.SLAB, CleanTarget.CGROUP_RECLAIM],
                    reclaim_mb=args.reclaim_mb
                )
                last_cleaned_time = now
                print(f"[{time.strftime('%X')}] {res.summary()}")
                if not args.no_notify:
                    send_notification("Mem Reduct Auto-clean", res.summary())

    except KeyboardInterrupt:
        print("\nMem Reduct Daemon stopped.")

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    cmd = args.command or "status"

    if cmd == "status":
        run_status()
        return 0
    elif cmd == "clean":
        return run_clean(args)
    elif cmd == "daemon":
        run_daemon(args)
        return 0
    elif cmd in ("gui", "tray"):
        from memreduct.gui import launch_app
        return launch_app(start_in_tray=(cmd == "tray"))
    elif cmd == "stop":
        from PyQt6.QtCore import QCoreApplication
        qapp = QCoreApplication.instance()
        if qapp is None:
            qapp = QCoreApplication(["memreduct"])
        from memreduct.gui import send_instance_command
        if send_instance_command("quit"):
            print("Sent shutdown signal to running Mem Reduct instance.")
            return 0
        else:
            print("No active Mem Reduct GUI or tray instance found.")
            return 0
    else:
        parser.print_help()
        return 1

if __name__ == "__main__":
    sys.exit(main())
