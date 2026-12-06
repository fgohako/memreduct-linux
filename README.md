# Mem Reduct for Linux

A Linux memory monitor, cache cleaner, and working-set reclaimer with a PyQt6 GUI, Wayland/X11 system tray, CLI, and background daemon, modeled after Henry++'s Windows utility [Mem Reduct](https://github.com/henrypp/memreduct).

Mem Reduct targets modern Linux kernels with cgroups v2 and desktop environments including Wayland (Hyprland, Sway, GNOME, KDE) and X11.

## What it does

The GUI and CLI poll `/proc/meminfo` once per second to track physical RAM, page cache, buffers, reclaimable slab (`SReclaimable`), dirty pages, and swap usage. When you trigger a clean, Mem Reduct flushes dirty buffers with `sync()`, drops selected kernel caches via `/proc/sys/vm/drop_caches`, optionally compacts memory zones (`/proc/sys/vm/compact_memory`), and reclaims cold process pages via `/sys/fs/cgroup/memory.reclaim` without killing running apps.

The PyQt6 window uses a 376px matte-charcoal telemetry ledger (`DESIGN.md`) with a proportional memory allocation strip showing active usage alongside reclaimable cache, collapsible drawers for the top 5 processes by RSS and auto-clean rules, and a dynamic 64x64 `StatusNotifierItem` tray icon that changes color at 70% and 90% usage.

A standalone daemon mode (`memreduct daemon`) watches RAM usage against a percentage threshold with a cooldown guard, runs optional interval cleanups, and sends desktop notifications through `notify-send`.

## Installation

### Arch Linux (AUR)

```bash
yay -S memreduct-linux
# or
paru -S memreduct-linux
```

### Debian / Ubuntu (`.deb`)

Download the latest `.deb` from [GitHub Releases](https://github.com/fgohako/memreduct-linux/releases):

```bash
sudo apt install ./memreduct-linux_*.deb
```

### Fedora / RHEL / openSUSE (`.rpm`)

Download the latest `.rpm` from [GitHub Releases](https://github.com/fgohako/memreduct-linux/releases):

```bash
sudo dnf install ./memreduct-linux-*.rpm
```

### Portable AppImage

Download `MemReduct-*-x86_64.AppImage` from [GitHub Releases](https://github.com/fgohako/memreduct-linux/releases):

```bash
chmod +x MemReduct-*-x86_64.AppImage
./MemReduct-*-x86_64.AppImage
```

### From source

Requires Python 3.10+ and PyQt6 (`python-pyqt6` / `python3-pyqt6`):

```bash
git clone https://github.com/fgohako/memreduct-linux.git
cd memreduct-linux
./install.sh
```

## Quick start and CLI usage

View current memory statistics:

```bash
memreduct status
# or simply
memreduct
```

Clean memory caches and working sets:

```bash
# Clean all caches, cgroup working sets, and dirty buffers
memreduct clean

# Clean specific targets
memreduct clean --pagecache
memreduct clean --slab
memreduct clean --compact

# Flush dirty buffers only (unprivileged)
memreduct clean --sync-only
```

Launch the GUI or system tray:

```bash
memreduct gui
memreduct tray
memreduct stop
```

Run the background daemon:

```bash
# Auto-clean when RAM reaches 85% or every 30 minutes
memreduct daemon --threshold 85 --interval 30 --cooldown 30
```

## Privileged helper setup

Dropping system caches and writing to `/sys/fs/cgroup/memory.reclaim` require root privileges. Packages (`.deb`, `.rpm`, and AUR) install `/usr/bin/memreduct-helper` and its Polkit policy automatically. For source installs, `bin/memreduct-helper` strictly validates arguments so only cache drop, cgroup reclaim, compaction, and KSM writes are allowed.

Option A (Polkit policy):

```bash
sudo cp bin/memreduct-helper /usr/bin/
sudo cp bin/org.arch.memreduct.policy /usr/share/polkit-1/actions/
```

Option B (sudoers rule):

```bash
sudo cp bin/memreduct-helper /usr/bin/
echo "$USER ALL=(ALL) NOPASSWD: /usr/bin/memreduct-helper" | sudo tee /etc/sudoers.d/memreduct
```

## Background service

To monitor memory and auto-clean in the background at login:

```bash
# If installed via .deb / .rpm / AUR:
systemctl --user enable --now memreduct.service

# Or if installed from source:
mkdir -p ~/.config/systemd/user/
cp memreduct.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now memreduct.service
```

## Waybar integration

Mem Reduct registers a standard `StatusNotifierItem` tray icon, so Waybar displays it when the `tray` module is enabled in `~/.config/waybar/config`:

```json
"modules-right": [
    "tray"
]
```

## Windows NT vs Linux mechanisms

| Mem Reduct (Windows NT) | Windows kernel mechanism | Linux equivalent |
| :--- | :--- | :--- |
| Purge Standby List | `NtSetSystemInformation(..., MemoryPurgeStandbyList)` | `echo 1 > /proc/sys/vm/drop_caches` |
| Purge Inodes/Dentries | `NtSetSystemInformation(..., SystemRegistryReconciliation)` | `echo 2 > /proc/sys/vm/drop_caches` |
| Drop All Caches | Standby + File Cache + SReclaimable | `echo 3 > /proc/sys/vm/drop_caches` |
| Flush Modified List | `NtFlushBuffersFile()` + `MemoryFlushModifiedList` | `sync()` syscall |
| Empty Working Sets | `NtSetSystemInformation(..., MemoryEmptyWorkingSets)` | `echo [bytes] > /sys/fs/cgroup/memory.reclaim` |
| Memory Compaction | Handled implicitly by Windows MM | `echo 1 > /proc/sys/vm/compact_memory` |
| Memory Deduplication | `NtSetSystemInformation(..., SystemCombinePhysicalMemory)` | `echo 1 > /sys/kernel/mm/ksm/run` (KSM) |

## License

Licensed under the [GNU General Public License v3.0 or later](LICENSE) (`GPL-3.0-or-later`).
