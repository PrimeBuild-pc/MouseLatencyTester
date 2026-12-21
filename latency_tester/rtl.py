"""Right-to-left support.

Tk has no flow-direction switch, so the finished widget tree is mirrored in one
pass: pack sides, grid columns, sticky, padding, anchors and justification.
Charts, numbers, paths and protocol tokens stay left-to-right.

Matplotlib neither reorders nor joins right-to-left text, hence
:func:`chart_text`.
"""

from __future__ import annotations

import tkinter as tk

from .i18n import BIDI_MARKS, translator

_FLIP = {"left": "right", "right": "left", "w": "e", "e": "w", "nw": "ne",
         "ne": "nw", "sw": "se", "se": "sw"}


def _flip(value) -> str:
    return _FLIP.get(str(value), str(value))


def _flip_pad(pad):
    return (pad[1], pad[0]) if isinstance(pad, (tuple, list)) else pad


def _flip_sticky(sticky: str) -> str:
    return sticky.translate(str.maketrans("ew", "we"))


def mirror(widget: tk.Misc) -> None:
    """Mirror everything inside ``widget``.  No-op for left-to-right languages.

    Call once, on a freshly built tree: a second pass would mirror it back.
    """
    if translator.is_rtl:
        _mirror(widget)


def _mirror(widget: tk.Misc) -> None:
    children = widget.winfo_children()
    _mirror_grid(widget, [c for c in children if c.winfo_manager() == "grid"])
    for child in children:
        if child.winfo_manager() == "pack":
            info = child.pack_info()
            child.pack_configure(side=_flip(info["side"]),
                                 anchor=_flip(info["anchor"]),
                                 padx=_flip_pad(info["padx"]))
        _mirror_options(child)
        _mirror(child)


def _mirror_grid(master: tk.Misc, children: list) -> None:
    if not children:
        return
    columns = master.grid_size()[0]
    infos = [(child, child.grid_info()) for child in children]
    configs = [master.grid_columnconfigure(i) for i in range(columns)]
    for child, info in infos:
        child.grid_configure(
            column=columns - int(info["column"]) - int(info["columnspan"]),
            sticky=_flip_sticky(info["sticky"]), padx=_flip_pad(info["padx"]))
    for index, config in enumerate(reversed(configs)):
        master.grid_columnconfigure(
            index, weight=config["weight"], minsize=config["minsize"],
            pad=config["pad"], uniform=config["uniform"] or "")


def _mirror_options(widget: tk.Misc) -> None:
    keys = widget.keys()
    for option in ("justify", "anchor", "labelanchor"):
        if option not in keys:
            continue
        value = str(widget.cget(option))
        if option == "justify" and value in ("", "left"):
            widget.configure(justify="right")
        elif option == "anchor" and value in ("w", "e"):
            widget.configure(anchor=_flip(value))
        elif option == "labelanchor":
            widget.configure(labelanchor="ne")
    if isinstance(widget, tk.Text):
        # Text has no widget-wide justification; callers tag what they insert.
        widget.tag_configure("rtl", justify="right")
        widget.tag_add("rtl", "1.0", "end")
    if "displaycolumns" in keys:            # Treeview: first column on the right
        widget.configure(displaycolumns=list(reversed(widget.cget("columns"))))


def chart_text(text: str) -> str:
    """Prepare a label for Matplotlib."""
    text = text.translate({ord(mark): None for mark in BIDI_MARKS})
    if not translator.is_rtl:
        return text
    try:
        from arabic_reshaper import reshape
        from bidi.algorithm import get_display
    except ImportError:     # source checkout without the extra: unjoined text
        return text
    return "\n".join(get_display(reshape(line)) for line in text.split("\n"))
