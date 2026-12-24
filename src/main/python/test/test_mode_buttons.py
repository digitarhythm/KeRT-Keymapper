# SPDX-License-Identifier: GPL-2.0-or-later
"""Two large mode buttons right of the header logo (2026-10-10, docs/mode-buttons-spec.md):
- "Key mapping": the Keymap editor alone, no tab bar;
- "Definitions": the other editors' tabs (no Keymap tab), Macros selected by default.
Keymap no longer sits in one row with the definition tabs, so the two modes do not mix."""
import os
import sys
import xml.etree.ElementTree as ET

from PyQt5.QtCore import Qt

sys.path.insert(0, os.path.dirname(__file__))


def window(qtbot):
    from test_gui import prepare, FAKE_KEYBOARD
    mw, vk = prepare(qtbot, FAKE_KEYBOARD, combos=[[0, 0, 0, 0, 0]], tap_dance=[[0, 0, 0, 0, 200]])
    qtbot.waitUntil(lambda: mw.centralWidget().isVisible())
    return mw


def labels(mw):
    return [mw.tabs.tabText(i) for i in range(mw.tabs.count())]


def test_buttons_right_of_the_logo(qtbot):
    from PyQt5.QtWidgets import QPushButton
    mw = window(qtbot)
    km, df = mw.btn_mode_keymap, mw.btn_mode_definitions
    assert isinstance(km, QPushButton) and isinstance(df, QPushButton)
    assert km.text() == "Key mapping" and df.text() == "Definitions"
    logo = mw.lbl_logo_image
    gx = lambda w: w.mapToGlobal(w.rect().topLeft()).x()
    assert gx(logo) + logo.width() <= gx(km) < gx(df), "right of the logo, Key mapping first"
    assert gx(df) + df.width() < gx(mw.combobox_devices), "left of the keyboard selector"
    # large: as tall as the keyboard selector, a font a little larger than the default and a little smaller
    # than the selector's (2026-10-10), both buttons as wide as each other
    # a little slimmer than the keyboard selector (2026-10-10), still taller than their text
    sel = mw.combobox_devices.minimumHeight()
    assert km.height() == df.height() and int(sel * 0.7) <= km.height() <= int(sel * 0.85)
    assert km.height() > km.fontMetrics().height() + 6
    assert mw.font().pointSizeF() < km.font().pointSizeF() < mw.combobox_devices.font().pointSizeF()
    assert df.font().pointSizeF() == km.font().pointSizeF()
    assert km.width() == df.width()
    # more room left and right of the text (2026-10-10): each side at least MODE_SIDE_MARGIN more than the
    # style's own padding
    import main_window
    assert main_window.MODE_SIDE_MARGIN >= 10
    for b in (km, df):
        text = b.fontMetrics().horizontalAdvance(b.text())
        assert b.width() - text >= 2 * main_window.MODE_SIDE_MARGIN + 16, (b.text(), b.width(), text)
    assert km.isCheckable() and df.isCheckable()


def test_starts_in_key_mapping_mode(qtbot):
    mw = window(qtbot)
    assert mw.mode == "keymap"
    assert mw.btn_mode_keymap.isChecked() and not mw.btn_mode_definitions.isChecked()
    assert labels(mw) == ["Keymap"]
    assert not mw.tabs.tabBar().isVisible(), "no tab bar in this mode"
    assert mw.tabs.currentWidget().editor is mw.keymap_editor


def test_definitions_show_the_other_tabs_macros_first(qtbot):
    mw = window(qtbot)
    qtbot.mouseClick(mw.btn_mode_definitions, Qt.LeftButton)
    qtbot.waitUntil(lambda: mw.mode == "definitions" and not mw.busy_overlay_shown(), timeout=2000)
    assert mw.btn_mode_definitions.isChecked() and not mw.btn_mode_keymap.isChecked()
    shown = labels(mw)
    assert "Keymap" not in shown
    assert shown == [lbl for c, lbl in mw.editors if c.valid() and lbl != "Keymap"]
    assert {"Macros", "Tap Dance", "Combos"} <= set(shown)
    # the order (2026-10-10): Tap Dance, HostOS, Combos, Macros, Key Overrides, Alt Repeat Key, QMK Settings,
    # Matrix tester, then the ones only some keyboards have
    order = [lbl for c, lbl in mw.editors if lbl != "Keymap"]
    assert order[:8] == ["Tap Dance", "HostOS", "Combos", "Macros", "Key Overrides", "Alt Repeat Key",
                         "QMK Settings", "Matrix tester"]
    assert mw.tabs.tabText(mw.tabs.currentIndex()) == "Tap Dance", "Tap Dance selected by default (2026-10-10)"
    assert mw.tabs.tabBar().isVisible()
    # back to Key mapping
    qtbot.mouseClick(mw.btn_mode_keymap, Qt.LeftButton)
    qtbot.waitUntil(lambda: mw.mode == "keymap" and not mw.busy_overlay_shown(), timeout=2000)
    assert labels(mw) == ["Keymap"] and not mw.tabs.tabBar().isVisible()
    assert mw.tabs.currentWidget().editor is mw.keymap_editor


def test_definitions_open_on_tap_dance_each_time(qtbot):
    mw = window(qtbot)
    mw.set_mode("definitions")
    mw.tabs.setCurrentIndex(labels(mw).index("Combos"))
    mw.set_mode("keymap")
    mw.set_mode("definitions")
    assert mw.tabs.tabText(mw.tabs.currentIndex()) == "Tap Dance"


def test_checked_mode_button_shows_in_every_theme(qtbot):
    """the checked mode button is filled with the theme's highlight (and its text colour), in any theme -
    KeRT Color's stylesheet does it for every checked button, the others get a rule of their own (2026-10-10)"""
    import re
    import branding_theme
    import themes
    from PyQt5.QtGui import QColor, QPalette
    from PyQt5.QtWidgets import QApplication
    mw = window(qtbot)
    assert mw.btn_mode_keymap.property("modeButton") and mw.btn_mode_definitions.property("modeButton")
    try:
        for name in ("Dark", "Light", "Nord", "KeRT Color"):
            themes.Theme.set_theme(name)
            css = QApplication.instance().styleSheet()
            rule = re.search(r'QPushButton\[modeButton="true"\]:checked\s*\{([^}]*)\}', css)
            if name == "KeRT Color":
                assert rule is None, "KeRT Color keeps its own look for checked buttons"
                assert re.search(r"QPushButton:checked[^{]*\{[^}]*background-color", css)
                continue
            assert rule and "palette(highlight)" in rule.group(1) and "palette(highlighted-text)" in rule.group(1), name
            btn = mw.btn_mode_keymap
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            img = btn.grab().toImage()
            c = QColor(img.pixel(6, btn.height() // 2))       # just inside the left edge, clear of the text
            hl = QApplication.palette().color(QPalette.Highlight)
            assert abs(c.red() - hl.red()) + abs(c.green() - hl.green()) + abs(c.blue() - hl.blue()) <= 30, \
                (name, c.name(), hl.name())
    finally:
        themes.Theme.set_theme("KeRT Color")


def test_editors_kept_between_modes(qtbot):
    """switching modes reuses the editors' containers (no rebuild: it is slow in the browser)"""
    mw = window(qtbot)
    keymap_page = mw.tabs.widget(0)
    mw.set_mode("definitions")
    macros_page = mw.tabs.currentWidget()
    mw.set_mode("keymap")
    assert mw.tabs.widget(0) is keymap_page
    mw.set_mode("definitions")
    assert mw.tabs.currentWidget() is macros_page


def test_mode_buttons_translated():
    path = os.path.join(os.path.dirname(__file__), "../../resources/base/translations/kert_ja.ts")
    root = ET.parse(path).getroot()
    found = {m.find("source").text: m.find("translation").text
             for ctx in root.findall("context") if ctx.find("name").text == "MainWindow"
             for m in ctx.findall("message")}
    assert found.get("Key mapping") == "キーマッピング"
    assert found.get("Definitions") == "各種定義"
    # the Definitions tabs (2026-10-10)
    for en, ja in (("Tap Dance", "タップダンス"), ("HostOS", "ホストOS"), ("Combos", "コンボ"), ("Macros", "マクロ"),
                   ("Key Overrides", "キー上書き"), ("Alt Repeat Key", "代替キー"), ("QMK Settings", "QMK設定"),
                   ("Matrix tester", "キーテスター")):
        assert found.get(en) == ja, en


def test_mode_click_covers_the_window_while_switching(qtbot, monkeypatch):
    """a mode button click can take a while (more so in the browser): a translucent black cover with a
    spinner (widgets/busy_overlay.py) shows at once, the mode switches a moment later under it, the new page
    is painted, then the cover goes (2026-10-10)"""
    mw = window(qtbot)
    switched = []
    original = mw.set_mode
    monkeypatch.setattr(mw, "set_mode", lambda mode: (switched.append((mode, mw.busy_overlay_shown())),
                                                      original(mode)))
    qtbot.mouseClick(mw.btn_mode_definitions, Qt.LeftButton)
    assert mw.busy_overlay_shown(), "the cover comes at once"
    assert switched == [] and mw.mode == "keymap", "the switch waits for the cover to show"
    qtbot.waitUntil(lambda: mw.mode == "definitions" and not mw.busy_overlay_shown(), timeout=2000)
    assert switched == [("definitions", True)], "switched under the cover"
    # the button of the current mode does nothing
    qtbot.mouseClick(mw.btn_mode_definitions, Qt.LeftButton)
    assert not mw.busy_overlay_shown() and switched == [("definitions", True)]


def test_web_mode_cover_is_drawn_by_the_page(qtbot, monkeypatch):
    import types
    sent = []
    # save_keyboard_name: the keyboard's connection may finish after the platform switch below
    monkeypatch.setitem(sys.modules, "vialglue", types.SimpleNamespace(busy=sent.append,
                                                                       save_keyboard_name=lambda name: None))
    mw = window(qtbot)
    monkeypatch.setattr(sys, "platform", "emscripten")      # busy_overlay.set_busy asks the page then
    mw.choose_mode("definitions")
    assert sent == [1]
    qtbot.waitUntil(lambda: mw.mode == "definitions" and sent == [1, 0], timeout=2000)


def test_version_right_of_definitions(qtbot):
    """the app's version, e.g. "ver 1.5.3", right of the Definitions button (2026-11-07)"""
    import json
    from PyQt5.QtWidgets import QLabel
    mw = window(qtbot)
    settings = os.path.join(os.path.dirname(__file__), "../../../build/settings/base.json")
    with open(settings) as f:
        version = json.load(f)["version"]
    lbl = mw.lbl_version
    assert isinstance(lbl, QLabel) and lbl.isVisible()
    assert lbl.text() == "ver " + version
    df = mw.btn_mode_definitions
    gx = lambda w: w.mapToGlobal(w.rect().topLeft()).x()
    gy = lambda w: w.mapToGlobal(w.rect().center()).y()
    assert gx(df) + df.width() <= gx(lbl), "right of Definitions"
    assert gx(lbl) + lbl.width() < gx(mw.combobox_devices), "left of the keyboard selector"
    assert abs(gy(lbl) - gy(df)) <= 2, "centred on the mode buttons"
    assert lbl.font().pointSizeF() <= df.font().pointSizeF()


def test_app_version_source():
    """build_settings (base.json) first, then QApplication.applicationVersion(), else nothing"""
    import types
    from PyQt5.QtWidgets import QApplication
    import main_window
    app = QApplication.instance()
    saved = app.applicationVersion()
    try:
        app.setApplicationVersion("9.9.9")
        assert main_window.app_version(types.SimpleNamespace(build_settings={"version": "1.2.3"})) == "1.2.3"
        assert main_window.app_version(types.SimpleNamespace()) == "9.9.9"
        assert main_window.app_version(types.SimpleNamespace(build_settings={})) == "9.9.9"
        app.setApplicationVersion("")
        assert main_window.app_version(types.SimpleNamespace()) == ""
    finally:
        app.setApplicationVersion(saved)


def test_version_does_not_widen_the_window(qtbot):
    """the version label gives way in a narrow window: the header (and so the window) can get as narrow as
    without it, so portrait windows stay possible (2026-11-07)"""
    import main_window
    mw = window(qtbot)

    def header_min():
        mw.layout_header.invalidate()
        return mw.layout_header.minimumSize().width()

    with_label = header_min()
    mw.lbl_version.hide()
    without_label = header_min()
    mw.lbl_version.show()
    assert with_label - without_label <= main_window.VERSION_SPACING + 1, (with_label, without_label)
