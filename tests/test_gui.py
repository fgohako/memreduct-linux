import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from memreduct.gui import (
    create_tray_icon, get_app_icon, APP_ICON_PATH, MemReductWindow, CleanWorker, _acquire_instance_lock
)
from memreduct.cleaner import CleanTarget, CleanResult
from memreduct.core import get_memory_info
from unittest.mock import MagicMock, patch

app = QApplication.instance()
if app is None:
    app = QApplication(["memreduct-test", "-platform", "offscreen"])

class TestGui(unittest.TestCase):
    def test_create_tray_icon(self):
        icon_normal = create_tray_icon(45.0)
        self.assertIsInstance(icon_normal, QIcon)
        self.assertFalse(icon_normal.isNull())

        icon_warning = create_tray_icon(75.0)
        self.assertIsInstance(icon_warning, QIcon)

        icon_danger = create_tray_icon(95.0)
        self.assertIsInstance(icon_danger, QIcon)

    def test_app_icon_asset(self):
        self.assertTrue(os.path.exists(APP_ICON_PATH))
        icon = get_app_icon()
        self.assertIsInstance(icon, QIcon)
        self.assertFalse(icon.isNull())
        self.assertFalse(icon.pixmap(64, 64).isNull())

    def test_window_initialization(self):
        window = MemReductWindow(tray_icon=None)
        window.show()
        self.assertEqual(window.windowTitle(), "Mem Reduct")
        self.assertEqual(window.ram_bar.maximum(), 100)
        self.assertTrue(window.chk_pagecache.isChecked())
        self.assertTrue(window.chk_slab.isChecked())
        targets = window._get_active_targets()
        self.assertGreaterEqual(len(targets), 3)

        # Test settings collapsible toggle
        self.assertFalse(window.settings_container.isVisible())
        window._toggle_settings()
        self.assertTrue(window.settings_container.isVisible())
        window._toggle_settings()
        self.assertFalse(window.settings_container.isVisible())

        # Test process list toggle and refresh
        self.assertFalse(window.proc_container.isVisible())
        window._toggle_proc_list()
        self.assertTrue(window.proc_container.isVisible())
        self.assertGreaterEqual(window.proc_list_layout.count(), 1)
        window._toggle_proc_list()
        self.assertFalse(window.proc_container.isVisible())

        window.close()

    def test_clean_worker(self):
        mock_cleaner = MagicMock()
        mock_res = MagicMock(spec=CleanResult)
        mock_cleaner.clean.return_value = mock_res

        worker = CleanWorker(mock_cleaner, [CleanTarget.SYNC], reclaim_mb=0)
        results = []
        worker.finished.connect(lambda res: results.append(res))

        worker.start()
        worker.wait(2000)
        app.processEvents()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0], mock_res)
        mock_cleaner.clean.assert_called_once_with(targets=[CleanTarget.SYNC], reclaim_mb=0)

    def test_single_instance_ipc(self):
        from memreduct.gui import send_instance_command
        from PyQt6.QtNetwork import QLocalServer

        test_key = f"memreduct_test_ipc_{os.getpid()}"
        with patch("memreduct.gui.SINGLE_INSTANCE_KEY", test_key):
            QLocalServer.removeServer(test_key)
            server = QLocalServer()
            self.assertTrue(server.listen(test_key))

            received = []
            def handle_conn():
                conn = server.nextPendingConnection()
                if conn and (conn.waitForReadyRead(500) or conn.bytesAvailable() > 0):
                    received.append(bytes(conn.readAll()).decode())
                if conn:
                    conn.disconnectFromServer()

            server.newConnection.connect(handle_conn)

            success = send_instance_command("show")
            self.assertTrue(success)

            app.processEvents()
            self.assertIn("show", received)

            server.close()
            QLocalServer.removeServer(test_key)

    def test_auto_clean_worker_lifecycle(self):
        window = MemReductWindow(tray_icon=None)
        window.chk_autothresh.setChecked(True)
        window.spin_thresh.setValue(50)
        window.chk_notif.setChecked(False)
        window.last_auto_clean = 0.0

        def slow_clean(*args, **kwargs):
            time.sleep(0.05)
            m = get_memory_info()
            return CleanResult(True, 1024 * 1024, m, m)

        with patch.object(window.cleaner, "clean", side_effect=slow_clean), \
             patch("memreduct.gui.get_memory_info") as mock_mem:
            m = get_memory_info()
            mock_mem.return_value = MagicMock(
                used_percent=80.0,
                used_bytes=m.used_bytes,
                total_bytes=m.total_bytes,
                free_bytes=m.free_bytes,
                available_bytes=m.available_bytes,
                cached_bytes=m.cached_bytes,
                slab_reclaimable_bytes=m.slab_reclaimable_bytes,
                buffers_bytes=m.buffers_bytes,
                dirty_bytes=m.dirty_bytes,
                total_reclaimable_cache_bytes=m.total_reclaimable_cache_bytes,
                swap_total_bytes=m.swap_total_bytes,
                swap_used_bytes=m.swap_used_bytes,
                swap_used_percent=m.swap_used_percent,
            )
            window._on_tick()
            self.assertTrue(window._cleaning_in_progress)
            self.assertIsNotNone(window.worker)
            window.worker.wait(2000)
            app.processEvents()
            self.assertFalse(window._cleaning_in_progress)
            self.assertTrue(window.clean_btn.isEnabled())
            self.assertIn("Auto-cleaned", window.status_banner.text())

        window.close()

    def test_present_window_wayland_remap(self):
        window = MemReductWindow(tray_icon=None)
        window.show()
        self.assertTrue(window.isVisible())

        with patch.object(app, "platformName", return_value="wayland"):
            window.present_window()
            # On Wayland, an already-visible window is hidden and scheduled to re-map
            self.assertFalse(window.isVisible())
            deadline = time.time() + 0.5
            while not window.isVisible() and time.time() < deadline:
                app.processEvents()
                time.sleep(0.01)
            self.assertTrue(window.isVisible())

        window.close()

    def test_acquire_instance_lock_exclusivity(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            lock_path = os.path.join(tmpdir, "memreduct_test.lock")
            with patch("memreduct.gui.SINGLE_INSTANCE_LOCK_PATH", lock_path):
                lock1 = _acquire_instance_lock()
                self.assertIsNotNone(lock1)
                try:
                    lock2 = _acquire_instance_lock()
                    self.assertIsNone(lock2)
                finally:
                    lock1.close()
                lock3 = _acquire_instance_lock()
                self.assertIsNotNone(lock3)
                lock3.close()

    def test_cli_stop_without_display(self):
        env = os.environ.copy()
        for key in ("WAYLAND_DISPLAY", "DISPLAY", "QT_QPA_PLATFORM"):
            env.pop(key, None)
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        env["PYTHONPATH"] = repo_root
        res = subprocess.run(
            [sys.executable, "-m", "memreduct.cli", "stop"],
            env=env,
            capture_output=True,
            text=True,
            timeout=5,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_present_window_activation_token_lifecycle(self):
        orig_token = os.environ.get("XDG_ACTIVATION_TOKEN")
        window = MemReductWindow(tray_icon=None)
        try:
            os.environ.pop("XDG_ACTIVATION_TOKEN", None)

            window.present_window(activation_token="  token-abc  ")
            self.assertEqual(os.environ.get("XDG_ACTIVATION_TOKEN"), "token-abc")

            # Subsequent token-less call must clear stale env token
            window.present_window()
            self.assertNotIn("XDG_ACTIVATION_TOKEN", os.environ)

            # Whitespace-only token must also clear stale env token
            window.present_window(activation_token="token-xyz")
            self.assertEqual(os.environ.get("XDG_ACTIVATION_TOKEN"), "token-xyz")
            window.present_window(activation_token="   ")
            self.assertNotIn("XDG_ACTIVATION_TOKEN", os.environ)

            # Non-string argument (e.g. bool from a Qt signal) must not raise or leave stale token
            window.present_window(activation_token="token-before-bool")
            window.present_window(True)  # type: ignore[arg-type]
            self.assertNotIn("XDG_ACTIVATION_TOKEN", os.environ)

            # Wayland remap must preserve token until delayed _show_and_activate runs,
            # then clear on a subsequent token-less call.
            window.show()
            with patch.object(app, "platformName", return_value="wayland"):
                window.present_window(activation_token="token-wl")
                self.assertEqual(os.environ.get("XDG_ACTIVATION_TOKEN"), "token-wl")
                deadline = time.time() + 0.5
                while not window.isVisible() and time.time() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertTrue(window.isVisible())
                self.assertEqual(os.environ.get("XDG_ACTIVATION_TOKEN"), "token-wl")

                window.present_window()
                self.assertNotIn("XDG_ACTIVATION_TOKEN", os.environ)
                deadline = time.time() + 0.5
                while not window.isVisible() and time.time() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertTrue(window.isVisible())
        finally:
            window.close()
            if orig_token is None:
                os.environ.pop("XDG_ACTIVATION_TOKEN", None)
            else:
                os.environ["XDG_ACTIVATION_TOKEN"] = orig_token

    def test_trayless_close_exits_app_exec(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        env = os.environ.copy()
        env["PYTHONPATH"] = repo_root
        env["QT_QPA_PLATFORM"] = "offscreen"

        with tempfile.TemporaryDirectory() as tmpdir:
            key = f"memreduct_test_trayless_{os.getpid()}_{time.time_ns()}"
            lock_path = os.path.join(tmpdir, f"{key}.lock")
            script = textwrap.dedent(f"""
                import sys
                from unittest.mock import patch
                from PyQt6.QtCore import QTimer
                from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
                import memreduct.gui as gui

                gui.SINGLE_INSTANCE_KEY = {key!r}
                gui.SINGLE_INSTANCE_LOCK_PATH = {lock_path!r}

                app = QApplication(["memreduct-test", "-platform", "offscreen"])
                cleaned_up = []
                app.aboutToQuit.connect(lambda: cleaned_up.append(True))

                def close_main_window():
                    assert not app.quitOnLastWindowClosed(), "expected quitOnLastWindowClosed=False"
                    wins = [w for w in app.topLevelWidgets() if isinstance(w, gui.MemReductWindow)]
                    assert len(wins) == 1, f"expected 1 MemReductWindow, got {{len(wins)}}"
                    state["win"] = wins[0]
                    wins[0].close()

                state = {{}}
                QTimer.singleShot(50, close_main_window)
                with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=False), \\
                     patch.object(QSystemTrayIcon, "isVisible", return_value=True):
                    rc = gui.launch_app(start_in_tray=False)

                assert rc == 0, f"expected rc=0, got {{rc}}"
                assert cleaned_up == [True], "aboutToQuit did not fire"
                assert not state["win"].timer.isActive(), "window timer still active after tray-less close"
                # Lock must have been released by on_cleanup
                lock = gui._acquire_instance_lock()
                assert lock is not None, "instance lock was not released on tray-less exit"
                lock.close()
                sys.exit(0)
            """)
            res = subprocess.run(
                [sys.executable, "-c", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(res.returncode, 0, msg=f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")

    def test_tray_available_close_hides_and_show_action_presents(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        env = os.environ.copy()
        env["PYTHONPATH"] = repo_root
        env["QT_QPA_PLATFORM"] = "offscreen"

        with tempfile.TemporaryDirectory() as tmpdir:
            key = f"memreduct_test_show_action_{os.getpid()}_{time.time_ns()}"
            lock_path = os.path.join(tmpdir, f"{key}.lock")
            script = textwrap.dedent(f"""
                import os
                import sys
                from unittest.mock import patch
                from PyQt6.QtCore import QTimer
                from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
                import memreduct.gui as gui

                gui.SINGLE_INSTANCE_KEY = {key!r}
                gui.SINGLE_INSTANCE_LOCK_PATH = {lock_path!r}

                app = QApplication(["memreduct-test", "-platform", "offscreen"])
                state = {{"calls": [], "errors": []}}

                def on_exc(exc_type, exc_val, exc_tb):
                    state["errors"].append(repr(exc_val))
                    sys.__excepthook__(exc_type, exc_val, exc_tb)
                sys.excepthook = on_exc

                def step1_close_to_tray():
                    wins = [w for w in app.topLevelWidgets() if isinstance(w, gui.MemReductWindow)]
                    assert len(wins) == 1, f"expected 1 window, got {{len(wins)}}"
                    win = wins[0]
                    assert win.tray_icon is not None
                    win.close()
                    # With tray available, close must hide window without quitting app.exec()
                    assert not win.isVisible(), "window should hide to tray on close"
                    state["win"] = win
                    QTimer.singleShot(50, step2_trigger_show_action)

                def step2_trigger_show_action():
                    win = state["win"]
                    menu = win.tray_icon.contextMenu()
                    assert menu is not None, "tray menu missing"
                    show_actions = [a for a in menu.actions() if a.text() == "Show Overview"]
                    assert len(show_actions) == 1, f"expected Show Overview action, got {{show_actions}}"
                    show_action = show_actions[0]

                    orig_present = win.present_window
                    def spy_present(*args, **kwargs):
                        state["calls"].append((args, kwargs))
                        return orig_present(*args, **kwargs)
                    win.present_window = spy_present

                    # 1. Standard trigger() emits triggered(False)
                    os.environ["XDG_ACTIVATION_TOKEN"] = "stale-token-1"
                    show_action.trigger()
                    assert win.isVisible(), "window should be visible after show_action.trigger()"
                    assert "XDG_ACTIVATION_TOKEN" not in os.environ, "stale token not cleared on trigger()"

                    # 2. Explicit triggered.emit(True) must not pass bool as activation_token or raise TypeError
                    win.hide()
                    os.environ["XDG_ACTIVATION_TOKEN"] = "stale-token-2"
                    show_action.triggered.emit(True)
                    assert win.isVisible(), "window should be visible after show_action.triggered.emit(True)"
                    assert "XDG_ACTIVATION_TOKEN" not in os.environ, "stale token not cleared on triggered(True)"

                    # 3. Minimized window toggled via tray Trigger must restore, not hide
                    win.showMinimized()
                    assert win.isMinimized(), "expected window to be minimized"
                    win.tray_icon.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
                    assert win.isVisible() and not win.isMinimized(), "tray trigger should restore minimized window"

                    app.quit()

                QTimer.singleShot(50, step1_close_to_tray)
                with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True), \\
                     patch.object(QSystemTrayIcon, "isVisible", return_value=True):
                    rc = gui.launch_app(start_in_tray=False)

                assert rc == 0, f"expected rc=0, got {{rc}}"
                assert not state["errors"], f"unexpected errors: {{state['errors']}}"
                assert state["calls"] == [((), {{}}), ((), {{}}), ((), {{}})], f"unexpected present_window calls: {{state['calls']}}"
                assert not state["win"].timer.isActive(), "window timer still active after quit"
                sys.exit(0)
            """)
            res = subprocess.run(
                [sys.executable, "-c", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(res.returncode, 0, msg=f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")

    def test_present_window_wayland_remap_cancellation(self):
        from PyQt6.QtWidgets import QSystemTrayIcon

        orig_token = os.environ.get("XDG_ACTIVATION_TOKEN")
        tray = QSystemTrayIcon()
        window = MemReductWindow(tray_icon=tray)
        try:
            window.show()
            with patch.object(app, "platformName", return_value="wayland"):
                # 1. Explicit hide() during 50ms remap cancels timer (no ghost reopen)
                window.present_window(activation_token="tok-1")
                self.assertFalse(window.isVisible())
                window.hide()
                deadline = time.time() + 0.12
                while time.time() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertFalse(window.isVisible())

                # 2. Close-to-tray during 50ms remap cancels timer (no ghost reopen)
                window.show()
                with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True), \
                     patch.object(QSystemTrayIcon, "isVisible", return_value=True):
                    window.present_window(activation_token="tok-2")
                    window.close()
                    deadline = time.time() + 0.12
                    while time.time() < deadline:
                        app.processEvents()
                        time.sleep(0.01)
                    self.assertFalse(window.isVisible())

                # 3. Rapid double present_window() invokes _show_and_activate only once
                window.show()
                show_calls = []
                orig_show_act = window._show_and_activate
                def spy_show_act():
                    show_calls.append(os.environ.get("XDG_ACTIVATION_TOKEN"))
                    return orig_show_act()
                window._show_and_activate = spy_show_act

                window.present_window(activation_token="tok-3")
                window.present_window()
                deadline = time.time() + 0.12
                while time.time() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertEqual(show_calls, [None])
                self.assertTrue(window.isVisible())
        finally:
            window.prepare_for_quit()
            window.hide()
            if orig_token is None:
                os.environ.pop("XDG_ACTIVATION_TOKEN", None)
            else:
                os.environ["XDG_ACTIVATION_TOKEN"] = orig_token

    def test_post_close_clean_callback_does_not_spawn_worker(self):
        window = MemReductWindow(tray_icon=None)
        window.chk_autothresh.setChecked(True)
        window.spin_thresh.setValue(50)
        window.chk_notif.setChecked(False)
        window.last_auto_clean = 0.0

        real_m = get_memory_info()
        high_m = MagicMock(
            used_percent=95.0,
            used_bytes=real_m.used_bytes,
            total_bytes=real_m.total_bytes,
            free_bytes=real_m.free_bytes,
            available_bytes=real_m.available_bytes,
            cached_bytes=real_m.cached_bytes,
            slab_reclaimable_bytes=real_m.slab_reclaimable_bytes,
            buffers_bytes=real_m.buffers_bytes,
            dirty_bytes=real_m.dirty_bytes,
            total_reclaimable_cache_bytes=real_m.total_reclaimable_cache_bytes,
            swap_total_bytes=real_m.swap_total_bytes,
            swap_used_bytes=real_m.swap_used_bytes,
            swap_used_percent=real_m.swap_used_percent,
        )
        window.close()
        self.assertFalse(window.timer.isActive())
        with patch("memreduct.gui.get_memory_info", return_value=high_m), \
             patch.object(window.cleaner, "clean") as mock_clean:
            window._on_clean_finished(CleanResult(True, 0, real_m, real_m))
            window._on_clean_error("boom")
            window.trigger_manual_clean()
            self.assertIsNone(window.worker)
            mock_clean.assert_not_called()

    def test_quit_action_stops_timer_and_hides_tray(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        env = os.environ.copy()
        env["PYTHONPATH"] = repo_root
        env["QT_QPA_PLATFORM"] = "offscreen"

        with tempfile.TemporaryDirectory() as tmpdir:
            key = f"memreduct_test_quit_action_{os.getpid()}_{time.time_ns()}"
            lock_path = os.path.join(tmpdir, f"{key}.lock")
            script = textwrap.dedent(f"""
                import sys
                from unittest.mock import patch
                from PyQt6.QtCore import QTimer
                from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
                import memreduct.gui as gui

                gui.SINGLE_INSTANCE_KEY = {key!r}
                gui.SINGLE_INSTANCE_LOCK_PATH = {lock_path!r}

                app = QApplication(["memreduct-test", "-platform", "offscreen"])
                captured = {{}}

                def trigger_quit():
                    wins = [w for w in app.topLevelWidgets() if isinstance(w, gui.MemReductWindow)]
                    assert len(wins) == 1
                    w = wins[0]
                    captured["win"] = w
                    assert w.timer.isActive()
                    quit_acts = [a for a in w.tray_icon.contextMenu().actions() if a.text() == "Quit Mem Reduct"]
                    assert len(quit_acts) == 1
                    quit_acts[0].trigger()

                QTimer.singleShot(50, trigger_quit)
                with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
                    rc = gui.launch_app(start_in_tray=False)

                assert rc == 0, f"expected rc=0, got {{rc}}"
                assert not captured["win"].timer.isActive(), "window timer still active after quit_action"
                assert not captured["win"].tray_icon.isVisible(), "tray icon still visible after quit_action"
                sys.exit(0)
            """)
            res = subprocess.run(
                [sys.executable, "-c", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(res.returncode, 0, msg=f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")

if __name__ == "__main__":
    unittest.main()
