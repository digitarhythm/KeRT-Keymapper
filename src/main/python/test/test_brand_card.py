# SPDX-License-Identifier: GPL-2.0-or-later
"""The header's keyboard picture and title logo sit on one white card with 6px corners and a
2px black outline, in any theme
(2026-12-26, docs/mode-buttons-spec.md section 12)."""
import os
import sys

from PyQt5.QtCore import QPoint, QRect
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(__file__))


def window(qtbot):
    from test_gui import prepare, FAKE_KEYBOARD
    mw, _ = prepare(qtbot, FAKE_KEYBOARD)
    mw.resize(1300, 800)
    qtbot.waitUntil(lambda: mw.centralWidget().isVisible() and mw.brand_card.width() > 50)
    return mw


def test_card_holds_the_picture_and_the_logo(qtbot):
    mw = window(qtbot)
    card = mw.brand_card
    inner = card.rect().adjusted(8, 4, -8, -4)
    for lbl in (mw.lbl_select_keyboard, mw.lbl_logo_image):
        pm = lbl.pixmap()
        rect = QRect(lbl.mapTo(card, QPoint(0, 0)), lbl.size())
        assert inner.contains(rect), (rect, inner)
        assert rect.width() >= pm.width() and rect.height() >= pm.height(), "nothing is cut off"
    assert card.height() == mw.combobox_devices.minimumHeight(), "the header gets no taller"
    right = card.mapTo(mw, QPoint(card.width(), 0)).x()
    assert right <= mw.btn_mode_keymap.mapTo(mw, QPoint(0, 0)).x(), "the mode buttons stay outside"


def test_card_is_white_with_round_corners_in_every_theme(qtbot):
    import branding_theme
    import themes
    mw = window(qtbot)
    card = mw.brand_card
    try:
        for name in ("KeRT Light", "KeRT Dark", "Light", "Dark", "Nord", "System"):
            themes.Theme.set_theme(name)
            QApplication.processEvents()
            img = mw.grab(QRect(card.mapTo(mw, QPoint(0, 0)), card.size())).toImage()
            r = img.devicePixelRatio()
            w, h = card.width(), card.height()

            def at(x, y):
                return QColor(img.pixel(int((x + 0.5) * r), int((y + 0.5) * r)))

            window_colour = QApplication.palette().color(QPalette.Window)
            for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
                assert at(x, y) == window_colour, (name, "a round corner", x, y, at(x, y).name())
            # a 6px corner: straight again 6px from the corner; the outline is 2px wide on every side
            for d, colour in ((0, "#000000"), (1, "#000000"), (2, "#ffffff"), (3, "#ffffff")):
                for x, y in ((8, d), (d, 8), (w - 9, d), (w - 1 - d, 8), (8, h - 1 - d), (d, h - 9)):
                    assert at(x, y) == QColor(colour), (name, d, x, y, at(x, y).name())
    finally:
        themes.Theme.set_theme(branding_theme.DEFAULT_THEME)
