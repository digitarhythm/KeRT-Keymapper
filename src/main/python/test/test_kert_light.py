# SPDX-License-Identifier: GPL-2.0-or-later
"""KeRT Light, the default theme: upstream's Light with the window and key colours swapped; KeRT Color is now
KeRT Dark (docs/kert-light-dark-spec.md)."""
import os
import sys

import pytest
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(__file__))

SILVER, CREAM = "#c0c0c0", "#efebe7"


@pytest.fixture
def theme(qtbot):
    import branding_theme
    import themes
    branding_theme.register()
    yield themes.Theme.set_theme
    themes.Theme.set_theme(branding_theme.DEFAULT_THEME)


def contrast(a, b):
    def lum(c):
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (c.redF(), c.greenF(), c.blueF())]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    hi, lo = sorted((lum(QColor(a)), lum(QColor(b))), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_window_and_keys_are_swapped(theme):
    import key_style
    theme("Light")
    light = QApplication.palette().color(QPalette.Window), QColor(key_style.KEY_FACE)
    assert light == (QColor(CREAM), QColor(SILVER)), "upstream's Light is unchanged"
    theme("KeRT Light")
    pal = QApplication.palette()
    assert (pal.color(QPalette.Window), QColor(key_style.KEY_FACE)) == (light[1], light[0])
    assert pal.color(QPalette.Button) == QColor(SILVER), "Light's buttons have the window colour"
    assert key_style.face_css() == "rgba(239, 235, 231, 255)"


def test_other_colours_come_from_light(theme):
    import branding_theme
    import themes
    ours, light = dict(branding_theme.BRAND_THEMES)["KeRT Light"], dict(themes.themes)["Light"]
    changed = {QPalette.Window, QPalette.Button, (QPalette.Active, QPalette.Button), QPalette.Mid}
    changed |= {(QPalette.Disabled, r) for r in (QPalette.ButtonText, QPalette.WindowText, QPalette.Text)}
    for role, colour in light.items():
        if role not in changed:
            assert QColor(ours[role]) == QColor(colour), role


def test_everything_can_be_read(theme):
    import key_style
    theme("KeRT Light")
    pal = QApplication.palette()
    window = pal.color(QPalette.Window)
    assert contrast(pal.color(QPalette.WindowText), window) >= 7
    disabled = pal.color(QPalette.Disabled, QPalette.WindowText)
    assert contrast(disabled, window) >= 2 and disabled != pal.color(QPalette.WindowText)
    assert pal.color(QPalette.Mid).lightness() < window.lightness() - 30, "the boxes' outline shows"
    for face in (key_style.KEY_FACE, key_style.KEY_HOVER_FACE, key_style.KEY_MASK_FACE):
        assert contrast(key_style.KEY_LEGEND, face) >= 7, face
        assert contrast(key_style.override_color(), face) >= 4.5, face
    face = QColor(key_style.KEY_FACE).lightness()
    assert QColor(key_style.KEY_HOVER_FACE).lightness() < face < QColor(key_style.KEY_MASK_FACE).lightness()


def test_key_colours_follow_the_theme(theme):
    import key_style
    for name, face in (("KeRT Light", CREAM), ("KeRT Dark", SILVER), ("KeRT Light", CREAM), ("Nord", SILVER),
                       ("KeRT Light", CREAM), ("System", SILVER)):
        theme(name)
        assert QColor(key_style.KEY_FACE) == QColor(face), name
        assert key_style.face_css() in QApplication.instance().styleSheet(), name


def test_kert_light_has_the_kert_look(theme):
    import branding_theme
    import themes
    theme("KeRT Light")
    mid = dict(branding_theme.BRAND_THEMES)["KeRT Light"][QPalette.Mid]
    assert "border: 3px solid %s;" % mid in QApplication.instance().styleSheet()
    assert themes.Theme.mask_light_factor() == 103, "a light theme"


def test_a_saved_kert_color_becomes_kert_dark(theme):
    import branding_theme
    assert branding_theme.resolve_theme("KeRT Color") == "KeRT Dark"
    assert branding_theme.resolve_theme("KeRT Dark") == "KeRT Dark"
    for nothing in (None, "", "Nope"):
        assert branding_theme.resolve_theme(nothing) == "KeRT Light"


def test_keymap_keys_are_drawn_in_cream(qtbot, theme):
    from test_gui import prepare, FAKE_KEYBOARD
    mw, _ = prepare(qtbot, FAKE_KEYBOARD)
    theme("KeRT Light")
    qtbot.waitUntil(lambda: mw.keymap_editor.container.isVisible())
    c = mw.keymap_editor.container
    image = c.grab().toImage()
    dpr = image.devicePixelRatio()
    seen = {QColor(image.pixel(x, y)).name() for x in range(0, image.width(), 4) for y in range(0, image.height(), 4)}
    assert CREAM in seen and SILVER in seen, (sorted(seen)[:20], dpr)
