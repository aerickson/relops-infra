"""Keep keyboard controls responsive in the presence of mouse reports."""

import curses
from unittest.mock import Mock

from oneshot_batch_tui import read_dashboard_key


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
