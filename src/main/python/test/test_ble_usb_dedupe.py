# SPDX-License-Identifier: GPL-2.0-or-later
"""A keyboard seen over both USB and Bluetooth (same VID/PID) is listed once, as the USB one
(docs/ble-usb-dedupe-spec.md)."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

USB, BT = 1, 2
VIAL_SERIAL = "vial:f64c2b3c"


def desc(path, vid=0x1209, pid=0xFF01, bus_type=USB, serial=VIAL_SERIAL):
    d = {
        "path": path, "vendor_id": vid, "product_id": pid, "serial_number": serial,
        "manufacturer_string": "Acme", "product_string": "Board",
        "usage_page": 0xFF60, "usage": 0x61, "interface_number": 1,
    }
    if bus_type is not None:
        d["bus_type"] = bus_type
    return d


def listed(monkeypatch, descs):
    import util

    monkeypatch.setattr(util.hid, "enumerate", lambda *a: descs)
    monkeypatch.setattr(util, "is_rawhid", lambda dev, quiet: True)
    return [d.desc["path"] for d in util.find_vial_devices({"definitions": {}}, quiet=True)]


def test_usb_hides_bluetooth_twin(monkeypatch):
    assert listed(monkeypatch, [desc("ble", bus_type=BT), desc("usb", bus_type=USB)]) == ["usb"]


def test_bluetooth_alone_is_listed(monkeypatch):
    assert listed(monkeypatch, [desc("ble", bus_type=BT)]) == ["ble"]


def test_two_usb_boards_of_same_model_both_listed(monkeypatch):
    assert listed(monkeypatch, [desc("usb1"), desc("usb2")]) == ["usb1", "usb2"]


def test_other_models_are_not_affected(monkeypatch):
    descs = [desc("a-ble", pid=0xFF01, bus_type=BT), desc("b-usb", pid=0xFF02, bus_type=USB)]
    assert listed(monkeypatch, descs) == ["a-ble", "b-usb"]


def test_unknown_bus_is_not_merged(monkeypatch):
    # hidraw (Linux) and the web build give no bus_type; bus 0 is "unknown"
    assert listed(monkeypatch, [desc("x", bus_type=None), desc("usb")]) == ["x", "usb"]
    assert listed(monkeypatch, [desc("x", bus_type=0), desc("usb")]) == ["x", "usb"]


def test_bootloader_is_not_merged(monkeypatch):
    descs = [desc("boot", bus_type=BT, serial="vibl:d4f8159c"), desc("usb")]
    assert listed(monkeypatch, descs) == ["boot", "usb"]
