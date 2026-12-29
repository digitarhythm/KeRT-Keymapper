# SPDX-License-Identifier: GPL-2.0-or-later
"""The page's guide while the browser's own keyboard chooser is open (docs/web-chooser-guide-spec.md).
The page's functions run in node with a stand-in navigator.hid; no real device is involved."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from test_web_start_page import css_block, page

TEXTS = ("chooser_title", "chooser_text", "chooser_none_title", "chooser_checks", "chooser_retry", "chooser_close")

STUBS = """
var log = [], g_known = [], T = {start: "start", requesting: "requesting"}, HID_FILTER = {filters: ["vial"]};
function chooser_guide(state) { log.push("guide:" + state); }
function set_state() {}
async function connect_to(d) { log.push("connect:" + d.id); }
async function refresh_known() { log.push("refresh"); }
var vial = {id: "vial", collections: [{usagePage: 0xFF60, usage: 0x61}]};
var other = {id: "other", collections: [{usagePage: 1, usage: 6}]};
var answer = async function () { return []; };
var hid = {requestDevice: function (f) { log.push("chooser:" + f.filters[0]); return answer(); }};
Object.defineProperty(globalThis, "navigator", {value: {hid: hid}, configurable: true});
"""


def run_page(script):
    """Runs the page's own chooser functions in node; the script's result is what it returns"""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    html = page()
    parts = [STUBS]
    for name in ("is_vial_interface", "connect", "choose_and_connect", "choose_keyboard", "chooser_retry"):
        m = re.search(r"^    (?:async )?function %s\(.*?^    }$" % name, html, re.S | re.M)
        assert m, "function %s is missing from the page" % name
        parts.append(m.group(0))
    parts.append("(async function () {%s})().then(function (r) { console.log(JSON.stringify(r)); });" % script)
    out = subprocess.run([node, "-e", "\n".join(parts)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    assert out.returncode == 0, out.stderr.decode()
    return json.loads(out.stdout.decode())


def test_guide_is_up_before_the_chooser_and_gone_after_a_pick():
    assert run_page("answer = async () => [vial]; await connect(); return log;") == \
        ["guide:waiting", "chooser:vial", "guide:", "connect:vial"]


def test_another_keyboard_uses_the_same_guide():
    assert run_page("answer = async () => [vial]; g_known = [vial]; await choose_and_connect(); return log;") == \
        ["guide:waiting", "chooser:vial", "guide:", "refresh"]


def test_chooser_opens_within_the_click():
    """The browser only opens the chooser during the user's click: nothing may be awaited before it"""
    assert run_page("connect(); return log.slice();") == ["guide:waiting", "chooser:vial"]


@pytest.mark.parametrize("answer", ["async () => []", "async () => { throw new Error('denied'); }",
                                    "() => { throw new Error('denied'); }"])
def test_nothing_picked_shows_the_checks(answer):
    assert run_page("answer = %s; await connect(); return log;" % answer) == \
        ["guide:waiting", "chooser:vial", "guide:none"]


def test_several_interfaces_of_one_keyboard_are_a_pick():
    assert run_page("answer = async () => [other, vial]; await connect(); return log;")[-2:] == \
        ["guide:", "connect:vial"]


def test_retry_repeats_the_right_button():
    assert run_page("answer = async () => [vial]; await chooser_retry(); return log;") == \
        ["guide:waiting", "chooser:vial", "guide:", "connect:vial"]
    assert run_page("answer = async () => [vial]; g_known = [vial]; await chooser_retry(); return log;")[-1] == "refresh"


def run_guide(calls):
    """What the guide shows after each chooser_guide(state)"""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    m = re.search(r"^    function chooser_guide\(.*?^    }$", page(), re.S | re.M)
    assert m, "function chooser_guide is missing from the page"
    script = """
    var els = {};
    function el() {
        var on = {};
        return {style: {}, innerText: "", children: [], classList: {
                toggle: function (c, v) { on[c] = !!v; }, add: function (c) { on[c] = true; },
                remove: function (c) { on[c] = false; }, contains: function (c) { return !!on[c]; }},
            appendChild: function (c) { this.children.push(c); }, focus: function () {},
            set innerHTML(v) { this.children = []; }};
    }
    var document = {getElementById: function (id) { return els[id] = els[id] || el(); }, createElement: el};
    var T = {chooser_title: "title", chooser_text: "text", chooser_none_title: "none", chooser_checks: ["a", "b", "c"]};
    %s
    var r = %s.map(function (state) {
        chooser_guide(state);
        var g = document.getElementById;
        return [g("chooser_guide").classList.contains("shown"), g("chooser_title").innerText,
                g("chooser_text").innerText, g("chooser_checks").children.map(function (c) { return c.innerText; }),
                g("chooser_buttons").style.display !== "none"];
    });
    console.log(JSON.stringify(r));
    """ % (m.group(0), json.dumps(calls))
    out = subprocess.run([node, "-e", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    assert out.returncode == 0, out.stderr.decode()
    return json.loads(out.stdout.decode())


def test_what_the_guide_shows():
    waiting, none, again, gone = run_guide(["waiting", "none", "waiting", ""])
    assert waiting == [True, "title", "text", [], False], "no buttons: the page cannot close the browser's chooser"
    assert none == [True, "none", "", ["a", "b", "c"], True]
    assert again == waiting, "nothing of the checks is left"
    assert gone[0] is False


def test_texts_in_both_languages():
    html = page()
    strings = html[html.index("var STRINGS = {"):html.index("var T = STRINGS")]
    ja, en = strings.split("        en: {")
    for key in TEXTS:
        assert re.search(r"\b%s: " % key, ja), "ja " + key
        assert re.search(r"\b%s: " % key, en), "en " + key
    assert "左上" in ja and "top left" in en


def test_guide_covers_the_page_and_follows_the_theme():
    html = page()
    cover = css_block(html, "#chooser_guide")
    assert "position:fixed" in cover and "display:none" in cover and "rgba(0,0,0,0.55)" in cover
    assert int(re.search(r"z-index:(\d+)", cover).group(1)) > 90, "above the start card"
    assert "display:flex" in css_block(html, "#chooser_guide.shown")
    card = css_block(html, "#chooser_card")
    assert "background-color:var(--kert-window)" in card and ";color:var(--kert-text)" in card


def test_buttons_and_escape():
    html = page()
    assert re.search(r'<button id="chooser_retry_btn"[^>]*onclick="chooser_retry\(\)"', html)
    assert re.search(r'<button id="chooser_close_btn"[^>]*onclick="chooser_guide\(\'\'\)"', html)
    assert '"Escape"' in html, "Esc closes the checks"
