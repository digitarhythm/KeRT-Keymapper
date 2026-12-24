# SPDX-License-Identifier: GPL-2.0-or-later
"""Keeps the tests away from the keyboards plugged into this computer (docs/test-device-guard-spec.md).

pytest loads this file before any test module, so the app's `import hid` (macOS, Windows) and
`import hidraw` (Linux) both get the one stand-in below and the compiled hidapi is never loaded. It lists
no keyboard and refuses to open one; tests put their own mock keyboard on it (test_gui.prepare)."""
import sys
import types


def make_guard():
    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to use a real keyboard (see test/conftest.py)")

    class device:
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return refuse

        def close(self):
            pass

    guard = types.ModuleType("hid", "test stand-in for hidapi: reaches no hardware")
    guard.KERT_TEST_GUARD = True
    guard.enumerate = lambda *args, **kwargs: []
    guard.device = device
    guard.make_guard = make_guard
    return guard


# the app must not have been imported yet: it would keep the real module
for _name in ("hidproxy", "util", "vial_device"):
    if _name in sys.modules:
        raise RuntimeError("{} was imported before test/conftest.py; not running the tests, they could reach "
                           "a real keyboard".format(_name))

sys.modules["hid"] = sys.modules["hidraw"] = make_guard()
