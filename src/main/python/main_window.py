# SPDX-License-Identifier: GPL-2.0-or-later
import logging
import platform
from json import JSONDecodeError

from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtCore import Qt, QSettings, QStandardPaths, QTimer, QRect, QT_VERSION_STR
from PyQt5.QtWidgets import QWidget, QComboBox, QToolButton, QHBoxLayout, QVBoxLayout, QMainWindow, QAction, qApp, \
    QFileDialog, QDialog, QTabWidget, QActionGroup, QMessageBox, QLabel, QSizePolicy, QPushButton, QButtonGroup

import os
import sys

from about_keyboard import AboutKeyboard
from autorefresh.autorefresh import Autorefresh
from editor.alt_repeat_key import AltRepeatKey
from editor.combos import Combos
from constants import WINDOW_WIDTH, WINDOW_HEIGHT
from widgets.editor_container import EditorContainer
from widgets import busy_overlay, tab_fade, key_shadow
from editor.firmware_flasher import FirmwareFlasher
from editor.key_override import KeyOverride
from protocol.keyboard_comm import ProtocolError
from editor.keymap_editor import KeymapEditor
from keymaps import KEYMAPS
from editor.layout_editor import LayoutEditor
from editor.macro_recorder import MacroRecorder
from editor.qmk_settings import QmkSettings
from editor.rgb_configurator import RGBConfigurator
from tabbed_keycodes import TabbedKeycodes
from editor.tap_dance import TapDance
from editor.host_os import HostOS
from unlocker import Unlocker
from util import tr, EXAMPLE_KEYBOARDS, KeycodeDisplay, EXAMPLE_KEYBOARD_PREFIX
from vial_device import VialKeyboard, DeviceOpenError
from editor.matrix_test import MatrixTest

import themes
import branding_theme

import branding
import startup_progress
from widgets.device_combobox import DeviceComboBox

# a theme pick: the cover shows this long before the theme is applied (the browser paints it meanwhile)
THEME_COVER_MS = 50
# the header's mode buttons use the keyboard selector's font this many points smaller, and are this much
# as tall as it (2026-10-10)
MODE_FONT_SMALLER = 2
MODE_HEIGHT_RATIO = 0.8
# extra room left and right of the mode buttons' text, each side, in pixels (2026-10-10)
MODE_SIDE_MARGIN = 12
# the app's version right of the mode buttons: this many points smaller than their font, this far from
# them, in pixels (2026-11-07)
VERSION_FONT_SMALLER = 2
VERSION_SPACING = 10


def app_version(appctx):
    """The app's version: build_settings (src/build/settings/base.json, read by fbs and by webmain in the
    browser, where applicationVersion() is not set), else QApplication.applicationVersion(), else "" """
    settings = getattr(appctx, "build_settings", None) or {}
    return settings.get("version") or qApp.applicationVersion()


# inner margin of the header row (keyboard selector), in pixels
HEADER_MARGIN = 6
# height of the keyboard selector (and the icon / logo scaled to it) relative to a default combobox;
# was 2.0, reduced to 70% of that on 2026-09-22 to make the header slimmer
HEADER_HEIGHT_FACTOR = 1.4


class MainWindow(QMainWindow):

    def __init__(self, appctx):
        super().__init__()
        self.appctx = appctx

        self.ui_lock_count = 0

        self.settings = QSettings(branding.APP_ORG, branding.APP_NAME)
        if self.settings.value("size", None):
            self.resize(self.settings.value("size"))
        else:
            self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)

        _pos = self.settings.value("pos", None)
        # NOTE: QDesktopWidget is obsolete, but QApplication.screenAt only usable in Qt 5.10+
        if _pos and qApp.desktop().geometry().contains(QRect(_pos, self.size())):
        #if _pos and qApp.screenAt(_pos) and qApp.screenAt(_pos + (self.rect().bottomRight())):
            self.move(self.settings.value("pos"))

        if self.settings.value("maximized", False, bool):
            self.showMaximized()

        branding_theme.register()
        branding_theme.set_check_image(appctx.get_resource("check.svg"))
        themes.Theme.set_theme(self.get_theme())

        self.combobox_devices = DeviceComboBox()
        # the keyboard selector is the first thing to read: a larger font and twice the usual height
        font = self.combobox_devices.font()
        font.setPointSize(font.pointSize() + 4)
        self.combobox_devices.setFont(font)
        # never below what the two text lines (owner above keyboard name) need
        self.combobox_devices.setMinimumHeight(max(round(HEADER_HEIGHT_FACTOR * QComboBox().sizeHint().height()),
                                                   self.combobox_devices.sizeHint().height()))
        # as wide as the longest keyboard name, no wider
        self.combobox_devices.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.combobox_devices.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.combobox_devices.currentIndexChanged.connect(self.on_device_selected)

        self.btn_refresh_devices = QToolButton()
        self.btn_refresh_devices.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.btn_refresh_devices.setText(tr("MainWindow", "Refresh"))
        self.btn_refresh_devices.clicked.connect(self.on_click_refresh)
        # same font and height as the keyboard selector; as wide as its text needs
        self.btn_refresh_devices.setFont(self.combobox_devices.font())
        self.btn_refresh_devices.setFixedHeight(self.combobox_devices.minimumHeight())

        # keyboard icon in front of the selector, scaled to the selector's height
        self.lbl_select_keyboard = QLabel()
        icon_pixmap = QPixmap(appctx.get_resource("keyboard-icon.png"))
        if not icon_pixmap.isNull():
            self.lbl_select_keyboard.setPixmap(icon_pixmap.scaledToHeight(
                self.combobox_devices.minimumHeight(), Qt.SmoothTransformation))
        self.lbl_select_keyboard.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_select_keyboard.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

        # logo image at the left of the header, scaled to the selector's height
        self.lbl_logo_image = QLabel()
        logo_pixmap = QPixmap(appctx.get_resource("kert-keymapper.png"))
        if not logo_pixmap.isNull():
            self.lbl_logo_image.setPixmap(logo_pixmap.scaledToHeight(
                self.combobox_devices.minimumHeight(), Qt.SmoothTransformation))
        self.lbl_logo_image.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        layout_combobox = QHBoxLayout()
        layout_combobox.setContentsMargins(HEADER_MARGIN, HEADER_MARGIN, HEADER_MARGIN, HEADER_MARGIN)
        self.layout_header = layout_combobox
        layout_combobox.addWidget(self.lbl_select_keyboard, 0)
        layout_combobox.addSpacing(6)
        layout_combobox.addWidget(self.lbl_logo_image, 0)
        # the two modes, right of the logo (docs/mode-buttons-spec.md): the keymap alone, or the other
        # editors' tabs - so that Keymap does not sit in one row with the definition tabs
        self.btn_mode_keymap = QPushButton(tr("MainWindow", "Key mapping"))
        self.btn_mode_definitions = QPushButton(tr("MainWindow", "Definitions"))
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        # a little smaller than the keyboard selector's font (2026-10-10), both buttons as wide as the wider
        mode_font = self.combobox_devices.font()
        mode_font.setPointSize(mode_font.pointSize() - MODE_FONT_SMALLER)
        for btn, mode in ((self.btn_mode_keymap, "keymap"), (self.btn_mode_definitions, "definitions")):
            btn.setCheckable(True)
            btn.setProperty("modeButton", True)     # filled with the highlight when checked, in any theme
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setFont(mode_font)
            btn.setFixedHeight(round(self.combobox_devices.minimumHeight() * MODE_HEIGHT_RATIO))
            btn.clicked.connect(lambda checked, m=mode: self.choose_mode(m))
            self.mode_group.addButton(btn)
        mode_width = max(self.btn_mode_keymap.sizeHint().width(),
                         self.btn_mode_definitions.sizeHint().width()) + 2 * MODE_SIDE_MARGIN
        self.btn_mode_keymap.setFixedWidth(mode_width)
        self.btn_mode_definitions.setFixedWidth(mode_width)
        layout_combobox.addSpacing(12)
        layout_combobox.addWidget(self.btn_mode_keymap, 0)
        layout_combobox.addWidget(self.btn_mode_definitions, 0)
        # the app's version, small and muted, right of the mode buttons (docs/mode-buttons-spec.md §10)
        version = app_version(appctx)
        self.lbl_version = QLabel("ver " + version)
        version_font = QFont(mode_font)
        version_font.setPointSize(mode_font.pointSize() - VERSION_FONT_SMALLER)
        self.lbl_version.setFont(version_font)
        self.lbl_version.setEnabled(False)          # the theme's muted (disabled) text colour
        self.lbl_version.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        # its text's width when there is room, but it gives way in a narrow window rather than widening it
        self.lbl_version.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.lbl_version.setMinimumWidth(1)
        self.lbl_version.setVisible(bool(version))
        layout_combobox.addSpacing(VERSION_SPACING)
        layout_combobox.addWidget(self.lbl_version, 0)
        layout_combobox.addStretch(1)   # icon, logo and modes at the left, selector and Refresh at the right
        layout_combobox.addWidget(self.combobox_devices, 0)
        if sys.platform != "emscripten":
            layout_combobox.addWidget(self.btn_refresh_devices, 0)

        self.layout_editor = LayoutEditor()
        self.keymap_editor = KeymapEditor(self.layout_editor)
        self.firmware_flasher = FirmwareFlasher(self)
        self.macro_recorder = MacroRecorder()
        self.tap_dance = TapDance()
        self.host_os = HostOS()
        self.combos = Combos()
        self.key_override = KeyOverride()
        self.alt_repeat_key = AltRepeatKey()
        QmkSettings.initialize(appctx)
        self.qmk_settings = QmkSettings()
        self.matrix_tester = MatrixTest(self.layout_editor)
        self.rgb_configurator = RGBConfigurator()

        # Keymap (Key mapping mode), then the Definitions tabs in this order (2026-10-10); the ones only some
        # keyboards have come last
        self.editors = [(self.keymap_editor, "Keymap"), (self.tap_dance, "Tap Dance"), (self.host_os, "HostOS"),
                        (self.combos, "Combos"), (self.macro_recorder, "Macros"), (self.key_override, "Key Overrides"),
                        (self.alt_repeat_key, "Alt Repeat Key"), (self.qmk_settings, "QMK Settings"),
                        (self.matrix_tester, "Matrix tester"), (self.layout_editor, "Layout"),
                        (self.rgb_configurator, "Lighting"), (self.firmware_flasher, "Firmware updater")]

        Unlocker.global_layout_editor = self.layout_editor
        Unlocker.global_main_window = self

        self.current_tab = None
        self.mode = "keymap"
        self.btn_mode_keymap.setChecked(True)
        self.tab_pages = {}             # editor -> its EditorContainer, kept between modes
        self.tabs = QTabWidget()
        self.tabs.setObjectName("editor_tabs")   # the stylesheet centres this tab bar
        self.tabs.currentChanged.connect(self.on_tab_changed)
        # the layer buttons never sit right of the editor tab bar's left edge (keymap_editor.place_layer_column)
        self.keymap_editor.left_guide = self.tab_bar_left
        self.refresh_tabs()

        no_devices = 'No devices detected. Connect a Vial-compatible device and press "Refresh"<br>' \
                     'or select "File" → "Download VIA definitions" in order to enable support for VIA keyboards.'
        if sys.platform.startswith("linux"):
            no_devices += '<br><br>On Linux you need to set up a custom udev rule for keyboards to be detected. ' \
                          'Follow the instructions linked below:<br>' \
                          '<a href="https://get.vial.today/manual/linux-udev.html">https://get.vial.today/manual/linux-udev.html</a>'
        self.lbl_no_devices = QLabel(tr("MainWindow", no_devices))
        self.lbl_no_devices.setTextFormat(Qt.RichText)
        self.lbl_no_devices.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout()
        layout.addLayout(layout_combobox)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.lbl_no_devices)
        layout.setAlignment(self.lbl_no_devices, Qt.AlignHCenter)
        self.tray_keycodes = TabbedKeycodes()
        self.tray_keycodes.make_tray()
        layout.addWidget(self.tray_keycodes, 1)
        self.tray_keycodes.hide()
        w = QWidget()
        w.setLayout(layout)
        self.setCentralWidget(w)
        # every tab widget (editors, pickers, the tabs inside the editors) fades between pages on a click
        tab_fade.enable_all(self)
        key_shadow.install_all(self)        # and its tabs cast the keys' shadow

        self.init_menu()

        self.autorefresh = Autorefresh()
        self.autorefresh.devices_updated.connect(self.on_devices_updated)

        # cache for via definition files
        self.cache_path = QStandardPaths.writableLocation(QStandardPaths.CacheLocation)
        if not os.path.exists(self.cache_path):
            os.makedirs(self.cache_path)

        # check if the via defitions already exist
        if os.path.isfile(os.path.join(self.cache_path, "via_keyboards.json")):
            with open(os.path.join(self.cache_path, "via_keyboards.json")) as vf:
                data = vf.read()
            try:
                self.autorefresh.load_via_stack(data)
            except JSONDecodeError as e:
                # the saved file is invalid - just ignore this
                logging.warning("Failed to parse stored via_keyboards.json: {}".format(e))

        # make sure initial state is valid
        self.on_click_refresh()

        # browser build: tell the page the app is up, unless the window was built ahead of time
        # (webmain.preload) - then webmain.main announces it once the keyboard is connected
        self.appctx_preloaded = bool(getattr(appctx, "preloaded", False))
        if sys.platform == "emscripten" and not self.appctx_preloaded:
            import vialglue
            QTimer.singleShot(100, vialglue.notify_ready)

    def init_menu(self):
        layout_load_act = QAction(tr("MenuFile", "Load saved layout..."), self)
        layout_load_act.setShortcut("Ctrl+O")
        layout_load_act.triggered.connect(self.on_layout_load)

        layout_save_act = QAction(tr("MenuFile", "Save current layout..."), self)
        layout_save_act.setShortcut("Ctrl+S")
        layout_save_act.triggered.connect(self.on_layout_save)

        sideload_json_act = QAction(tr("MenuFile", "Sideload VIA JSON..."), self)
        sideload_json_act.triggered.connect(self.on_sideload_json)

        download_via_stack_act = QAction(tr("MenuFile", "Download VIA definitions"), self)
        download_via_stack_act.triggered.connect(self.load_via_stack_json)

        load_dummy_act = QAction(tr("MenuFile", "Load dummy JSON..."), self)
        load_dummy_act.triggered.connect(self.on_load_dummy)

        exit_act = QAction(tr("MenuFile", "Exit"), self)
        exit_act.setShortcut("Ctrl+Q")
        exit_act.triggered.connect(self.close)

        file_menu = self.menuBar().addMenu(tr("Menu", "File"))
        file_menu.addAction(layout_load_act)
        file_menu.addAction(layout_save_act)

        if sys.platform != "emscripten":
            file_menu.addSeparator()
            file_menu.addAction(sideload_json_act)
            file_menu.addAction(download_via_stack_act)
            file_menu.addAction(load_dummy_act)
            file_menu.addSeparator()
            file_menu.addAction(exit_act)

        keyboard_unlock_act = QAction(tr("MenuSecurity", "Unlock"), self)
        keyboard_unlock_act.setShortcut("Ctrl+U")
        keyboard_unlock_act.triggered.connect(self.unlock_keyboard)

        keyboard_lock_act = QAction(tr("MenuSecurity", "Lock"), self)
        keyboard_lock_act.setShortcut("Ctrl+L")
        keyboard_lock_act.triggered.connect(self.lock_keyboard)

        keyboard_reset_act = QAction(tr("MenuSecurity", "Reboot to bootloader"), self)
        keyboard_reset_act.setShortcut("Ctrl+B")
        keyboard_reset_act.triggered.connect(self.reboot_to_bootloader)

        keyboard_layout_menu = self.menuBar().addMenu(tr("Menu", "Keyboard layout"))
        keymap_group = QActionGroup(self)
        selected_keymap = self.settings.value("keymap")
        for idx, keymap in enumerate(KEYMAPS):
            act = QAction(tr("KeyboardLayout", keymap[0]), self)
            act.triggered.connect(lambda checked, x=idx: self.change_keyboard_layout(x))
            act.setCheckable(True)
            if selected_keymap == keymap[0]:
                self.change_keyboard_layout(idx)
                act.setChecked(True)
            keymap_group.addAction(act)
            keyboard_layout_menu.addAction(act)
        # check "QWERTY" if nothing else is selected
        if keymap_group.checkedAction() is None:
            keymap_group.actions()[0].setChecked(True)

        self.security_menu = self.menuBar().addMenu(tr("Menu", "Security"))
        self.security_menu.addAction(keyboard_unlock_act)
        self.security_menu.addAction(keyboard_lock_act)
        self.security_menu.addSeparator()
        self.security_menu.addAction(keyboard_reset_act)

        # the Theme menu, on the web too (2026-10-04; docs/theme-menu-spec.md)
        self.theme_menu = self.menuBar().addMenu(tr("Menu", "Theme"))
        theme_group = QActionGroup(self)
        selected_theme = self.get_theme()
        for name, _ in [("System", None)] + themes.themes:
            act = QAction(tr("MenuTheme", name), self)
            act.setData(name)
            act.triggered.connect(lambda x,name=name: self.set_theme(name))
            act.setCheckable(True)
            act.setChecked(selected_theme == name)
            theme_group.addAction(act)
            self.theme_menu.addAction(act)
        # check "System" if nothing else is selected
        if theme_group.checkedAction() is None:
            theme_group.actions()[0].setChecked(True)

        about_vial_act = QAction(tr("MenuAbout", "About {}...").format(branding.APP_NAME), self)
        about_vial_act.triggered.connect(self.about_vial)
        self.about_keyboard_act = QAction("", self)
        self.about_keyboard_act.triggered.connect(self.about_keyboard)
        self.about_menu = self.menuBar().addMenu(tr("Menu", "About"))
        self.about_menu.addAction(self.about_keyboard_act)
        self.about_menu.addAction(about_vial_act)

    def on_layout_loaded(self, layout):
        """
        Receives a message from the JS bridge when a layout has
        been loaded via the JS File System API.
        """
        self.keymap_editor.restore_layout(layout)
        self.rebuild()

    def on_layout_load(self):
        if sys.platform == "emscripten":
            import vialglue
            # Tells the JS bridge to open a file selection dialog
            # so the user can load a layout.
            vialglue.load_layout()
        else:
            dialog = QFileDialog()
            dialog.setDefaultSuffix("vil")
            dialog.setAcceptMode(QFileDialog.AcceptOpen)
            dialog.setNameFilters(["Vial layout (*.vil)"])
            if dialog.exec_() == QDialog.Accepted:
                with open(dialog.selectedFiles()[0], "rb") as inf:
                    data = inf.read()
                self.keymap_editor.restore_layout(data)
                self.rebuild()

    def on_layout_save(self):
        if sys.platform == "emscripten":
            import vialglue
            layout = self.keymap_editor.save_layout()
            # Passes the current layout to the JS bridge so it can
            # open a file dialog and allow the user to save it to disk.
            vialglue.save_layout(layout)
        else:
            dialog = QFileDialog()
            dialog.setDefaultSuffix("vil")
            dialog.setAcceptMode(QFileDialog.AcceptSave)
            dialog.setNameFilters(["Vial layout (*.vil)"])
            if dialog.exec_() == QDialog.Accepted:
                with open(dialog.selectedFiles()[0], "wb") as outf:
                    outf.write(self.keymap_editor.save_layout())

    def on_click_refresh(self):
        self.autorefresh.update(quiet=False, hard=True)

    def deselect_device(self):
        """No keyboard selected: close whatever is open and clear the selector without re-entering
        on_device_selected"""
        self.combobox_devices.blockSignals(True)
        self.combobox_devices.setCurrentIndex(-1)
        self.combobox_devices.blockSignals(False)
        self.autorefresh.select_device(-1)

    def on_devices_updated(self, devices, hard_refresh):
        self.combobox_devices.blockSignals(True)

        self.combobox_devices.clear()
        for dev in devices:
            self.combobox_devices.add_device(dev)
            if self.autorefresh.current_device and dev.desc["path"] == self.autorefresh.current_device.desc["path"]:
                self.combobox_devices.setCurrentIndex(self.combobox_devices.count() - 1)

        self.combobox_devices.blockSignals(False)

        if devices:
            self.lbl_no_devices.hide()
            self.tabs.show()
        else:
            self.lbl_no_devices.show()
            self.tabs.hide()

        if hard_refresh:
            self.on_device_selected()

    def on_device_selected(self):
        try:
            self.autorefresh.select_device(self.combobox_devices.currentIndex())
        except ProtocolError:
            QMessageBox.warning(self, "", tr("MainWindow", "Unsupported protocol version!\n"
                                                           "Please download latest Vial from https://get.vial.today/"))
        except DeviceOpenError:
            # another program (the browser version, another copy of this app, Vial) holds the keyboard
            self.deselect_device()
            QMessageBox.warning(self, "", tr("MainWindow", "Could not open the keyboard.\n"
                                                           "Check that no other program (the browser version, another copy of "
                                                           "KeRT-Keymapper, Vial) is using it, then select it again."))
            return

        if isinstance(self.autorefresh.current_device, VialKeyboard):
            self.combobox_devices.update_device(self.combobox_devices.currentIndex(), self.autorefresh.current_device)
            self.autorefresh.current_device.remember_name()
            keyboard_id = self.autorefresh.current_device.keyboard.keyboard_id
            if (keyboard_id in EXAMPLE_KEYBOARDS) or ((keyboard_id & 0xFFFFFFFFFFFFFF) == EXAMPLE_KEYBOARD_PREFIX):
                QMessageBox.warning(self, "", tr("MainWindow", "An example keyboard UID was detected.\n"
                                                               "Please change your keyboard UID to be unique before you ship!"))

        self.rebuild()
        self.refresh_tabs()

    def rebuild(self):
        startup_progress.report("ui")
        # don't show "Security" menu for bootloader mode, as the bootloader is inherently insecure
        self.security_menu.menuAction().setVisible(isinstance(self.autorefresh.current_device, VialKeyboard))

        self.about_keyboard_act.setVisible(False)
        if isinstance(self.autorefresh.current_device, VialKeyboard):
            self.about_keyboard_act.setText(tr("MainWindow", "About {}...").format(self.autorefresh.current_device.title()))
            self.about_keyboard_act.setVisible(True)

        # if unlock process was interrupted, we must finish it first
        if isinstance(self.autorefresh.current_device, VialKeyboard) and self.autorefresh.current_device.keyboard.get_unlock_in_progress():
            Unlocker.unlock(self.autorefresh.current_device.keyboard)
            self.autorefresh.current_device.keyboard.reload()

        for e in [self.layout_editor, self.keymap_editor, self.firmware_flasher, self.macro_recorder,
                  self.tap_dance, self.host_os, self.combos, self.key_override, self.alt_repeat_key,
                  self.qmk_settings, self.matrix_tester, self.rgb_configurator]:
            e.rebuild(self.autorefresh.current_device)

    def in_mode(self, label):
        """Key mapping mode shows the Keymap editor, Definitions mode every other one"""
        return (label == "Keymap") == (self.mode == "keymap")

    def choose_mode(self, mode):
        """A mode button click: switching can take a while (more so in the browser), so a translucent black
        cover with a spinner shows first; the mode switches a moment later under it, the new page is painted,
        then the cover goes (2026-10-10)"""
        if mode == self.mode:
            return
        busy_overlay.set_busy(self, True)
        QTimer.singleShot(THEME_COVER_MS, lambda: self.apply_mode(mode))

    def apply_mode(self, mode):
        try:
            self.set_mode(mode)
            # paint the new page now, under the cover, rather than after it has gone
            self.centralWidget().repaint()
        finally:
            busy_overlay.set_busy(self, False)

    def set_mode(self, mode):
        """The header's mode buttons: "keymap" (the keymap alone, no tab bar) or "definitions" (the other
        editors' tabs, Tap Dance selected - 2026-10-10, Macros before)"""
        self.mode = mode
        (self.btn_mode_keymap if mode == "keymap" else self.btn_mode_definitions).setChecked(True)
        self.refresh_tabs()
        if mode == "definitions":
            labels = getattr(self, "_tab_labels", [])
            self.tabs.setCurrentIndex(labels.index("Tap Dance") if "Tap Dance" in labels else 0)

    def refresh_tabs(self):
        # rebuilding every tab is expensive (very much so in the browser build): only do it when the
        # set of valid editors (in the current mode) changed; the editors' containers are kept
        wanted = [(container, lbl) for container, lbl in self.editors if container.valid() and self.in_mode(lbl)]
        labels = [lbl for container, lbl in wanted]
        self.tabs.tabBar().setVisible(self.mode != "keymap")
        if labels == getattr(self, "_tab_labels", None) and self.tabs.count() == len(labels):
            return
        self._tab_labels = labels
        self.tabs.clear()
        for container, lbl in wanted:
            c = self.tab_pages.get(container)
            if c is None:
                c = self.tab_pages[container] = EditorContainer(container)
            self.tabs.addTab(c, tr("MainWindow", lbl))
        # the editors' own tab widgets join the window only now: give them the fade (and tab shadows) too
        tab_fade.enable_all(self)
        key_shadow.install_all(self)
        # the (centred) tab bar moved: re-place the layer buttons against it
        self.keymap_editor.place_layer_column_later()

    def tab_bar_left(self):
        """Global x of the tab bar's left edge (None while there are no tabs)"""
        bar = self.tabs.tabBar()
        if bar.count() == 0 or bar.isHidden():
            return None
        return bar.mapToGlobal(bar.tabRect(0).topLeft()).x()

    def load_via_stack_json(self):
        from urllib.request import urlopen

        with urlopen("https://github.com/vial-kb/via-keymap-precompiled/raw/main/via_keyboard_stack.json") as resp:
            data = resp.read()
        self.autorefresh.load_via_stack(data)
        # write to cache
        with open(os.path.join(self.cache_path, "via_keyboards.json"), "wb") as cf:
            cf.write(data)

    def on_sideload_json(self):
        dialog = QFileDialog()
        dialog.setDefaultSuffix("json")
        dialog.setAcceptMode(QFileDialog.AcceptOpen)
        dialog.setNameFilters(["VIA layout JSON (*.json)"])
        if dialog.exec_() == QDialog.Accepted:
            with open(dialog.selectedFiles()[0], "rb") as inf:
                data = inf.read()
            self.autorefresh.sideload_via_json(data)

    def on_load_dummy(self):
        dialog = QFileDialog()
        dialog.setDefaultSuffix("json")
        dialog.setAcceptMode(QFileDialog.AcceptOpen)
        dialog.setNameFilters(["VIA layout JSON (*.json)"])
        if dialog.exec_() == QDialog.Accepted:
            with open(dialog.selectedFiles()[0], "rb") as inf:
                data = inf.read()
            self.autorefresh.load_dummy(data)

    def lock_ui(self):
        self.ui_lock_count += 1
        if self.ui_lock_count == 1:
            self.autorefresh._lock()
            self.tabs.setEnabled(False)
            self.combobox_devices.setEnabled(False)
            self.btn_refresh_devices.setEnabled(False)

    def unlock_ui(self):
        self.ui_lock_count -= 1
        if self.ui_lock_count == 0:
            self.autorefresh._unlock()
            self.tabs.setEnabled(True)
            self.combobox_devices.setEnabled(True)
            self.btn_refresh_devices.setEnabled(True)

    def unlock_keyboard(self):
        if isinstance(self.autorefresh.current_device, VialKeyboard):
            Unlocker.unlock(self.autorefresh.current_device.keyboard)

    def lock_keyboard(self):
        if isinstance(self.autorefresh.current_device, VialKeyboard):
            self.autorefresh.current_device.keyboard.lock()

    def reboot_to_bootloader(self):
        if isinstance(self.autorefresh.current_device, VialKeyboard):
            Unlocker.unlock(self.autorefresh.current_device.keyboard)
            self.autorefresh.current_device.keyboard.reset()

    def change_keyboard_layout(self, index):
        self.settings.setValue("keymap", KEYMAPS[index][0])
        KeycodeDisplay.set_keymap_override(KEYMAPS[index][1])

    def get_theme(self):
        return branding_theme.saved_theme(self.settings)

    def set_theme(self, theme):
        """A theme picked in the Theme menu: a translucent black cover with a spinner first, the theme
        applied a moment later (once the cover shows), the cover gone, then the reload / restart message"""
        busy_overlay.set_busy(self, True)
        QTimer.singleShot(THEME_COVER_MS, lambda: self.apply_theme(theme))

    def apply_theme(self, theme):
        try:
            themes.Theme.set_theme(theme)
            branding_theme.save_theme(self.settings, theme)
        finally:
            busy_overlay.set_busy(self, False)
        self.show_theme_message()

    def busy_overlay_shown(self):
        cover = getattr(self, "busy_overlay", None)
        return cover is not None and cover.isVisible()

    def show_theme_message(self):
        if sys.platform == "emscripten":
            # no nested event loop (exec_) in the browser build: shown without blocking
            self.theme_message = QMessageBox(self)
            self.theme_message.setText(tr("MainWindow", "In order to fully apply the theme you should reload the page."))
            self.theme_message.open()
            return
        msg = QMessageBox()
        msg.setText(tr("MainWindow", "In order to fully apply the theme you should restart the application."))
        msg.exec_()

    def on_tab_changed(self, index):
        TabbedKeycodes.close_tray()
        old_tab = self.current_tab
        new_tab = None
        if index >= 0:
            new_tab = self.tabs.widget(index)

        if old_tab is not None:
            old_tab.editor.deactivate()
        if new_tab is not None:
            new_tab.editor.activate()

        self.current_tab = new_tab

    def about_vial(self):
        title = tr("MainWindow", "About {}").format(branding.APP_NAME)
        text = '{} {}<br>{}<br><br>Python {}<br>Qt {}<br><br>' \
               'Licensed under the terms of the<br>GNU General Public License (version 2 or later)<br><br>' \
               '<a href="{}">{}</a><br><br>' \
               'Based on {} — <a href="{}">{}</a>' \
               .format(branding.APP_NAME, qApp.applicationVersion(), branding.APP_DESCRIPTION,
                       platform.python_version(), QT_VERSION_STR,
                       branding.APP_URL, branding.APP_URL,
                       branding.UPSTREAM_NAME, branding.UPSTREAM_URL, branding.UPSTREAM_URL)

        if sys.platform == "emscripten":
            self.msg_about = QMessageBox()
            self.msg_about.setWindowTitle(title)
            self.msg_about.setText(text)
            self.msg_about.setModal(True)
            self.msg_about.show()
        else:
            QMessageBox.about(self, title, text)

    def about_keyboard(self):
        self.about_dialog = AboutKeyboard(self.autorefresh.current_device)
        self.about_dialog.setModal(True)
        self.about_dialog.show()

    def closeEvent(self, e):
        self.settings.setValue("size", self.size())
        self.settings.setValue("pos", self.pos())
        self.settings.setValue("maximized", self.isMaximized())

        e.accept()
