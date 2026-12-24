# SPDX-License-Identifier: GPL-2.0-or-later
"""The tests can never reach a keyboard plugged into this computer (conftest.py,
docs/test-device-guard-spec.md). These tests only look at which module is in use; they open nothing
unless the guard is in place."""
import sys

import pytest


def guard():
    import hid
    assert getattr(hid, "KERT_TEST_GUARD", False), "the real hid module is loaded: conftest.py is not in effect"
    return hid


def test_every_way_to_the_keyboard_is_the_guard():
    import hidraw
    import util
    import vial_device
    g = guard()
    assert hidraw is g and util.hid is g and vial_device.hid is g
    # a pure Python stand-in: no compiled hidapi behind it
    assert not hasattr(g, "__file__")
    assert sys.modules["hid"] is g and sys.modules["hidraw"] is g


def test_nothing_is_listed_and_nothing_opens():
    g = guard()
    fresh = g.make_guard()      # as at the start of a run, whatever mocks earlier tests installed
    assert fresh.enumerate() == []
    dev = fresh.device()
    for call in (lambda: dev.open_path(b"x"), lambda: dev.open(1, 2), lambda: dev.write(b"\0" * 33),
                 lambda: dev.read(32), lambda: dev.send_feature_report(b"\0")):
        with pytest.raises(AssertionError, match="real keyboard"):
            call()


def test_mocks_on_hidraw_reach_the_app():
    """test_gui.prepare() mocks "hidraw"; on macOS the app uses "hid", so the mock missed it and the app opened
    the real keyboards (2026-12-25)"""
    import hidraw
    import util
    guard()
    assert hidraw.__dict__ is util.hid.__dict__
