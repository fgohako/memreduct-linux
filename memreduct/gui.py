"""PyQt6 Telemetry Ledger GUI and Wayland System Tray for Mem Reduct on Arch Linux."""

from __future__ import annotations
import fcntl
import os
import sys
import tempfile
import time
from typing import List

from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QLocale, QSize
from PyQt6.QtGui import (
    QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
)
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton, QProgressBar,
    QSpinBox, QSystemTrayIcon, QVBoxLayout, QWidget, QLayout
)

from memreduct.core import (
    get_memory_info, format_bytes, get_status_level, MemoryMetrics,
    get_top_processes, ProcessInfo
)
from memreduct.cleaner import MemoryCleaner, CleanTarget, CleanResult, terminate_process
from memreduct.cli import send_notification

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
APP_ICON_PATH = os.path.join(ASSETS_DIR, "memreduct.svg")
CHECK_ICON_PATH = os.path.join(ASSETS_DIR, "check.svg").replace("\\", "/")
CHEVRON_UP_PATH = os.path.join(ASSETS_DIR, "chevron_up.svg").replace("\\", "/")
CHEVRON_DOWN_PATH = os.path.join(ASSETS_DIR, "chevron_down.svg").replace("\\", "/")

UI_FONT_STACK = '"Readex Pro", "Rubik", sans-serif'
MONO_FONT_STACK = '"JetBrainsMono NF", "Hack", monospace'

COLORS = {
    "bg": "#151618",
    "surface": "#1C1E22",
    "surface_hover": "#23262B",
    "track": "#25282E",
    "border": "#2E323A",
    "fg": "#EBEAE6",
    "muted": "#969BA4",
    "cache": "#6F7785",
    "normal": "#2EBE83",
    "warning": "#E29A3B",
    "danger": "#E35D52",
}


def build_stylesheet() -> str:
    return f"""
QWidget {{
    background-color: {COLORS['bg']};
    color: {COLORS['fg']};
    font-family: {UI_FONT_STACK};
    font-size: 13px;
}}

QLabel {{
    background: transparent;
}}

QFrame#divider {{
    background-color: {COLORS['border']};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

QFrame#drawer {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
}}

QFrame#procDivider {{
    background-color: {COLORS['border']};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* Primary Hardware Trigger Button */
QPushButton#cleanBtn {{
    background-color: {COLORS['fg']};
    color: {COLORS['bg']};
    font-size: 13px;
    font-weight: 600;
    border: 1px solid {COLORS['fg']};
    border-radius: 4px;
    padding: 8px 16px;
    min-height: 22px;
}}

QPushButton#cleanBtn:hover {{
    background-color: #D8D6D0;
    border-color: #D8D6D0;
}}

QPushButton#cleanBtn:pressed {{
    background-color: #C4C1BA;
    border-color: #C4C1BA;
}}

QPushButton#cleanBtn:focus {{
    border: 2px solid {COLORS['normal']};
}}

QPushButton#cleanBtn:disabled {{
    background-color: {COLORS['track']};
    border-color: {COLORS['border']};
    color: #6F747E;
}}

/* Collapsible Ledger Toggles */
QPushButton#sectionToggle {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    color: {COLORS['muted']};
    font-size: 13px;
    font-weight: 500;
    text-align: left;
    padding: 4px 0px;
    min-height: 20px;
}}

QPushButton#sectionToggle:hover {{
    color: {COLORS['fg']};
}}

QPushButton#sectionToggle:pressed {{
    color: #C4C1BA;
}}

QPushButton#sectionToggle:focus {{
    border-color: {COLORS['normal']};
    color: {COLORS['fg']};
}}

/* Checkboxes */
QCheckBox {{
    background: transparent;
    spacing: 8px;
    color: {COLORS['fg']};
    font-size: 13px;
    min-height: 24px;
}}

QCheckBox:focus {{
    color: #FFFFFF;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 2px;
    border: 1px solid #404652;
    background-color: {COLORS['surface']};
}}

QCheckBox::indicator:hover {{
    border-color: {COLORS['normal']};
}}

QCheckBox::indicator:focus {{
    border: 2px solid {COLORS['normal']};
}}

QCheckBox::indicator:checked {{
    background-color: {COLORS['normal']};
    border-color: {COLORS['normal']};
    image: url("{CHECK_ICON_PATH}");
}}

/* SpinBoxes */
QSpinBox {{
    background-color: {COLORS['bg']};
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
    padding: 2px 24px 2px 8px;
    color: {COLORS['fg']};
    font-family: {MONO_FONT_STACK};
    font-size: 12px;
    font-weight: 500;
    min-width: 76px;
    min-height: 24px;
    max-height: 24px;
}}

QSpinBox:hover {{
    border-color: #454B57;
}}

QSpinBox:focus {{
    border: 1px solid {COLORS['normal']};
}}

QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid {COLORS['border']};
    border-bottom: 1px solid {COLORS['border']};
    border-top-right-radius: 3px;
    background-color: {COLORS['surface']};
}}

QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid {COLORS['border']};
    border-bottom-right-radius: 3px;
    background-color: {COLORS['surface']};
}}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background-color: {COLORS['surface_hover']};
}}

QSpinBox::up-arrow {{
    width: 10px;
    height: 10px;
    image: url("{CHEVRON_UP_PATH}");
}}

QSpinBox::down-arrow {{
    width: 10px;
    height: 10px;
    image: url("{CHEVRON_DOWN_PATH}");
}}

/* Quiet Secondary & Row Actions */
QPushButton#endProcBtn {{
    background-color: transparent;
    color: {COLORS['muted']};
    font-size: 12px;
    font-weight: 500;
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
    padding: 4px 10px;
    min-height: 18px;
    min-width: 36px;
}}

QPushButton#endProcBtn:hover {{
    background-color: {COLORS['danger']};
    color: #151618;
    border-color: {COLORS['danger']};
}}

QPushButton#endProcBtn:pressed {{
    background-color: #C74B41;
    border-color: #C74B41;
}}

QPushButton#endProcBtn:focus {{
    border-color: {COLORS['danger']};
    color: {COLORS['fg']};
}}

QPushButton#endProcBtn:disabled {{
    background-color: transparent;
    color: #555B66;
    border-color: #25282E;
}}

QPushButton#refreshProcBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    color: {COLORS['muted']};
    font-size: 12px;
    font-weight: 500;
    padding: 4px 8px;
    min-height: 18px;
}}

QPushButton#refreshProcBtn:hover {{
    color: {COLORS['fg']};
    background-color: {COLORS['surface_hover']};
}}

QPushButton#refreshProcBtn:pressed {{
    background-color: {COLORS['track']};
}}

QPushButton#refreshProcBtn:focus {{
    border-color: {COLORS['normal']};
    color: {COLORS['fg']};
}}

QPushButton#pregameBtn {{
    background-color: {COLORS['track']};
    color: {COLORS['fg']};
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 500;
    min-height: 20px;
}}

QPushButton#pregameBtn:hover {{
    background-color: #2E323A;
    border-color: #464C58;
}}

QPushButton#pregameBtn:pressed {{
    background-color: #1F2228;
}}

QPushButton#pregameBtn:focus {{
    border-color: {COLORS['normal']};
}}

/* Status Banner */
QLabel#statusBanner {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
    padding: 8px 12px;
    color: {COLORS['fg']};
    font-size: 12px;
}}

/* Menu */
QMenu {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 4px;
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 16px 6px 12px;
    border-radius: 2px;
    font-size: 12px;
}}

QMenu::item:selected {{
    background-color: {COLORS['track']};
    color: {COLORS['fg']};
}}
"""


def get_app_icon() -> QIcon:
    """Load the dedicated notched-die Mem Reduct icon, falling back to theme/rendered mark."""
    if os.path.exists(APP_ICON_PATH):
        icon = QIcon(APP_ICON_PATH)
        if not icon.isNull():
            return icon
    themed = QIcon.fromTheme("memreduct")
    if not themed.isNull():
        return themed
    return create_tray_icon(50.0)


def _notched_die_path(x: float, y: float, w: float, h: float, bevel: float, corner: float) -> QPainterPath:
    """Create the notched memory-die silhouette matching memreduct.svg."""
    path = QPainterPath()
    path.moveTo(x + corner, y)
    path.lineTo(x + w - bevel, y)
    path.lineTo(x + w, y + bevel)
    path.lineTo(x + w, y + h - corner)
    path.lineTo(x + w - corner, y + h)
    path.lineTo(x + corner, y + h)
    path.lineTo(x, y + h - corner)
    path.lineTo(x, y + corner)
    path.closeSubpath()
    return path


def create_tray_icon(percent: float) -> QIcon:
    """Generate a crisp 64x64 notched-die tray icon showing the RAM percentage."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    clamped = max(0.0, min(100.0, percent))
    if clamped >= 90.0:
        fill_color = QColor(COLORS["danger"])
        border_color = QColor("#F28B82")
        text_color = QColor("#151618")
        bar_bg = QColor("#9C322A")
        bar_fg = QColor("#151618")
    elif clamped >= 70.0:
        fill_color = QColor(COLORS["warning"])
        border_color = QColor("#F0B96B")
        text_color = QColor("#151618")
        bar_bg = QColor("#99621B")
        bar_fg = QColor("#151618")
    else:
        fill_color = QColor(COLORS["bg"])
        border_color = QColor(COLORS["normal"])
        text_color = QColor(COLORS["fg"])
        bar_bg = QColor(COLORS["track"])
        bar_fg = QColor(COLORS["normal"])

    die_path = _notched_die_path(3.0, 3.0, 58.0, 58.0, 12.0, 4.0)
    painter.fillPath(die_path, fill_color)
    painter.setPen(QPen(border_color, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
    painter.drawPath(die_path)

    # Proportional bottom allocation strip inside the die
    strip_x, strip_y, strip_w, strip_h = 10.0, 48.0, 44.0, 6.0
    painter.fillRect(int(strip_x), int(strip_y), int(strip_w), int(strip_h), bar_bg)
    fill_w = max(2, int(round(strip_w * (clamped / 100.0))))
    painter.fillRect(int(strip_x), int(strip_y), fill_w, int(strip_h), bar_fg)

    painter.setPen(text_color)
    font = QFont("JetBrainsMono NF", 22, QFont.Weight.DemiBold)
    font.setStyleHint(QFont.StyleHint.Monospace)
    painter.setFont(font)

    text = f"{int(round(clamped))}"
    painter.drawText(3, 4, 58, 44, Qt.AlignmentFlag.AlignCenter, text)
    painter.end()

    return QIcon(pix)


class MemoryMapBar(QProgressBar):
    """Single horizontal strip encoding active RAM, reclaimable cache, and free capacity."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._active_ratio = 0.0
        self._cache_ratio = 0.0
        self._accent_color = QColor(COLORS["normal"])
        self._cache_color = QColor(COLORS["cache"])
        self._track_color = QColor(COLORS["track"])
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedHeight(10)

    def set_allocation(self, active_ratio: float, cache_ratio: float, accent_hex: str) -> None:
        self._active_ratio = max(0.0, min(1.0, active_ratio))
        self._cache_ratio = max(0.0, min(1.0 - self._active_ratio, cache_ratio))
        self._accent_color = QColor(accent_hex)
        self.setValue(int(round(self._active_ratio * 100.0)))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        w = float(rect.width())
        h = float(rect.height())

        clip = QPainterPath()
        clip.addRoundedRect(0.0, 0.0, w, h, 2.0, 2.0)
        painter.setClipPath(clip)

        # Free trough
        painter.fillRect(rect, self._track_color)

        active_w = w * self._active_ratio
        cache_w = w * self._cache_ratio

        if active_w > 0.5:
            painter.fillRect(0, 0, int(round(active_w)), int(h), self._accent_color)

        if cache_w > 0.5:
            start_x = int(round(active_w))
            seg_w = max(1, int(round(active_w + cache_w)) - start_x)
            # 1px seam between active memory and reclaimable cache
            if active_w > 1.0 and seg_w > 2:
                painter.fillRect(start_x, 0, 1, int(h), QColor(COLORS["bg"]))
                painter.fillRect(start_x + 1, 0, seg_w - 1, int(h), self._cache_color)
            else:
                painter.fillRect(start_x, 0, seg_w, int(h), self._cache_color)

        painter.end()


class CleanWorker(QThread):
    """Background worker for non-blocking memory cleanup."""
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, cleaner: MemoryCleaner, targets: List[CleanTarget], reclaim_mb: int):
        super().__init__()
        self.cleaner = cleaner
        self.targets = targets
        self.reclaim_mb = reclaim_mb

    def run(self):
        try:
            res = self.cleaner.clean(targets=self.targets, reclaim_mb=self.reclaim_mb)
            self.finished.emit(res)
        except Exception as e:
            self.error.emit(str(e))


class MemReductWindow(QWidget):
    def __init__(self, tray_icon: QSystemTrayIcon | None = None):
        super().__init__()
        self.tray_icon = tray_icon
        self.cleaner = MemoryCleaner(allow_elevation=True)
        self.last_auto_clean = 0.0
        self._cleaning_in_progress = False
        self._closing = False
        self._remapping_wayland = False
        self.worker: CleanWorker | None = None

        self.setWindowTitle("Mem Reduct")
        self.setWindowIcon(get_app_icon())
        self.setFixedWidth(376)
        self.setStyleSheet(build_stylesheet())
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self._init_ui()
        self.setFocus(Qt.FocusReason.OtherFocusReason)

        self._remap_timer = QTimer(self)
        self._remap_timer.setSingleShot(True)
        self._remap_timer.timeout.connect(self._on_remap_timeout)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(1000)

        self._on_tick()

    @staticmethod
    def _make_divider() -> QFrame:
        line = QFrame()
        line.setObjectName("divider")
        line.setFrameShape(QFrame.Shape.HLine)
        return line

    @staticmethod
    def _make_swatch(color_hex: str) -> QLabel:
        swatch = QLabel()
        swatch.setFixedSize(8, 8)
        swatch.setStyleSheet(f"background-color: {color_hex}; border-radius: 2px;")
        return swatch

    def _init_ui(self) -> None:
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.main_layout.setSpacing(12)
        self.main_layout.setContentsMargins(16, 16, 16, 16)

        # --- Header ---
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        emblem = QLabel()
        emblem.setFixedSize(20, 20)
        emblem.setPixmap(get_app_icon().pixmap(QSize(20, 20)))

        title_label = QLabel("Mem Reduct")
        title_label.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {COLORS['fg']};")

        is_root = os.geteuid() == 0
        priv_label = QLabel("Root" if is_root else "User")
        priv_color = COLORS["normal"] if is_root else COLORS["muted"]
        priv_label.setStyleSheet(f"font-size: 12px; font-weight: 500; color: {priv_color};")

        header_layout.addWidget(emblem)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(priv_label)
        self.main_layout.addLayout(header_layout)

        # --- Event Banner (hidden at rest; shown on clean/error/termination) ---
        self.status_banner = QLabel("")
        self.status_banner.setObjectName("statusBanner")
        self.status_banner.setWordWrap(True)
        self.status_banner.setVisible(False)
        self.main_layout.addWidget(self.status_banner)

        # --- Primary Memory Telemetry ---
        hero_block = QVBoxLayout()
        hero_block.setSpacing(8)
        hero_block.setContentsMargins(0, 0, 0, 0)

        ram_header = QHBoxLayout()
        ram_header.setContentsMargins(0, 0, 0, 0)
        ram_header.setSpacing(8)

        self.ram_pct_label = QLabel("0.0%")
        self.ram_pct_label.setStyleSheet(
            f"font-family: {MONO_FONT_STACK}; font-size: 30px; font-weight: 600; color: {COLORS['normal']};"
        )

        ram_right = QVBoxLayout()
        ram_right.setSpacing(2)
        ram_right.setContentsMargins(0, 0, 0, 0)

        self.ram_details_label = QLabel("0 B / 0 B")
        self.ram_details_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.ram_details_label.setStyleSheet(
            f"font-family: {MONO_FONT_STACK}; font-size: 13px; font-weight: 500; color: {COLORS['fg']};"
        )

        avail_row = QHBoxLayout()
        avail_row.setContentsMargins(0, 0, 0, 0)
        avail_row.setSpacing(8)
        self.lbl_ram_free = QLabel("Free 0 B")
        self.lbl_ram_free.setStyleSheet(f"font-size: 12px; color: {COLORS['muted']};")
        self.lbl_ram_avail = QLabel("Avail 0 B")
        self.lbl_ram_avail.setStyleSheet(f"font-size: 12px; color: {COLORS['muted']};")
        avail_row.addStretch()
        avail_row.addWidget(self.lbl_ram_free)
        avail_row.addWidget(self.lbl_ram_avail)

        ram_right.addWidget(self.ram_details_label)
        ram_right.addLayout(avail_row)

        ram_header.addWidget(self.ram_pct_label, 0, Qt.AlignmentFlag.AlignBottom)
        ram_header.addStretch()
        ram_header.addLayout(ram_right)
        hero_block.addLayout(ram_header)

        self.ram_bar = MemoryMapBar()
        hero_block.addWidget(self.ram_bar)

        legend_row = QHBoxLayout()
        legend_row.setContentsMargins(0, 0, 0, 0)
        legend_row.setSpacing(12)

        self._active_swatch = self._make_swatch(COLORS["normal"])
        active_key = QLabel("Used")
        active_key.setStyleSheet(f"font-size: 12px; color: {COLORS['muted']};")

        cache_swatch = self._make_swatch(COLORS["cache"])
        cache_key = QLabel("Reclaimable")
        cache_key.setStyleSheet(f"font-size: 12px; color: {COLORS['muted']};")

        self.lbl_total_rec = QLabel("0 B")
        self.lbl_total_rec.setStyleSheet(
            f"font-family: {MONO_FONT_STACK}; font-size: 12px; font-weight: 600; color: {COLORS['fg']};"
        )

        used_legend = QHBoxLayout()
        used_legend.setSpacing(4)
        used_legend.addWidget(self._active_swatch)
        used_legend.addWidget(active_key)

        cache_legend = QHBoxLayout()
        cache_legend.setSpacing(4)
        cache_legend.addWidget(cache_swatch)
        cache_legend.addWidget(cache_key)

        legend_row.addLayout(used_legend)
        legend_row.addLayout(cache_legend)
        legend_row.addStretch()
        legend_row.addWidget(self.lbl_total_rec)
        hero_block.addLayout(legend_row)

        self.main_layout.addLayout(hero_block)
        self.main_layout.addWidget(self._make_divider())

        # --- Cache & Swap Breakdown Ledger ---
        ledger_block = QVBoxLayout()
        ledger_block.setSpacing(8)
        ledger_block.setContentsMargins(0, 0, 0, 0)

        cache_grid = QGridLayout()
        cache_grid.setHorizontalSpacing(16)
        cache_grid.setVerticalSpacing(4)
        cache_grid.setContentsMargins(0, 0, 0, 0)

        self.lbl_pagecache = QLabel("0 B")
        self.lbl_slab = QLabel("0 B")
        self.lbl_buffers = QLabel("0 B")
        self.lbl_dirty = QLabel("0 B")

        val_style = f"font-family: {MONO_FONT_STACK}; font-size: 12px; color: {COLORS['fg']};"
        key_style = f"font-size: 12px; color: {COLORS['muted']};"

        for col_idx, (label_text, val_lbl) in enumerate([
            ("Page cache", self.lbl_pagecache),
            ("Slab & inodes", self.lbl_slab),
            ("Buffers", self.lbl_buffers),
            ("Dirty", self.lbl_dirty),
        ]):
            r = col_idx // 2
            c = (col_idx % 2) * 2
            k = QLabel(label_text)
            k.setStyleSheet(key_style)
            val_lbl.setStyleSheet(val_style)
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            cache_grid.addWidget(k, r, c)
            cache_grid.addWidget(val_lbl, r, c + 1)

        cache_grid.setColumnStretch(1, 1)
        cache_grid.setColumnStretch(3, 1)
        ledger_block.addLayout(cache_grid)

        swap_row = QHBoxLayout()
        swap_row.setContentsMargins(0, 0, 0, 0)
        swap_row.setSpacing(8)
        self.lbl_swap_title = QLabel("Swap")
        self.lbl_swap_title.setStyleSheet(key_style)
        self.lbl_swap_details = QLabel("0 B (0%)")
        self.lbl_swap_details.setStyleSheet(val_style)
        self.lbl_swap_details.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        swap_row.addWidget(self.lbl_swap_title)
        swap_row.addStretch()
        swap_row.addWidget(self.lbl_swap_details)
        ledger_block.addLayout(swap_row)

        self.swap_bar = QProgressBar()
        self.swap_bar.setRange(0, 100)
        self.swap_bar.setTextVisible(False)
        self.swap_bar.setFixedHeight(4)
        self.swap_bar.setStyleSheet(
            f"QProgressBar {{ border: none; border-radius: 2px; background-color: {COLORS['track']}; }} "
            f"QProgressBar::chunk {{ border-radius: 2px; background-color: {COLORS['cache']}; }}"
        )
        ledger_block.addWidget(self.swap_bar)

        self.main_layout.addLayout(ledger_block)
        self.main_layout.addWidget(self._make_divider())

        # --- Clean Targets & Primary Action ---
        targets_block = QVBoxLayout()
        targets_block.setSpacing(8)
        targets_block.setContentsMargins(0, 0, 0, 0)

        lbl_targets = QLabel("Targets")
        lbl_targets.setStyleSheet(f"font-size: 12px; font-weight: 500; color: {COLORS['muted']};")
        targets_block.addWidget(lbl_targets)

        grid_targets = QGridLayout()
        grid_targets.setHorizontalSpacing(12)
        grid_targets.setVerticalSpacing(4)
        grid_targets.setContentsMargins(0, 0, 0, 0)

        self.chk_pagecache = QCheckBox("Page cache")
        self.chk_pagecache.setChecked(True)
        self.chk_pagecache.setToolTip("Evict clean file cache pages")

        self.chk_slab = QCheckBox("Slab && inodes")
        self.chk_slab.setChecked(True)
        self.chk_slab.setToolTip("Reclaim kernel dentry and inode slabs")

        self.chk_cgroups = QCheckBox("Working sets")
        self.chk_cgroups.setChecked(True)
        self.chk_cgroups.setToolTip("Reclaim inactive cgroup pages")

        self.chk_compact = QCheckBox("Compaction")
        self.chk_compact.setChecked(False)
        self.chk_compact.setToolTip("Compact fragmented kernel memory zones")

        grid_targets.addWidget(self.chk_pagecache, 0, 0)
        grid_targets.addWidget(self.chk_slab, 0, 1)
        grid_targets.addWidget(self.chk_cgroups, 1, 0)
        grid_targets.addWidget(self.chk_compact, 1, 1)
        targets_block.addLayout(grid_targets)

        self.clean_btn = QPushButton("Clean Memory", self)
        self.clean_btn.setObjectName("cleanBtn")
        self.clean_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clean_btn.clicked.connect(self.trigger_manual_clean)
        targets_block.addWidget(self.clean_btn)

        self.main_layout.addLayout(targets_block)
        self.main_layout.addWidget(self._make_divider())

        # --- Collapsible Section: Processes ---
        self.proc_toggle_btn = QPushButton("Processes ▸", self)
        self.proc_toggle_btn.setObjectName("sectionToggle")
        self.proc_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.proc_toggle_btn.clicked.connect(self._toggle_proc_list)
        self.main_layout.addWidget(self.proc_toggle_btn)

        self.proc_container = QFrame()
        self.proc_container.setObjectName("drawer")
        self.proc_container.setVisible(False)
        self.proc_layout = QVBoxLayout(self.proc_container)
        self.proc_layout.setSpacing(8)
        self.proc_layout.setContentsMargins(12, 12, 12, 12)

        proc_header = QHBoxLayout()
        proc_header.setContentsMargins(0, 0, 0, 0)
        lbl_proc_title = QLabel("Top 5 by RSS")
        lbl_proc_title.setStyleSheet(f"font-size: 12px; color: {COLORS['muted']};")

        self.btn_refresh_procs = QPushButton("Refresh")
        self.btn_refresh_procs.setObjectName("refreshProcBtn")
        self.btn_refresh_procs.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh_procs.clicked.connect(self._refresh_processes)

        proc_header.addWidget(lbl_proc_title)
        proc_header.addStretch()
        proc_header.addWidget(self.btn_refresh_procs)
        self.proc_layout.addLayout(proc_header)

        self.proc_list_layout = QVBoxLayout()
        self.proc_list_layout.setSpacing(0)
        self.proc_list_layout.setContentsMargins(0, 0, 0, 0)
        self.proc_layout.addLayout(self.proc_list_layout)

        self.btn_pregame_clean = QPushButton("Close background apps", self)
        self.btn_pregame_clean.setObjectName("pregameBtn")
        self.btn_pregame_clean.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pregame_clean.setToolTip("Send SIGTERM to non-system user processes using at least 30 MiB")
        self.btn_pregame_clean.clicked.connect(self._pregame_boost)
        self.proc_layout.addWidget(self.btn_pregame_clean)

        self.main_layout.addWidget(self.proc_container)

        # --- Collapsible Section: Auto-clean ---
        self.settings_toggle_btn = QPushButton("Auto-clean ▸", self)
        self.settings_toggle_btn.setObjectName("sectionToggle")
        self.settings_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_toggle_btn.clicked.connect(self._toggle_settings)
        self.main_layout.addWidget(self.settings_toggle_btn)

        self.settings_container = QFrame()
        self.settings_container.setObjectName("drawer")
        self.settings_container.setVisible(False)
        settings_layout = QVBoxLayout(self.settings_container)
        settings_layout.setSpacing(8)
        settings_layout.setContentsMargins(12, 12, 12, 12)

        row1 = QHBoxLayout()
        row1.setContentsMargins(0, 0, 0, 0)
        self.chk_autothresh = QCheckBox("When RAM exceeds")
        self.spin_thresh = QSpinBox()
        self.spin_thresh.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        self.spin_thresh.setRange(50, 99)
        self.spin_thresh.setValue(85)
        self.spin_thresh.setSuffix("%")
        row1.addWidget(self.chk_autothresh)
        row1.addStretch()
        row1.addWidget(self.spin_thresh)
        settings_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setContentsMargins(0, 0, 0, 0)
        self.chk_autoint = QCheckBox("Every")
        self.spin_int = QSpinBox()
        self.spin_int.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        self.spin_int.setRange(1, 180)
        self.spin_int.setValue(30)
        self.spin_int.setSuffix(" min")
        row2.addWidget(self.chk_autoint)
        row2.addStretch()
        row2.addWidget(self.spin_int)
        settings_layout.addLayout(row2)

        self.chk_notif = QCheckBox("Notify after clean")
        self.chk_notif.setChecked(True)
        settings_layout.addWidget(self.chk_notif)

        self.main_layout.addWidget(self.settings_container)

    def _set_status(self, message: str, tone: str = "neutral") -> None:
        tone_map = {
            "success": (COLORS["surface"], COLORS["normal"], COLORS["normal"]),
            "error": (COLORS["surface"], COLORS["danger"], COLORS["danger"]),
            "neutral": (COLORS["surface"], COLORS["border"], COLORS["fg"]),
        }
        bg, border, fg = tone_map.get(tone, tone_map["neutral"])
        self.status_banner.setStyleSheet(
            f"background-color: {bg}; border: 1px solid {border}; "
            f"border-radius: 4px; padding: 8px 12px; color: {fg}; font-size: 12px;"
        )
        self.status_banner.setText(message)
        self.status_banner.setVisible(bool(message))
        self.adjustSize()

    def _toggle_settings(self) -> None:
        is_visible = self.settings_container.isVisible()
        self.settings_container.setVisible(not is_visible)
        self.settings_toggle_btn.setText("Auto-clean ▾" if not is_visible else "Auto-clean ▸")
        self.adjustSize()

    def _toggle_proc_list(self) -> None:
        is_visible = self.proc_container.isVisible()
        self.proc_container.setVisible(not is_visible)
        if not is_visible:
            self.proc_toggle_btn.setText("Processes ▾")
            self._refresh_processes()
        else:
            self.proc_toggle_btn.setText("Processes ▸")
        self.adjustSize()

    def _refresh_processes(self) -> None:
        while self.proc_list_layout.count():
            item = self.proc_list_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        procs = get_top_processes(limit=5)
        if not procs:
            lbl = QLabel("No processes over 15 MiB.")
            lbl.setStyleSheet(f"color: {COLORS['muted']}; font-size: 12px; padding: 4px 0px;")
            self.proc_list_layout.addWidget(lbl)
            return

        for idx, p in enumerate(procs):
            if idx > 0:
                sep = QFrame()
                sep.setObjectName("procDivider")
                sep.setFrameShape(QFrame.Shape.HLine)
                self.proc_list_layout.addWidget(sep)

            row = QWidget()
            row.setStyleSheet("background: transparent;")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 8, 0, 8)
            row_layout.setSpacing(8)

            info_layout = QVBoxLayout()
            info_layout.setSpacing(2)
            info_layout.setContentsMargins(0, 0, 0, 0)
            name_lbl = QLabel(p.name[:22])
            name_lbl.setStyleSheet(f"font-size: 13px; font-weight: 500; color: {COLORS['fg']};")

            sub_text = f"PID {p.pid}" if p.is_user_owned else f"PID {p.pid} (system)"
            pid_lbl = QLabel(sub_text)
            pid_lbl.setStyleSheet(f"font-size: 12px; color: {COLORS['muted']};")
            info_layout.addWidget(name_lbl)
            info_layout.addWidget(pid_lbl)
            row_layout.addLayout(info_layout)

            row_layout.addStretch()

            mem_lbl = QLabel(p.formatted_rss)
            mem_lbl.setStyleSheet(
                f"font-family: {MONO_FONT_STACK}; font-size: 12px; font-weight: 500; color: {COLORS['fg']};"
            )
            mem_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row_layout.addWidget(mem_lbl)

            end_btn = QPushButton("End")
            end_btn.setObjectName("endProcBtn")
            end_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            end_btn.setEnabled(p.is_user_owned or os.geteuid() == 0)
            if not end_btn.isEnabled():
                end_btn.setToolTip("Owned by another user (requires root)")
            else:
                end_btn.setToolTip(f"Send SIGTERM to {p.name} (PID {p.pid})")

            end_btn.clicked.connect(
                lambda checked, pid=p.pid, name=p.name, rss=p.formatted_rss: self._terminate_proc(pid, name, rss)
            )
            row_layout.addWidget(end_btn)

            self.proc_list_layout.addWidget(row)

    def _terminate_proc(self, pid: int, name: str, rss_str: str) -> None:
        ok, msg = terminate_process(pid, force=False)
        if ok:
            status = f"Stopped {name} (PID {pid}), freed ~{rss_str}"
            self._set_status(status, "success")
            if self.chk_notif.isChecked():
                send_notification("Mem Reduct", status)
        else:
            status = f"Could not stop {name}: {msg}"
            self._set_status(status, "error")
        self._refresh_processes()
        self._on_tick()

    def _pregame_boost(self) -> None:
        """Send SIGTERM to non-critical background user apps to reclaim memory."""
        procs = get_top_processes(limit=15)
        protected = {
            "hyprland", "waybar", "pipewire", "wireplumber", "pipewire-pulse",
            "dbus-daemon", "systemd", "antigravity", "Xwayland", "kitty", "foot",
            "alacritty", "bash", "sh", "zsh", "fish", "sshd", "polkitd"
        }

        candidates = [
            p for p in procs
            if p.is_user_owned and p.name.lower() not in protected and p.rss_bytes >= 30 * 1024 * 1024
        ]

        if not candidates:
            self._set_status("No background user apps over 30 MiB found.", "neutral")
            return

        total_bytes = sum(p.rss_bytes for p in candidates)
        names = ", ".join(p.name for p in candidates[:3])
        if len(candidates) > 3:
            names += f" (+{len(candidates) - 3} more)"

        reply = QMessageBox.question(
            self,
            "Close background apps",
            f"Close {len(candidates)} background apps to free ~{format_bytes(total_bytes)}?\n\nApps: {names}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )

        if reply == QMessageBox.StandardButton.Yes:
            closed = 0
            freed = 0
            for p in candidates:
                ok, _ = terminate_process(p.pid, force=False)
                if ok:
                    closed += 1
                    freed += p.rss_bytes

            self.cleaner.clean(targets=[CleanTarget.PAGECACHE, CleanTarget.SLAB], reclaim_mb=0)

            msg = f"Closed {closed} apps, freed ~{format_bytes(freed)}"
            self._set_status(msg, "success")
            if self.chk_notif.isChecked():
                send_notification("Mem Reduct", msg)
            self._refresh_processes()
            self._on_tick()

    def _get_active_targets(self) -> List[CleanTarget]:
        targets = [CleanTarget.SYNC]
        if self.chk_pagecache.isChecked():
            targets.append(CleanTarget.PAGECACHE)
        if self.chk_slab.isChecked():
            targets.append(CleanTarget.SLAB)
        if self.chk_cgroups.isChecked():
            targets.append(CleanTarget.CGROUP_RECLAIM)
        if self.chk_compact.isChecked():
            targets.append(CleanTarget.COMPACT)
        return targets

    def trigger_manual_clean(self) -> None:
        if self._closing or self._cleaning_in_progress:
            return

        self._cleaning_in_progress = True
        self.clean_btn.setEnabled(False)
        self.clean_btn.setText("Cleaning...")
        self._set_status("Cleaning selected memory targets...", "neutral")

        targets = self._get_active_targets()

        if self.worker and self.worker.isRunning():
            self.worker.wait(1000)

        self.worker = CleanWorker(self.cleaner, targets=targets, reclaim_mb=0)
        self.worker.finished.connect(self._on_clean_finished)
        self.worker.error.connect(self._on_clean_error)
        self.worker.start()

    def _on_clean_finished(self, res: CleanResult) -> None:
        self._cleaning_in_progress = False
        if self._closing:
            return
        self.clean_btn.setEnabled(True)
        self.clean_btn.setText("Clean Memory")

        if res.success:
            msg = f"Freed {format_bytes(res.bytes_freed)} (Free {format_bytes(res.before.free_bytes)} to {format_bytes(res.after.free_bytes)})"
            self._set_status(msg, "success")
            if self.chk_notif.isChecked():
                send_notification("Mem Reduct", msg)
        else:
            self._set_status(f"Clean failed: {res.message}", "error")

        self._on_tick()

    def _on_clean_error(self, err_msg: str) -> None:
        self._cleaning_in_progress = False
        if self._closing:
            return
        self.clean_btn.setEnabled(True)
        self.clean_btn.setText("Clean Memory")
        self._set_status(f"Error: {err_msg}", "error")
        self._on_tick()

    def _on_tick(self) -> None:
        if self._closing:
            return
        try:
            m = get_memory_info()
        except Exception:
            return

        pct = m.used_percent
        self.ram_pct_label.setText(f"{pct:.1f}%")
        self.ram_details_label.setText(f"{format_bytes(m.used_bytes)} / {format_bytes(m.total_bytes)}")

        level = get_status_level(pct)
        accent = COLORS.get(level, COLORS["normal"])
        self.ram_pct_label.setStyleSheet(
            f"font-family: {MONO_FONT_STACK}; font-size: 30px; font-weight: 600; color: {accent};"
        )
        self._active_swatch.setStyleSheet(f"background-color: {accent}; border-radius: 2px;")

        used_ratio = (m.used_bytes / m.total_bytes) if m.total_bytes > 0 else 0.0
        cache_ratio = (m.total_reclaimable_cache_bytes / m.total_bytes) if m.total_bytes > 0 else 0.0
        self.ram_bar.set_allocation(used_ratio, cache_ratio, accent)

        self.lbl_ram_free.setText(f"Free {format_bytes(m.free_bytes)}")
        self.lbl_ram_avail.setText(f"Avail {format_bytes(m.available_bytes)}")

        self.lbl_pagecache.setText(format_bytes(m.cached_bytes))
        self.lbl_slab.setText(format_bytes(m.slab_reclaimable_bytes))
        self.lbl_buffers.setText(format_bytes(m.buffers_bytes))
        self.lbl_dirty.setText(format_bytes(m.dirty_bytes))
        self.lbl_total_rec.setText(format_bytes(m.total_reclaimable_cache_bytes))

        if m.swap_total_bytes > 0:
            swap_pct = m.swap_used_percent
            self.lbl_swap_details.setText(
                f"{format_bytes(m.swap_used_bytes)} / {format_bytes(m.swap_total_bytes)} ({swap_pct:.1f}%)"
            )
            self.swap_bar.setValue(int(swap_pct))
            self.swap_bar.setVisible(True)
        else:
            self.lbl_swap_details.setText("Disabled")
            self.swap_bar.setValue(0)
            self.swap_bar.setVisible(False)

        if self.tray_icon:
            self.tray_icon.setIcon(create_tray_icon(pct))
            tooltip = f"Mem Reduct: {pct:.1f}% used\nReclaimable: {format_bytes(m.total_reclaimable_cache_bytes)}"
            self.tray_icon.setToolTip(tooltip)

        self._tick_counter = getattr(self, "_tick_counter", 0) + 1
        if self.proc_container.isVisible() and (self._tick_counter % 5 == 0):
            self._refresh_processes()

        if self._cleaning_in_progress:
            return

        now = time.time()
        should_clean = False
        cooldown = 30

        if self.chk_autothresh.isChecked() and pct >= self.spin_thresh.value():
            if (now - self.last_auto_clean) >= cooldown:
                should_clean = True

        if not should_clean and self.chk_autoint.isChecked():
            int_sec = self.spin_int.value() * 60
            if (now - self.last_auto_clean) >= int_sec:
                should_clean = True

        if should_clean:
            self.last_auto_clean = now
            self._cleaning_in_progress = True
            self.clean_btn.setEnabled(False)
            targets = self._get_active_targets()

            def on_auto_clean_done(res: CleanResult):
                self._cleaning_in_progress = False
                if self._closing:
                    return
                self.clean_btn.setEnabled(True)
                if res.success:
                    msg = f"Auto-cleaned {format_bytes(res.bytes_freed)} at {pct:.1f}%"
                    self._set_status(msg, "success")
                    if self.chk_notif.isChecked():
                        send_notification("Mem Reduct Auto-clean", msg)
                self._on_tick()

            def on_auto_clean_error(err_msg: str):
                self._cleaning_in_progress = False
                if self._closing:
                    return
                self.clean_btn.setEnabled(True)
                self._set_status(f"Auto-clean error: {err_msg}", "error")
                self._on_tick()

            if self.worker and self.worker.isRunning():
                self.worker.wait(1000)

            self.worker = CleanWorker(self.cleaner, targets=targets, reclaim_mb=0)
            self.worker.finished.connect(on_auto_clean_done)
            self.worker.error.connect(on_auto_clean_error)
            self.worker.start()

    def present_window(self, activation_token: str | None = None) -> None:
        """Show and reliably raise/focus the window, including across Wayland workspaces."""
        if self._closing:
            return
        self._remap_timer.stop()
        token = activation_token.strip() if isinstance(activation_token, str) else ""
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        else:
            os.environ.pop("XDG_ACTIVATION_TOKEN", None)
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        app = QApplication.instance()
        is_wayland = bool(app and app.platformName().startswith("wayland"))
        if self.isVisible() and is_wayland:
            self._remapping_wayland = True
            try:
                self.hide()
                handle = self.windowHandle()
                if handle is not None:
                    handle.destroy()
            finally:
                self._remapping_wayland = False
            self._remap_timer.start(50)
        else:
            self._show_and_activate()

    def _on_remap_timeout(self) -> None:
        self._show_and_activate()

    def _show_and_activate(self) -> None:
        if self._closing:
            return
        self.show()
        self.raise_()
        self.activateWindow()

    def setVisible(self, visible: bool) -> None:
        if not visible and not self._remapping_wayland:
            self._remap_timer.stop()
        super().setVisible(visible)

    def prepare_for_quit(self) -> None:
        """Stop timers and block new background work during shutdown."""
        self._closing = True
        self._remap_timer.stop()
        self.timer.stop()

    def _has_active_tray(self) -> bool:
        return bool(self.tray_icon and self.tray_icon.isVisible() and QSystemTrayIcon.isSystemTrayAvailable())

    def close(self) -> bool:
        self._remap_timer.stop()
        if not self.isVisible() and not self._has_active_tray():
            self.prepare_for_quit()
            app = QApplication.instance()
            if app is not None:
                app.quit()
        return super().close()

    def closeEvent(self, event) -> None:
        self._remap_timer.stop()
        if self._has_active_tray():
            self.hide()
            event.ignore()
        else:
            self.prepare_for_quit()
            event.accept()
            app = QApplication.instance()
            if app is not None:
                app.quit()


SINGLE_INSTANCE_KEY = f"memreduct_instance_{os.getuid()}"
SINGLE_INSTANCE_LOCK_PATH = os.path.join(tempfile.gettempdir(), f"{SINGLE_INSTANCE_KEY}.lock")


def send_instance_command(cmd: str = "show", timeout_ms: int = 500) -> bool:
    """Send an IPC command to an existing running instance. Returns True if handled."""
    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(timeout_ms):
        socket.write(cmd.encode("utf-8"))
        socket.waitForBytesWritten(1000)
        socket.flush()
        socket.disconnectFromServer()
        return True
    return False


def _acquire_instance_lock():
    """Try to acquire an exclusive non-blocking process lock. Returns open file or None."""
    lock_file = open(SINGLE_INSTANCE_LOCK_PATH, "a+", encoding="utf-8")
    try:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock_file.seek(0)
        lock_file.truncate()
        lock_file.write(f"{os.getpid()}\n")
        lock_file.flush()
        return lock_file
    except BlockingIOError:
        lock_file.close()
        return None


def launch_app(start_in_tray: bool = False) -> int:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setApplicationName("Mem Reduct")
    app.setDesktopFileName("memreduct")
    app.setWindowIcon(get_app_icon())
    app.setQuitOnLastWindowClosed(False)

    # 1. Enforce single instance: if already running, ping existing instance and exit
    token = os.environ.get("XDG_ACTIVATION_TOKEN", "").strip()
    cmd = "tray" if start_in_tray else (f"show:{token}" if token else "show")
    already_msg = (
        "Mem Reduct is already running in tray."
        if start_in_tray
        else "Mem Reduct is already running. Brought existing window to front."
    )
    if send_instance_command(cmd):
        print(already_msg)
        return 0

    # 2. Acquire exclusive startup lock to avoid simultaneous-launch socket unlink races
    lock_file = _acquire_instance_lock()
    if lock_file is None:
        for _ in range(15):
            time.sleep(0.1)
            if send_instance_command(cmd):
                print(already_msg)
                return 0
            lock_file = _acquire_instance_lock()
            if lock_file is not None:
                break
        if lock_file is None:
            print("Error: Another Mem Reduct instance holds the lock but is unresponsive.", file=sys.stderr)
            return 1

    # 3. No live instance running. Clean up any stale socket and start local IPC server
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer()
    if not server.listen(SINGLE_INSTANCE_KEY):
        print(f"Warning: Single-instance server could not listen: {server.errorString()}")

    # 4. Create tray icon & control window
    tray_icon = QSystemTrayIcon()
    tray_icon.setIcon(create_tray_icon(50.0))

    window = MemReductWindow(tray_icon=tray_icon)

    # 5. Handle incoming commands from secondary launches
    def on_new_connection():
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()
            if not conn:
                continue
            try:
                if conn.bytesAvailable() > 0 or conn.waitForReadyRead(500):
                    data = bytes(conn.readAll()).decode("utf-8", errors="ignore").strip()
                    if data == "show" or data.startswith("show:"):
                        token = data.split(":", 1)[1].strip() if ":" in data else ""
                        window.present_window(activation_token=token)
                    elif data == "toggle":
                        if window.isVisible() and not window.isMinimized():
                            window.hide()
                        else:
                            window.present_window()
                    elif data == "clean":
                        window.trigger_manual_clean()
                    elif data == "quit":
                        app.quit()
            finally:
                conn.disconnectFromServer()
                conn.deleteLater()

    server.newConnection.connect(on_new_connection)
    app.instance_server = server  # Prevent GC
    app._instance_lock_file = lock_file  # Keep flock held until exit

    def on_cleanup():
        window.prepare_for_quit()
        tray_icon.hide()
        if window.worker and window.worker.isRunning():
            window.worker.wait(2000)
        server.close()
        QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
        try:
            lock_file.close()
        except Exception:
            pass

    app.aboutToQuit.connect(on_cleanup)

    # Setup Tray Menu
    tray_menu = QMenu()
    clean_action = QAction("Clean Memory", tray_menu)
    clean_action.triggered.connect(window.trigger_manual_clean)
    tray_menu.addAction(clean_action)

    tray_menu.addSeparator()

    show_action = QAction("Show Overview", tray_menu)
    show_action.triggered.connect(lambda _checked=False: window.present_window())
    tray_menu.addAction(show_action)

    tray_menu.addSeparator()

    quit_action = QAction("Quit Mem Reduct", tray_menu)
    quit_action.triggered.connect(app.quit)
    tray_menu.addAction(quit_action)

    tray_icon.setContextMenu(tray_menu)

    def on_tray_activated(reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if window.isVisible() and not window.isMinimized():
                window.hide()
            else:
                window.present_window()

    tray_icon.activated.connect(on_tray_activated)
    tray_icon.show()

    if not start_in_tray:
        window.show()

    return app.exec()
