"""Keep keyboard controls responsive in the presence of mouse reports."""

import curses
from unittest.mock import Mock

from oneshot_batch_tui import LOG_WINDOW, ActiveLog, read_dashboard_key


def test_mouse_reports_are_discarded_before_keyboard_input(monkeypatch):
    screen = Mock()
    screen.getch.side_effect = [curses.KEY_MOUSE, curses.KEY_MOUSE, ord(" ")]
    getmouse = Mock()
    monkeypatch.setattr(curses, "getmouse", getmouse)
    monkeypatch.setattr("oneshot_batch_tui.time.monotonic", lambda: 0)

    assert read_dashboard_key(screen) == ord(" ")
    assert getmouse.call_count == 2


def test_mouse_burst_yields_to_batch_runner(monkeypatch):
    screen = Mock()
    screen.getch.return_value = curses.KEY_MOUSE
    getmouse = Mock(side_effect=curses.error)
    monkeypatch.setattr(curses, "getmouse", getmouse)
    monkeypatch.setattr("oneshot_batch_tui.time.monotonic", lambda: 0)

    assert read_dashboard_key(screen) == -1
    assert getmouse.call_count == 32


def test_active_log_tracks_stage_and_last_output_across_large_logs(tmp_path):
    path = tmp_path / "host.log"
    progress = ActiveLog(path)
    assert progress.read_progress() == ("Preparing", None)

    path.write_bytes(
        b"Sleeping 14 minutes to allow host to finish OS installation...\n"
        b"Checking SSH connectivity to host...\n"
        b"Running bootstrap script on host to converge...\n"
        + b"Puppet output\n"
        * (LOG_WINDOW // 14 + 5)
    )
    modified = path.stat().st_mtime
    assert progress.read_progress() == ("Reading log", modified)
    assert progress.read_progress() == ("Bootstrap", modified)

    # A new watcher can recover the stage even after it scrolls out of the tail.
    reopened = ActiveLog(path)
    reopened.read_progress()
    assert reopened.read_progress() == ("Bootstrap", modified)


def test_active_log_resets_stage_for_retry_and_waits_for_complete_marker(tmp_path):
    path = tmp_path / "host.log"
    path.write_bytes(b"Running bootstrap script on host to converge...\n")
    progress = ActiveLog(path)
    assert progress.read_progress()[0] == "Bootstrap"

    with path.open("ab") as log:
        log.write(b"2026-12-11T09:15:00+00:00 $ ./oneshot_linux.sh\nOS install")
    assert progress.read_progress()[0] == "Preparing"

    with path.open("ab") as log:
        log.write(b" wait: 14m 00s remaining\n")
    assert progress.read_progress()[0] == "OS install wait"
