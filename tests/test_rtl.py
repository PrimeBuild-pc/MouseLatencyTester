"""Right-to-left mirroring of a real widget tree, and system language detection."""

import tkinter as tk
from tkinter import ttk

import pytest

from latency_tester import i18n, rtl


@pytest.fixture(scope="module")
def tk_root():
    # One interpreter for the module: repeated Tk() creation is flaky on Windows.
    try:
        window = tk.Tk()
    except tk.TclError:  # pragma: no cover - headless machine
        pytest.skip("no display")
    window.withdraw()
    yield window
    window.destroy()


@pytest.fixture
def root(tk_root):
    yield tk_root
    for child in tk_root.winfo_children():
        child.destroy()


@pytest.fixture
def language():
    previous = i18n.translator.language
    yield i18n.translator.set_language
    i18n.translator.set_language(previous)


def build(root):
    packed = ttk.Frame(root)
    packed.pack()
    label = ttk.Label(packed, text="a", anchor="w")
    label.pack(side="left", anchor="nw", padx=(1, 9))
    grid = ttk.Frame(root)
    grid.pack()
    grid.columnconfigure(1, weight=3)
    first = tk.Label(grid, text="b")
    first.grid(row=0, column=0, sticky="w", padx=(2, 8))
    second = tk.Entry(grid)
    second.grid(row=0, column=1, sticky="ew")
    box = ttk.LabelFrame(root, text="c")
    box.pack()
    text = tk.Text(box)
    text.pack()
    tree = ttk.Treeview(root, columns=("x", "y"))
    tree.pack()
    return label, grid, first, second, box, text, tree


def test_left_to_right_languages_are_left_alone(root, language):
    language("en")
    label = build(root)[0]
    rtl.mirror(root)
    assert label.pack_info()["side"] == "left"


def test_right_to_left_mirrors_the_widget_tree(root, language):
    language("he")
    label, grid, first, second, box, text, tree = build(root)
    rtl.mirror(root)

    info = label.pack_info()
    assert (info["side"], info["anchor"]) == ("right", "ne")
    assert str(label.cget("anchor")) == "e"
    assert first.grid_info()["column"] == 1
    assert first.grid_info()["sticky"] == "e"
    assert second.grid_info()["column"] == 0
    assert grid.grid_columnconfigure(0)["weight"] == 3
    assert str(box.cget("labelanchor")) == "ne"
    assert text.tag_cget("rtl", "justify") == "right"
    assert [str(c) for c in tree.cget("displaycolumns")] == ["y", "x"]


def test_chart_text_drops_direction_marks():
    assert rtl.chart_text("\u202b\u05d0 \u202a5 ms\u202c\u202c") == "\u05d0 5 ms"


@pytest.mark.parametrize("ui_language, code", [(0x040D, "he"), (0x0404, "zh-TW")])
def test_system_language_follows_windows(monkeypatch, ui_language, code):
    class Kernel:
        def GetUserDefaultUILanguage(self):
            return ui_language

    class Windll:
        kernel32 = Kernel()

    monkeypatch.setattr("ctypes.windll", Windll(), raising=False)
    assert i18n.system_language() == code


def test_system_language_falls_back_to_the_environment(monkeypatch):
    monkeypatch.delattr("ctypes.windll", raising=False)
    for name in ("LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "uk_UA.UTF-8")
    assert i18n.system_language() == "uk"
    monkeypatch.delenv("LANG")
    assert i18n.system_language() == "en"
