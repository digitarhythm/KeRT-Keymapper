# SPDX-License-Identifier: GPL-2.0-or-later
"""The "About KeRT-Keymapper" box shows the app's version, in the browser too, where
QApplication.applicationVersion() is empty (2026-12-26, docs/mode-buttons-spec.md section 13)."""
import json
import os
import sys

import pytest
from PyQt5.QtWidgets import QApplication, QMessageBox

sys.path.insert(0, os.path.dirname(__file__))
BASE = os.path.join(os.path.dirname(__file__), "../../../build/settings/base.json")


@pytest.mark.parametrize("platform", ["darwin", "win32", "emscripten"])
def test_about_box_shows_the_version(qtbot, monkeypatch, platform):
    import branding
    from test_gui import prepare, FAKE_KEYBOARD
    with open(BASE, encoding="utf-8") as f:
        version = json.load(f)["version"]
    mw, _ = prepare(qtbot, FAKE_KEYBOARD)
    before = QApplication.applicationVersion()
    shown = []
    monkeypatch.setattr(QMessageBox, "about", lambda parent, title, text: shown.append(text))
    monkeypatch.setattr(QMessageBox, "show", lambda box: shown.append(box.text()))
    try:
        QApplication.setApplicationVersion("")          # as in the browser
        with monkeypatch.context() as m:
            m.setattr(sys, "platform", platform)
            mw.about_vial()
    finally:
        QApplication.setApplicationVersion(before)
    assert len(shown) == 1
    assert shown[0].startswith("{} {}<br>".format(branding.APP_NAME, version)), shown[0][:60]
