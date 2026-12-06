# Mem Reduct for Linux

Mem Reduct for Linux monitors system memory and clears kernel caches on Linux, modeled after Henry++'s Windows utility [Mem Reduct](https://github.com/henrypp/memreduct). It works with cgroups v2 on Wayland compositors (Hyprland, Sway, GNOME, KDE) and X11.

## How it works

The GUI and CLI read `/proc/meminfo` once per second to track physical RAM, page cache, buffers, reclaimable slab (`SReclaimable`), dirty pages, and swap usage. Triggering a clean flushes dirty buffers with `sync()`, drops selected kernel caches through `/proc/sys/vm/drop_caches`, compacts memory zones (`/proc/sys/vm/compact_memory`) when enabled, and reclaims cold process pages via `/sys/fs/cgroup/memory.reclaim` without killing running apps.

The 376px PyQt6 window shows live RAM, cache, and swap usage with a stacked allocation bar, collapsible drawers for the top 5 processes by RSS and auto-clean rules, and a 64x64 `StatusNotifierItem` tray icon that turns amber at 70% usage and red at 90%.

When run in daemon mode (`memreduct daemon`), it watches RAM usage against a percentage threshold with a cooldown timer, runs optional interval cleanups, and sends desktop notifications via `notify-send`.

## Installation

### Arch Linux (AUR)

```bash
yay -S memreduct-linux
# or
paru -S memreduct-linux
```

### Debian and Ubuntu (`.deb`)

Download the latest `.deb` from [GitHub Releases](https://github.com/fgohako/memreduct-linux/releases):

```bash
sudo apt install ./memreduct-linux_*.deb
```

### Fedora and openSUSE (`.rpm`)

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

Requires Python 3.10 or newer and PyQt6 (`python-pyqt6` on Arch, `python3-pyqt6` on Debian/Fedora):

```bash
git clone https://github.com/fgohako/memreduct-linux.git
cd memreduct-linux
./install.sh
```

## Usage

View current memory statistics:

```bash
memreduct status
# or
memreduct
```

Clean memory caches and working sets:

```bash
# Clean page cache, slab, cgroup working sets, and dirty buffers
memreduct clean

# Clean specific targets
memreduct clean --pagecache
memreduct clean --slab
memreduct clean --compact

# Flush dirty buffers only (no root required)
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
# Clean when RAM reaches 85% or every 30 minutes
memreduct daemon --threshold 85 --interval 30 --cooldown 30
```

## Privileged helper setup

Dropping system caches and writing to `/sys/fs/cgroup/memory.reclaim` require root privileges. The `.deb`, `.rpm`, and AUR packages install `/usr/bin/memreduct-helper` and its Polkit policy automatically. For source installs, `bin/memreduct-helper` checks arguments so only cache drops, cgroup reclaim, compaction, and KSM writes are allowed.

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

To monitor memory and auto-clean at login:

```bash
# If installed via .deb, .rpm, or AUR:
systemctl --user enable --now memreduct.service

# If installed from source:
mkdir -p ~/.config/systemd/user/
cp memreduct.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now memreduct.service
```

## Waybar integration

Mem Reduct registers a `StatusNotifierItem` tray icon, so Waybar displays it when the `tray` module is enabled in `~/.config/waybar/config`:

```json
"modules-right": [
    "tray"
]
```

## Windows NT and Linux mapping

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
