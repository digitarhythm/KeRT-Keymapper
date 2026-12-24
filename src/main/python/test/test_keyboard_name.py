# SPDX-License-Identifier: GPL-2.0-or-later
"""A keyboard without a HID product name (BLE on Windows) gets its name from the Vial definition, or from what
the browser remembers (docs/keyboard-name-fallback-spec.md)."""
import json
import os
import re
import shutil
import subprocess
import sys
import types

import pytest

sys.path.insert(0, os.path.dirname(__file__))

WEB = os.path.realpath(os.path.join(os.path.dirname(__file__), "../../../../web/src"))
IDS = {"path": "/x", "vendor_id": 0x5452, "product_id": 0x4C59, "manufacturer_string": ""}


def device(product="", definition=None, **desc):
    from vial_device import VialKeyboard
    dev = VialKeyboard({**IDS, "product_string": product, **desc})
    if definition is not None:
        dev.keyboard = types.SimpleNamespace(definition=definition)      # as after open()
    return dev


# --- which name wins ---------------------------------------------------------------------------------------------
def test_order_of_the_names():
    named = {"name": "From Definition"}
    assert device("From HID", named, remembered_name="Remembered").title() == "From HID"
    assert device("", named, remembered_name="Remembered").title() == "From Definition"
    assert device("", {}, remembered_name="Remembered").title() == "Remembered"
    assert device("", None, remembered_name="Remembered").title() == "Remembered", "before it is opened"
    assert device("", {}).title() == "Undefined Keyboard"
    assert device(None, named, manufacturer_string="Acme").title() == "Acme From Definition"


@pytest.mark.parametrize("bad", ["", "   ", None, 5, ["x"]])
def test_unusable_definition_names_are_ignored(bad):
    assert device("", {"name": bad}).title() == "Undefined Keyboard"


# --- the app shows it once the keyboard is connected ---------------------------------------------------------------
def connect(qtbot, monkeypatch, product, name):
    import test_gui
    desc = dict(test_gui.mock_enumerate()[0], product_string=product, manufacturer_string="")
    monkeypatch.setattr(test_gui, "mock_enumerate", lambda: [desc])
    definition = json.loads(test_gui.FAKE_KEYBOARD)
    definition.pop("name", None)
    if name:
        definition["name"] = name
    mw, _ = test_gui.prepare(qtbot, json.dumps(definition))
    qtbot.waitUntil(lambda: mw.autorefresh.current_device is not None)
    return mw


def test_selector_and_about_show_the_definition_name(qtbot, monkeypatch):
    from about_keyboard import AboutKeyboard
    mw = connect(qtbot, monkeypatch, "", "Lanya Tabula")
    assert mw.combobox_devices.count() == 1
    assert mw.combobox_devices.currentText() == "Lanya Tabula"
    assert mw.combobox_devices.item_name(0) == "Lanya Tabula"
    assert "Lanya Tabula" in mw.about_keyboard_act.text()
    about = AboutKeyboard(mw.autorefresh.current_device)
    qtbot.addWidget(about)
    assert "Lanya Tabula" in about.windowTitle()


def test_hid_name_is_kept(qtbot, monkeypatch):
    mw = connect(qtbot, monkeypatch, "HID Name", "Definition Name")
    assert mw.combobox_devices.currentText() == "HID Name"


# --- the browser remembers it ----------------------------------------------------------------------------------------
def test_only_the_web_build_sends_the_name_to_the_page(monkeypatch):
    sent = []
    monkeypatch.setitem(sys.modules, "vialglue", types.SimpleNamespace(save_keyboard_name=sent.append))
    device("", {"name": "Lanya Tabula"}).remember_name(web=False)
    assert sent == []
    device("", {}).remember_name(web=True)
    assert sent == [], '"Undefined Keyboard" is never remembered'
    device("", {"name": "Lanya Tabula"}).remember_name(web=True)
    assert sent == ["Lanya Tabula"]


def test_connecting_remembers_the_name(qtbot, monkeypatch):
    import vial_device
    calls = []
    monkeypatch.setattr(vial_device.VialKeyboard, "remember_name", lambda self, web=None: calls.append(self.title()),
                        raising=False)
    connect(qtbot, monkeypatch, "", "Lanya Tabula")
    assert calls and set(calls) == {"Lanya Tabula"}


def source(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


def test_page_and_app_are_wired():
    c, html = source("main.c"), source("index.html")
    assert '{"save_keyboard_name",  vialglue_save_keyboard_name, METH_VARARGS, ""}' in c
    assert 'cmd: "keyboard_name"' in c and 'e.data.cmd == "keyboard_name"' in html
    assert "remembered_name: remembered_name(g_device)," in html


def run_page(script):
    """Runs the page's own name functions in node, with a stand-in localStorage"""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    html = source("index.html")
    parts = ['var UNDEFINED_KEYBOARD_NAME = "Undefined Keyboard";']
    for name in ("product_name", "keyboard_names", "name_key", "remembered_name", "remember_name", "device_name"):
        m = re.search(r"^    function %s\(.*?^    }$" % name, html, re.S | re.M)
        assert m, "function %s is missing from the page" % name
        parts.append(m.group(0))
    store = """var store = {}; var localStorage = {
        getItem: function (k) { return k in store ? store[k] : null; },
        setItem: function (k, v) { store[k] = String(v); }};
        var kb = {vendorId: 0x5452, productId: 0x4C59, productName: ""};"""
    out = subprocess.run([node, "-e", store + "\n".join(parts) + script], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, timeout=20)
    assert out.returncode == 0, out.stderr.decode()
    return json.loads(out.stdout.decode())


def test_page_uses_the_remembered_name():
    assert run_page("""
        var r = [device_name(kb)];
        remember_name(kb, "Lanya Tabula");
        r.push(device_name(kb), product_name(kb), JSON.parse(store.kert_keyboard_names));
        r.push(device_name({vendorId: 0x5452, productId: 1, productName: ""}));
        r.push(device_name({vendorId: 0x5452, productId: 0x4C59, productName: " Real "}));
        console.log(JSON.stringify(r));
    """) == ["Undefined Keyboard", "Lanya Tabula", "", {"5452:4c59": "Lanya Tabula"}, "Undefined Keyboard", "Real"]


def test_page_survives_bad_storage():
    assert run_page("""
        var r = [];
        ["{broken", "null", "5", '{"5452:4c59": 7}'].forEach(function (v) {
            store.kert_keyboard_names = v; r.push(device_name(kb));
        });
        remember_name(kb, ""); r.push(device_name(kb));
        remember_name(kb, "New"); r.push(device_name(kb));
        localStorage.getItem = localStorage.setItem = function () { throw new Error("denied"); };
        remember_name(kb, "X"); r.push(device_name(kb));
        console.log(JSON.stringify(r));
    """) == ["Undefined Keyboard"] * 5 + ["New", "Undefined Keyboard"]


def test_page_remembers_names_it_sees_in_the_list():
    html = source("index.html")
    fn = html[html.index("function show_known"):html.index("async function refresh_known")]
    assert "remember_name(device, product_name(device))" in fn
