import json
import os
import re
import sys
import difflib
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import shutil
import subprocess
import tempfile
import filecmp
import time
from tkinter import filedialog, messagebox, ttk, font as tkfont
from PIL import Image, ImageDraw, ImageTk

CRF_ROOT = r"D:\Documents\CRFs"

# ============================================================
#               THEME
# ============================================================
FONT = "Segoe UI"
COLOR_BG = "#eef1f5"
COLOR_CARD = "#ffffff"
COLOR_HEADER = "#1f2d3d"
COLOR_TEXT = "#1f2d3d"
COLOR_MUTED = "#6b7280"
COLOR_BORDER = "#cbd5e1"
COLOR_ACCENT = "#2563eb"
COLOR_GREEN = "#16a34a"
COLOR_TEAL = "#0d9488"
COLOR_PURPLE = "#7c3aed"
COLOR_ORANGE = "#ea580c"
COLOR_CHECK = "#6366f1"   # indigo, matches the reference checkbox
LABEL_FONT = (FONT, 10)

# How many recent sample URLs to keep in the dropdown
MAX_RECENT_URLS = 5
# How many recent CRF numbers to keep in the dropdown
MAX_RECENT_CRFS = 10
SCRIPT_FOLDERS = ("SIT Scripts", "Dev Scripts", "QA Scripts", "Staging Scripts")
MAX_RECENT_SPS = 15
BC_TEMP_DIR = os.path.join(tempfile.gettempdir(), "SPGenerator_BC")
BC_CANDIDATES = (
    r"D:\SOFTWARE\Beyond.Compare.4.4.2.26348.Portable-BlackJoomla.com\Beyond.Compare.4.4.2.26348.Portable-BlackJoomla.com\App\BCompare64\BCompare.exe",
)

STATUS_COLORS = {"New": COLOR_GREEN, "Modified": COLOR_ACCENT, "Unchanged": "#94a3b8",
                 "Orphan backups": COLOR_PURPLE, "On Hold": "#9a3412"}

def _darken(hex_color, factor=0.88):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return "#{:02x}{:02x}{:02x}".format(int(r * factor), int(g * factor), int(b * factor))


def make_button(parent, text, command, bg, font_size=10, bold=False, pady=8, padx=14):
    """Flat button with a hover effect."""
    hover = _darken(bg)
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        font=(FONT, font_size, "bold" if bold else "normal"),
        bg=bg,
        fg="white",
        activebackground=hover,
        activeforeground="white",
        relief="flat",
        bd=0,
        padx=padx,
        pady=pady,
        cursor="hand2",
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=hover))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg))
    return btn


def make_entry(parent, **kwargs):
    return tk.Entry(
        parent,
        font=LABEL_FONT,
        bg="#ffffff",
        fg=COLOR_TEXT,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=COLOR_BORDER,
        highlightcolor=COLOR_ACCENT,
        insertbackground=COLOR_TEXT,
        **kwargs
    )


def make_field_label(parent, text, bold=True, size=10, fg=COLOR_TEXT, bg=COLOR_CARD):
    return tk.Label(
        parent,
        text=text,
        font=(FONT, size, "bold" if bold else "normal"),
        bg=bg,
        fg=fg,
        anchor="w",
    )


def make_check(parent, text, variable, command=None, fg=COLOR_TEXT, bold=True):
    return ModernCheck(parent, text, variable, command, fg, bold)

def make_card(parent, title):
    card = tk.Frame(parent, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)
    tk.Label(
        card,
        text=title,
        font=(FONT, 11, "bold"),
        bg=COLOR_HEADER,
        fg="white",
        anchor="w",
        padx=16,
        pady=11,
    ).pack(fill="x")
    return card

def make_chip(parent, text, variable, value=None, command=None):
    """Segmented chip. value=None -> toggle (BooleanVar); otherwise radio (shared var)."""
    is_radio = value is not None
    kw = {"variable": variable, "command": command}
    cls = tk.Checkbutton
    if is_radio:
        cls, kw["value"] = tk.Radiobutton, value
    btn = cls(
        parent, text=text, indicatoron=False, relief="flat", bd=0,
        highlightthickness=1, highlightcolor=COLOR_ACCENT, takefocus=0,
        font=(FONT, 9, "bold"), padx=14, pady=5, cursor="hand2", **kw
    )
    hover = [False]

    def paint(*_):
        on = (variable.get() == value) if is_radio else bool(variable.get())
        if on:
            bg, fg, border = COLOR_ACCENT, "white", COLOR_ACCENT
        elif hover[0]:
            bg, fg, border = "#eef2ff", COLOR_ACCENT, "#93c5fd"
        else:
            bg, fg, border = "#ffffff", COLOR_TEXT, COLOR_BORDER
        btn.config(bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
                   selectcolor=bg, highlightbackground=border)

    btn.bind("<Enter>", lambda _e: (hover.__setitem__(0, True), paint()))
    btn.bind("<Leave>", lambda _e: (hover.__setitem__(0, False), paint()))
    tid = variable.trace_add("write", paint)
    btn.bind("<Destroy>", lambda _e: variable.trace_remove("write", tid), add="+")
    paint()
    return btn


class ModernCheck(tk.Frame):
    """Rounded checkbox like the reference image."""
    S = 18

    def __init__(self, parent, text, variable, command=None, fg=COLOR_TEXT, bold=True):
        super().__init__(parent, bg=COLOR_CARD, cursor="hand2")
        self.variable, self.command, self.hover = variable, command, False
        self.canvas = tk.Canvas(self, width=self.S, height=self.S, bg=COLOR_CARD,
                                highlightthickness=0, bd=0)
        self.canvas.pack(side="left")
        self.label = tk.Label(self, text=text, font=(FONT, 10, "bold" if bold else "normal"), bg=COLOR_CARD, fg=fg)
        self.label.pack(side="left", padx=(10, 0))
        for w in (self, self.canvas, self.label):
            w.bind("<Button-1>", self._toggle)
            w.bind("<Enter>", lambda _e: self._set_hover(True))
            w.bind("<Leave>", lambda _e: self._set_hover(False))
        tid = variable.trace_add("write", self._draw)
        self.bind("<Destroy>", lambda _e: variable.trace_remove("write", tid), add="+")
        self._draw()

    def _set_hover(self, state):
        self.hover = state
        self._draw()

    def _toggle(self, _e=None):
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()

    def _draw(self, *_):
        c, s = self.canvas, self.S
        c.delete("all")
        on = bool(self.variable.get())
        fill = COLOR_CHECK if on else "#ffffff"
        outline = COLOR_CHECK if on else ("#a5b4fc" if self.hover else "#d5d9e6")
        x1, y1, x2, y2, r = 2, 2, s - 2, s - 2, 5
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        c.create_polygon(pts, smooth=True, fill=fill, outline=outline, width=2)
        if on:
            c.create_line(s * 0.28, s * 0.52, s * 0.43, s * 0.67, s * 0.73, s * 0.33, fill="white", width=2, capstyle="round", joinstyle="round")

# Icons in Verify Popup Screen
_ICON_CACHE = {}

def _render_icon(kind, on, size=18, k=8):
    """Draw at k-times size, then shrink with LANCZOS for smooth (anti-aliased) edges."""
    img = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    u = lambda *v: [x * k for x in v]
    if kind == "warn":
        color = "#9ca3af" if on else "#f59e0b"          # grey when muted, amber when active
        pts = [(9 * k, 2.5 * k), (16 * k, 15 * k), (2 * k, 15 * k)]
        d.line(pts + [pts[0]], fill=color, width=2 * k, joint="curve")
        d.line(u(9, 7, 9, 10.5), fill=color, width=2 * k)
        d.ellipse(u(8, 11.8, 10, 13.8), fill=color)
        if on:                                           # muted: slash with a transparent gap
            d.line(u(3, 3, 15, 15), fill=(0, 0, 0, 0), width=4 * k)
            d.line(u(3, 3, 15, 15), fill=color, width=2 * k)
    else:
        color = COLOR_ORANGE if on else "#9ca3af"        # orange when held, grey otherwise
        d.ellipse(u(1.5, 1.5, 16.5, 16.5), outline=color, width=2 * k)
        d.rectangle(u(6.2, 5.8, 8.2, 12.2), fill=color)
        d.rectangle(u(9.8, 5.8, 11.8, 12.2), fill=color)
    return img.resize((size, size), Image.LANCZOS)


class StatusIcon(tk.Label):
    """Anti-aliased icon image: 'warn' (triangle, slashed when muted) or 'hold' (pause circle)."""
    S = 18

    def __init__(self, parent, kind, on, bg="#fafbfc"):
        key = (kind, bool(on))
        if key not in _ICON_CACHE:                       # also keeps a reference so Tk doesn't drop it
            _ICON_CACHE[key] = ImageTk.PhotoImage(_render_icon(kind, on))
        super().__init__(parent, image=_ICON_CACHE[key], bg=bg, bd=0,
                         highlightthickness=0, cursor="hand2")

def make_code_box(parent, **kwargs):
    box = ScrolledText(
        parent,
        font=("Consolas", 10),
        bg="#fafbfc",
        fg=COLOR_TEXT,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=COLOR_BORDER,
        highlightcolor=COLOR_ACCENT,
        insertbackground=COLOR_TEXT,
        selectbackground="#bfdbfe",
        padx=8,
        pady=8,
        **kwargs
    )
    box.vbar.pack_forget()                      # drop the classic scrollbar
    sb = ttk.Scrollbar(box.frame, orient="vertical", command=box.yview)
    sb.pack(side="right", fill="y")
    box.configure(yscrollcommand=sb.set)
    return box

def bind_select_all(widget):
    def _select_all(event):
        event.widget.tag_add("sel", "1.0", "end-1c")
        return "break"
    widget.bind("<Control-a>", _select_all)
    widget.bind("<Control-A>", _select_all)

def bind_clean_copy(widget):
    """Copy without alignment filler rows and trailing blank lines."""
    def _copy(event):
        w = event.widget
        if not w.tag_ranges("sel"):
            return "break"
        first, last = w.index("sel.first"), w.index("sel.last")
        top, bottom = int(first.split(".")[0]), int(last.split(".")[0])
        lines = [w.get(first if n == top else "%d.0" % n, last if n == bottom else "%d.end" % n)
                 for n in range(top, bottom + 1) if "pad" not in w.tag_names("%d.0" % n)]
        w.clipboard_clear()
        w.clipboard_append("\n".join(lines).rstrip())
        return "break"
    widget.bind("<<Copy>>", _copy)

# def make_count_bar(parent, bg=COLOR_CARD):
#     """One bordered strip of counts. Call bar.show([(title, number), ...]); show([]) empties it."""
#     colors = {"New": COLOR_GREEN, "Modified": COLOR_ORANGE, "Orphan backups": COLOR_PURPLE, "On Hold": "#9a3412"}
#     fill = "#ffffff"
#     bar = tk.Frame(parent, bg=bg)
#     box = tk.Frame(bar, bg=fill, highlightthickness=1, highlightbackground=COLOR_BORDER)

#     def show(counts):
#         for w in box.winfo_children():
#             w.destroy()
#         box.pack_forget()
#         bar.config(width=1, height=1)       # lets an emptied frame shrink
#         for i, (title, number) in enumerate(counts):
#             if i:
#                 tk.Frame(box, bg="#e2e8f0", width=1).pack(side="left", fill="y", pady=6)
#             item = tk.Frame(box, bg=fill)
#             item.pack(side="left", padx=14, pady=4)
#             tk.Label(item, text=title, font=(FONT, 10), bg=fill, fg=COLOR_MUTED,
#                      bd=0, padx=0).pack(side="left")
#             tk.Label(item, text=number, font=("Segoe UI Semibold", 10), bg=fill,
#                      fg=STATUS_COLORS.get(title, COLOR_TEXT) if number else COLOR_MUTED,
#                      bd=0, padx=0).pack(side="left", padx=(8, 0))
#         if counts:
#             box.pack()

#     bar.show = show
#     return bar

def make_count_bar(parent, bg=COLOR_CARD):
    """Evenly spread counts, number over title. Call bar.show([(title, number), ...])."""
    colors = {"New": COLOR_GREEN, "Modified": COLOR_ACCENT,
              "Orphan backups": COLOR_PURPLE, "On Hold": "#9a3412"}
    bar = tk.Frame(parent, bg=bg)

    def show(counts):
        for w in bar.winfo_children():
            w.destroy()
        for i in range(8):                  # reset columns left from an earlier show
            bar.columnconfigure(i, weight=0, uniform="")
        for i, (title, number) in enumerate(counts):
            bar.columnconfigure(i, weight=1, uniform="count")
            item = tk.Frame(bar, bg=bg)
            item.grid(row=0, column=i, sticky="w", padx=8)
            tk.Label(item, text=number, font=("Segoe UI Semibold", 13), bg=bg, bd=0, padx=0, pady=0,
                     fg=STATUS_COLORS.get(title, COLOR_TEXT) if number else COLOR_TEXT).pack(anchor="w")
            tk.Label(item, text=title, font=(FONT, 9), bg=bg, fg=COLOR_MUTED,
                     bd=0, padx=0, pady=0).pack(anchor="w")

    bar.show = show
    return bar

def make_count_boxes(parent, bg=COLOR_BG):
    """Separate compact bordered box per count. Call boxes.show([(title, number), ...])."""
    colors = {"Total": COLOR_ACCENT, "New": COLOR_GREEN, "Modified": COLOR_ORANGE,
              "Orphan backups": COLOR_PURPLE, "On Hold": "#9a3412"}
    row = tk.Frame(parent, bg=bg)

    def show(counts):
        for w in row.winfo_children():
            w.destroy()
        for title, number in counts:
            box = tk.Frame(row, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)
            box.pack(side="left", padx=(0, 5))
            tk.Label(box, text=title, font=(FONT, 8), bg=COLOR_CARD,
                     fg=COLOR_MUTED).pack(side="left", padx=(7, 5), pady=2)
            tk.Label(box, text=number, font=("Segoe UI Semibold", 9), bg=COLOR_CARD,
                     fg=STATUS_COLORS.get(title, COLOR_TEXT) if number else COLOR_MUTED).pack(side="left", padx=(0, 7), pady=2)

    row.show = show
    return row

def make_ratio_strip(parent, before=None, footer="", badge=None, note=""):
    """Total + legend over a proportion bar. Call strip.show([("Total", n), (title, number), ...]); show([]) hides it."""
    strip = tk.Frame(parent, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER, padx=10, pady=8)

    def show(counts):
        for w in strip.winfo_children():
            w.destroy()
        if not counts:
            strip.pack_forget()
            return
        total, parts = counts[0][1], counts[1:]

        head = tk.Frame(strip, bg=COLOR_CARD)
        head.pack(fill="x")
        tk.Label(head, text="Total %d SP%s" % (total, "" if total == 1 else "s"), font=("Segoe UI Semibold", 12),
                 bg=COLOR_CARD, fg=COLOR_TEXT, padx=0).pack(side="left")
        if badge:
            text, fg, bg = badge
            tk.Label(head, text=text, font=("Segoe UI Semibold", 9), fg=fg, bg=bg,
                     padx=8, pady=1).pack(side="left", padx=(12, 0))
        for title, number in reversed(parts):       # packed from the right
            tk.Label(head, text=number, font=("Segoe UI Semibold", 9), bg=COLOR_CARD,
                     fg=COLOR_TEXT, padx=0).pack(side="right")
            tk.Label(head, text=title, font=(FONT, 9), bg=COLOR_CARD,
                     fg=COLOR_MUTED).pack(side="right", padx=(0, 3))
            tk.Label(head, text="●", font=(FONT, 9), bg=COLOR_CARD,
                     fg=STATUS_COLORS.get(title, COLOR_MUTED), padx=0).pack(side="right", padx=(16, 0))

        track = tk.Frame(strip, bg="#f1f5f9", height=6)
        track.pack(fill="x", pady=(4, 0))
        bar_parts = [(t, n) for t, n in parts if n and t != "Orphan backups"]
        whole = sum(n for _t, n in bar_parts)
        x = 0.0
        for title, number in bar_parts:
            share = number / whole
            tk.Frame(track, bg=STATUS_COLORS.get(title, COLOR_MUTED)).place(relx=x, relwidth=share, relheight=1)
            x += share

        if footer:
            line = tk.Frame(strip, bg=COLOR_CARD)
            line.pack(fill="x", pady=(6, 0))
            segments = [(footer, COLOR_MUTED)] if isinstance(footer, str) else footer
            for text, fg in segments:
                tk.Label(line, text=text, font=(FONT, 9), bg=COLOR_CARD, fg=fg,
                         bd=0, padx=0, justify="left").pack(side="left")
        if note:
            tk.Label(strip, text=note, font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_MUTED, padx=0,
                     justify="left", anchor="w", wraplength=860).pack(fill="x", pady=(4, 0))
            
        strip.pack(fill="x", pady=(12, 0), before=before)

    strip.show = show
    return strip    

def make_summary_card(parent, title=None, footer="", badge=None, before=None, inline=False):
    """Card with counts, optional title, badge (text, fg, bg) and footer. Call card.show(counts).
    before: the card packs itself above that widget, and hides when counts is empty."""
    card = tk.Frame(parent, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)

    if title:
        head = tk.Frame(card, bg=COLOR_CARD)
        head.pack(side="left" if inline else "top", fill="x", padx=12, pady=(0 if inline else 8, 0))
        tk.Label(head, text=title, font=("Segoe UI Semibold", 10), bg=COLOR_CARD,
                 fg=COLOR_TEXT, padx=0).pack(side="left")
        if badge:
            text, fg, bg = badge
            tk.Label(head, text=text, font=("Segoe UI Semibold", 9), fg=fg, bg=bg,
                     padx=8, pady=1).pack(side="right")

    bar = make_count_bar(card)
    bar.pack(side="left" if inline else "top", fill="x", expand=inline, padx=4, pady=4 if inline else 6)

    if footer:
        tk.Label(card, text=footer, font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_MUTED, padx=0,
                 justify="left", anchor="w", wraplength=860).pack(fill="x", padx=12, pady=(0, 8))

    def show(counts):
        bar.show(counts)
        if before:
            if counts:
                card.pack(fill="x", pady=(12, 0), before=before)
            else:
                card.pack_forget()

    card.show = show
    return card

def bind_horizontal_wheel(widgets, scroll_fn):
    """Shift+wheel / touchpad two-finger sideways scroll -> scroll_fn(units)."""
    acc = [0.0]

    def handler(event):
        if event.num == 6:            # Linux: scroll left
            units = -4
        elif event.num == 7:          # Linux: scroll right
            units = 4
        else:                         # Windows: Shift+wheel or touchpad horizontal
            acc[0] += -event.delta / 120 * 4     # 4 chars per wheel notch
            units = int(acc[0])
            acc[0] -= units
        if units:
            scroll_fn(units)
        return "break"

    for w in widgets:
        for seq in ("<Shift-MouseWheel>", "<Button-6>", "<Button-7>"):
            try:
                w.bind(seq, handler)
            except tk.TclError:
                pass

def add_tooltip(widget, text):
    tip = {"w": None}

    def show(_e):
        if tip["w"]:
            return
        w = tk.Toplevel(widget)
        w.wm_overrideredirect(True)
        w.wm_geometry("+%d+%d" % (widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height() + 4))
        tk.Label(w, text=text, font=(FONT, 9), bg=COLOR_HEADER, fg="white", padx=8, pady=3).pack()
        tip["w"] = w

    def hide(_e):
        if tip["w"]:
            tip["w"].destroy()
            tip["w"] = None

    widget.bind("<Enter>", show, add="+")
    widget.bind("<Leave>", hide, add="+")

def with_width_pad(left_rows, right_rows):
    """Add one blank row to both sides, padded to the longest line on either side.
    Both panes then have the same scrollable width, so a shared scrollbar stays aligned."""
    width = max((len(t.expandtabs()) for t, _tag in left_rows + right_rows), default=0)
    if not width:
        return left_rows, right_rows
    pad = (" " * width, "equal")
    return left_rows + [pad], right_rows + [pad]    

def spin_value(var, default):
    """Read a Spinbox IntVar safely (empty or invalid text falls back to default)."""
    try:
        return max(0, int(var.get()))
    except (tk.TclError, ValueError):
        return default

def make_spin(parent, var, command):
    """Themed Spinbox (ttk, styled in apply_ttk_theme)."""
    sb = ttk.Spinbox(parent, from_=0, to=500, width=4, textvariable=var,
                     font=(FONT, 9), command=command)
    sb.bind("<Return>", lambda _e: command())
    sb.bind("<FocusOut>", lambda _e: command())
    return sb    

def comment_flags(rows):
    """For each (text, tag) row: True if the line is blank or a comment (-- , //, /* ... */)."""
    flags, in_block = [], False
    for text, _tag in rows:
        s = text.strip()
        if not s:
            flags.append(True)
        elif in_block:
            flags.append(True)
            if "*/" in s:
                in_block = False
        elif s.startswith("--") or s.startswith("//"):
            flags.append(True)
        elif s.startswith("/*"):
            flags.append(True)
            if "*/" not in s[2:]:
                in_block = True
        else:
            flags.append(False)
    return flags

def apply_ttk_theme():
    """Style the ttk widgets (Notebook tabs, Combobox) to match."""
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TNotebook", background=COLOR_BG, borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        font=(FONT, 10, "bold"),
        padding=(14, 5),
        background="#dbe2ea",
        foreground=COLOR_MUTED,
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLOR_CARD)],
        foreground=[("selected", COLOR_ACCENT)],
        expand=[("selected", [0, 0, 0, 0])],  # clam grows the selected tab by default
    )
    style.configure(
        "TCombobox",
        padding=5,
        fieldbackground="#ffffff",
        bordercolor=COLOR_BORDER,
        lightcolor=COLOR_BORDER,
        darkcolor=COLOR_BORDER,
        arrowcolor=COLOR_MUTED,
    )
    style.configure(
        "TSpinbox",
        padding=4,
        fieldbackground="#ffffff",
        foreground=COLOR_TEXT,
        background="#dbe2ea",
        bordercolor=COLOR_BORDER,
        lightcolor=COLOR_BORDER,
        darkcolor=COLOR_BORDER,
        arrowcolor=COLOR_MUTED,
        arrowsize=12,
    )
    style.map(
        "TSpinbox",
        bordercolor=[("focus", COLOR_ACCENT)],
        lightcolor=[("focus", COLOR_ACCENT)],
        darkcolor=[("focus", COLOR_ACCENT)],
        background=[("active", COLOR_BORDER)],
    )
    style.configure(
        "TScrollbar",
        background="#cbd5e1", troughcolor=COLOR_BG, bordercolor=COLOR_BG,
        lightcolor="#cbd5e1", darkcolor="#cbd5e1", arrowcolor=COLOR_MUTED, arrowsize=12,
    )
    style.map("TScrollbar", background=[("active", "#94a3b8")])

    # Checkbutton / Radiobutton (Card = normal text, Warn = orange text)
    for kind in ("Checkbutton", "Radiobutton"):
        for name, fg in (("Card", COLOR_TEXT), ("Warn", "#9a3412")):
            s = name + ".T" + kind
            style.configure(
                s,
                background=COLOR_CARD,
                foreground=fg,
                font=(FONT, 10),
                focuscolor=COLOR_CARD,
                indicatorbackground="#ffffff",
                indicatorforeground="#ffffff",
                bordercolor=COLOR_BORDER,
                lightcolor=COLOR_BORDER,
                darkcolor=COLOR_BORDER,
            )
            style.map(
                s,
                background=[
                    ("active", COLOR_CARD),
                    ("selected", COLOR_CARD),
                    ("!selected", COLOR_CARD),
                ],
                foreground=[
                    ("disabled", COLOR_MUTED),
                    ("selected", fg),
                    ("!selected", fg),
                ],
                indicatorcolor=[
                    ("selected", COLOR_ACCENT),
                    ("pressed", COLOR_ACCENT),
                    ("active", COLOR_ACCENT),
                    ("!selected", "#ffffff"),
                ],
                indicatorbackground=[
                    ("selected", COLOR_ACCENT),
                    ("pressed", COLOR_ACCENT),
                    ("!selected", "#ffffff"),
                ],
            )

# ============================================================
#               PATHS / CONFIG
# ============================================================

def resource_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(relative_path):
    # Bundled files (icon) live in PyInstaller's temp folder when frozen.
    return os.path.join(getattr(sys, "_MEIPASS", resource_base_dir()), relative_path)


CONFIG_FILE = os.path.join(resource_base_dir(), "sp_generator_config.json")
CONFIG_KEYS = ("crf_root", "crf_number", "crf_numbers", "sit_folder", "sample_urls", "script_folder", "recent_sps", "mutes", "sp_order", "beyond_compare_path", "holds", "sps_order_off")

def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            result = {}
            for k in CONFIG_KEYS:
                v = data.get(k)
                if k == "sample_urls":
                    # Accept list of strings; also migrate old single last_sample_url if present
                    if isinstance(v, list):
                        result[k] = [u for u in v if isinstance(u, str) and u.strip()]
                    elif isinstance(data.get("last_sample_url"), str) and data["last_sample_url"].strip():
                        result[k] = [data["last_sample_url"].strip()]
                    else:
                        result[k] = []
                elif k in ("mutes", "sp_order", "holds", "sps_order_off"):
                    result[k] = v if isinstance(v, dict) else {}
                elif isinstance(v, str):
                    result[k] = v
                elif k in ("crf_numbers", "recent_sps"):
                    result[k] = [c for c in v if isinstance(c, str) and c.strip()] if isinstance(v, list) else []
            return result
    except (OSError, ValueError):
        pass
    return {}


def save_config(cfg):
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)
    os.replace(tmp, CONFIG_FILE)  # atomic, so a crash can't corrupt the config


# ============================================================
#               SQL / URL HELPERS
# ============================================================

def extract_sp_name(sql_text):
    """
    Return the stored procedure name from common SQL Server syntax, e.g.
    CREATE PROCEDURE dbo.usp_Test, ALTER PROC [dbo].[usp_Test],
    or CREATE OR ALTER PROCEDURE [dbo].[usp_Test].
    """
    pattern = re.compile(
        r"\b(?:CREATE\s+OR\s+ALTER|CREATE|ALTER)\s+"
        r"(?:PROC(?:EDURE)?)\s+"
        r"(?P<name>(?:\[[^\]]+\]|[A-Za-z_#@][\w$#@]*)"
        r"(?:\s*\.\s*(?:\[[^\]]+\]|[A-Za-z_#@][\w$#@]*)){0,2})",
        re.IGNORECASE,
    )
    match = pattern.search(sql_text or "")
    if not match:
        return None

    # Use the final identifier only for the output filename.
    qualified_name = match.group("name")
    parts = re.findall(r"\[([^\]]+)\]|([A-Za-z_#@][\w$#@]*)", qualified_name)
    identifiers = [bracketed or plain for bracketed, plain in parts]
    return identifiers[-1] if identifiers else None


def clean_sp_name(text):
    """'dbo.usp_Test' / '[dbo].[usp_Test].sql' -> 'usp_Test'"""
    text = (text or "").strip()
    if text.lower().endswith(".sql"):
        text = text[:-4]
    return text.split(".")[-1].strip("[] ")

def split_sp_order(value):
    """Saved order -> (top, bottom). Old format was a plain list (top only)."""
    if isinstance(value, dict):
        return list(value.get("top", [])), list(value.get("bottom", []))
    return list(value or []), []


def build_sp_urls(sample_url, sp_text):
    """Swap the .sql file name in a sample blob URL for each SP in sp_text."""
    match = re.match(r"^([^?#]*/)[^/?#]*\.sql([?#].*)?$", (sample_url or "").strip(), re.IGNORECASE)
    if not match:
        raise ValueError("The sample URL must end with a .sql file name.")
    folder, suffix = match.group(1), match.group(2) or ""

    urls, seen = [], set()
    for token in re.split(r"[\s,;]+", sp_text or ""):
        sp_name = clean_sp_name(token)
        if sp_name and sp_name.lower() not in seen and not sp_name.lower().endswith("_old"):
            seen.add(sp_name.lower())
            urls.append(folder + sp_name + ".sql" + suffix)
    return urls


def build_scripts_url(sample_url, crf_number, crf_folder_name):
    """
    Build the QA Scripts DeploymentQueries URL from a sample blob URL.
    Example:
      .../blob/master/QA%20Scripts/ECRF-6398/ECRF-6398-13072026_DeploymentQueries.sql
    Directory uses CRF number; filename uses the full CRF folder name (with date).
    """
    sample_url = (sample_url or "").strip()
    crf_number = (crf_number or "").strip()
    crf_folder_name = (crf_folder_name or "").strip()
    if not sample_url or not crf_number:
        return None

    match = re.match(r"^(.*?/blob/master/)", sample_url, re.IGNORECASE)
    if not match:
        return None

    base = match.group(1)
    file_stem = crf_folder_name or crf_number
    return base + "QA%20Scripts/" + crf_number + "/" + file_stem + "_DeploymentQueries.sql"


def read_sql(path):
    with open(path, "r", encoding="utf-8-sig") as file:
        return file.read()

def find_crf_folder(crf_root, crf_number):
    if not os.path.isdir(crf_root):
        raise FileNotFoundError("CRF root folder does not exist:\n" + crf_root)

    crf_number = crf_number.strip().upper()
    matches = []
    for folder in os.listdir(crf_root):
        full_path = os.path.join(crf_root, folder)
        if not os.path.isdir(full_path):
            continue
        name = folder.upper()
        if name == crf_number or name.startswith(crf_number + "-"):
            matches.append(full_path)

    if not matches:
        raise FileNotFoundError(
            "No CRF folder found for " + crf_number + " in:\n" + crf_root
        )
    if len(matches) > 1:
        raise ValueError(
            "Multiple CRF folders match. Enter the full CRF number:\n\n"
            + "\n".join(os.path.basename(path) for path in matches)
        )
    return matches[0]

def sp_file(folder, sp_name):
    """Path of <sp>.sql, or <sp>_modified.sql if only that exists."""
    exact = os.path.join(folder, sp_name + ".sql")
    modified = os.path.join(folder, sp_name + "_modified.sql")
    return modified if not os.path.isfile(exact) and os.path.isfile(modified) else exact

def find_sp_elsewhere(crf_root, sp_name):
    """[(parent_folder, script_folder)] at any depth holding <sp_name>.sql, newest file first."""
    hits = []
    folders = {f.lower(): f for f in SCRIPT_FOLDERS}
    for dirpath, dirs, _files in os.walk(crf_root):
        sf = folders.get(os.path.basename(dirpath).lower())
        if sf:
            dirs[:] = []      # don't go into Backup
            path = sp_file(dirpath, sp_name)
            if os.path.isfile(path):
                hits.append((os.path.getmtime(path), os.path.dirname(dirpath), sf))
    return [(c, s) for _t, c, s in sorted(hits, reverse=True)]

def list_sql(folder):
    """{file name: full path} of the .sql files directly inside folder (_old.sql skipped)."""
    if not os.path.isdir(folder):
        return {}
    return {n: os.path.join(folder, n) for n in os.listdir(folder)
            if n.lower().endswith(".sql") and not n.lower().endswith("_old.sql")
            and os.path.isfile(os.path.join(folder, n))}

#min_common is characters length for grouping similar names SPs together
def sort_sp_names(rank, min_common=10):
    """rank: {sp name: 0 New / 1 Modified / 2 Unchanged}.
    New first; then families that contain a New SP; then other families; standalone SPs last."""
    names = list(rank)
    core = {n: re.sub(r"^u?sp_", "", n, flags=re.I).lower() for n in names}
    parent = {n: n for n in names}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if len(os.path.commonprefix([core[a], core[b]])) >= min_common:
                parent[find(a)] = find(b)

    members = {}
    for n in names:
        members.setdefault(find(n), []).append(n)

    def key(n):
        if rank[n] == 0:
            return (0, 0, 0, "", 0, n.lower())
        group = members[find(n)]
        return (1,
                0 if any(rank[m] == 0 for m in group) else 1,
                1 if len(group) == 1 else 0,
                min(m.lower() for m in group),
                rank[n],
                n.lower())

    return sorted(names, key=key)

def name_problem(expected, sql_text, label):
    """Return a message if the SP name inside sql_text differs from expected."""
    found = extract_sp_name(sql_text)
    if not found:
        return label + ": no CREATE/ALTER PROCEDURE found in the script."
    if found.lower() != expected.lower():
        return label + ": script is for '" + found + "' but expected '" + expected + "'."
    return None

def extract_sp_action(sql_text):
    """Return 'CREATE', 'ALTER' or 'CREATE OR ALTER' for the first procedure statement, else None."""
    m = re.search(r"\b(CREATE\s+OR\s+ALTER|CREATE|ALTER)\s+PROC(?:EDURE)?\b", sql_text or "", re.IGNORECASE)
    return re.sub(r"\s+", " ", m.group(1).upper()) if m else None

def action_problem(label, sql_text, is_backup, has_backup):
    """Backup must be CREATE. Scripts file must be ALTER when a backup exists, CREATE when it is a new SP."""
    action = extract_sp_action(sql_text)
    if is_backup and action == "ALTER":
        return label + ": Backup should contain CREATE PROCEDURE but has ALTER."
    if not is_backup and has_backup and action == "CREATE":
        return label + ": has a Backup, so it should be ALTER PROCEDURE but has CREATE."
    if not is_backup and not has_backup and action == "ALTER":
        return label + ": new SP (no Backup), so it should be CREATE PROCEDURE but has ALTER."
    return None

def normalize_sql(text):
    """For 'unchanged' checks: ignore CRLF, trailing spaces, and CREATE vs ALTER on the header."""
    text = "\n".join(l.rstrip() for l in (text or "").replace("\r\n", "\n").strip().split("\n"))
    return re.sub(r"\b(?:CREATE\s+OR\s+ALTER|CREATE|ALTER)(\s+PROC(?:EDURE)?\b)", r"ALTER\1", text, count=1, flags=re.IGNORECASE)

def sql_sanitize(text):
    """Blank out comments, string literals and [bracketed] names (newlines kept, so line numbers stay valid).
    Returns (clean_text, issues)."""
    text = text or ""
    out, issues, i, n = [], [], 0, len(text)
    blank = lambda s: re.sub(r"[^\n]", " ", s)
    while i < n:
        two = text[i:i + 2]
        if two == "--":
            j = text.find("\n", i)
            j = n if j < 0 else j
        elif two == "/*":
            j = text.find("*/", i + 2)
            if j < 0:
                issues.append("unclosed /* comment")
                j = n
            else:
                j += 2
        elif text[i] == "'":
            j = i + 1
            while j < n and not (text[j] == "'" and text[j + 1:j + 2] != "'"):
                j += 2 if text[j] == "'" else 1
            if j >= n:
                issues.append("unclosed string literal")
            j = min(j + 1, n)
        elif text[i] == "[":
            j = text.find("]", i)
            j = i + 1 if j < 0 else j + 1
        else:
            out.append(text[i])
            i += 1
            continue
        out.append(blank(text[i:j]))
        i = j
    return "".join(out), issues


def syntax_problems(sql_text):
    """Heuristic sanity check (not a T-SQL parser): comments, strings, parentheses, BEGIN/CASE vs END."""
    clean, issues = sql_sanitize(sql_text)
    if "*/" in clean:
        issues.append("stray */ without a matching /*")
    depth = 0
    for ch in clean:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                break
    if depth != 0:
        issues.append("unbalanced parentheses")
    opens = len(re.findall(
        r"(?<![@#\w.])(?:BEGIN(?!\s+(?:TRAN|TRANSACTION|DISTRIBUTED)\b)|CASE)\b", clean, re.I))
    closes = len(re.findall(r"(?<![@#\w.])END\b", clean, re.I))
    if opens != closes:
        issues.append("BEGIN/CASE vs END count mismatch (%d vs %d)" % (opens, closes))
    return issues

def copy_html_links(urls):
    """Put URLs on the clipboard as HTML hyperlinks (plus plain text fallback) so Outlook keeps them as links."""
    import html as _html
    import win32clipboard
    fragment = "<br>".join('<a href="%s">%s</a>' % (_html.escape(u, quote=True), _html.escape(u)) for u in urls)
    body = "<html><body><!--StartFragment-->" + fragment + "<!--EndFragment--></body></html>"
    head = "Version:0.9\r\nStartHTML:%010d\r\nEndHTML:%010d\r\nStartFragment:%010d\r\nEndFragment:%010d\r\n"
    hlen = len(head % (0, 0, 0, 0))
    b = body.encode("utf-8")
    start_frag = hlen + len(body[:body.index("<!--StartFragment-->") + 20].encode("utf-8"))
    end_frag = hlen + len(body[:body.index("<!--EndFragment-->")].encode("utf-8"))
    data = (head % (hlen, hlen + len(b), start_frag, end_frag)).encode("utf-8") + b
    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.RegisterClipboardFormat("HTML Format"), data)
        win32clipboard.SetClipboardData(win32clipboard.CF_UNICODETEXT, "\r\n".join(urls))
    finally:
        win32clipboard.CloseClipboard()


_STMT_END = frozenset((
    "SELECT", "INSERT", "UPDATE", "DELETE", "MERGE", "DECLARE", "SET", "IF", "ELSE", "WHILE", "BEGIN",
    "END", "EXEC", "EXECUTE", "RETURN", "PRINT", "CREATE", "ALTER", "DROP", "TRUNCATE", "COMMIT",
    "ROLLBACK", "RAISERROR", "THROW", "OPEN", "CLOSE", "FETCH", "GOTO", "GO", "USE"))
_DML_SKIP_PREV = frozenset(("ON", "FOR", "THEN", "GRANT", "DENY", "REVOKE", "AFTER", "OF", ","))


def risky_statements(sql_text):
    """DROP (except temp tables), TRUNCATE TABLE (except #temp), DELETE/UPDATE without a top-level WHERE.
    Temp tables / table variables are ignored. Text inside strings (dynamic SQL) is not scanned."""
    clean, _issues = sql_sanitize(sql_text)
    found = []
    line = lambda pos: clean.count("\n", 0, pos) + 1

    for m in re.finditer(r"(?<![@#\w.])DROP\s+(?!TABLE\s+(?:IF\s+EXISTS\s+)?#)\w+(?:\s+\S+)?", clean, re.I):
        found.append((line(m.start()), " ".join(m.group(0).split())))
    for m in re.finditer(r"(?<![@#\w.])TRUNCATE\s+TABLE\s+(?!#)\S+", clean, re.I):
        found.append((line(m.start()), " ".join(m.group(0).split())))

    for m in re.finditer(r"(?<![@#\w.])(DELETE|UPDATE)\b(?!\s*\(|\s+STATISTICS)", clean, re.I):
        prev = re.search(r"(\w+|,)\s*$", clean[max(0, m.start() - 40):m.start()])
        if prev and prev.group(1).upper() in _DML_SKIP_PREV:
            continue                                   # ON DELETE CASCADE, FOR UPDATE, MERGE ... THEN UPDATE
        if re.match(r"\s*(?:FROM\s+)?[#@]", clean[m.end():], re.I):
            continue                                   # temp table / table variable
        has_where, depth, cases = False, 0, 0
        set_seen = m.group(1).upper() != "UPDATE"      # UPDATE's own SET must not end the statement
        for t in re.finditer(r"[A-Za-z_@#][\w@#$]*|[();]", clean[m.end():]):
            w = t.group(0).upper()
            if w == "(":
                depth += 1
            elif w == ")":
                depth -= 1
                if depth < 0:
                    break
            elif depth:
                continue
            elif w == ";":
                break
            elif w == "CASE":
                cases += 1
            elif w == "END":
                if cases:
                    cases -= 1
                else:
                    break
            elif cases:
                continue
            elif w == "WHERE":
                has_where = True
                break
            elif w == "SET" and not set_seen:
                set_seen = True
            elif w in _STMT_END:
                break
        if not has_where:
            found.append((line(m.start()), m.group(1).upper() + " without WHERE"))

    return ["line %d: %s" % item for item in sorted(found)]

# ============================================================
#               COMPARE WINDOW (full screen / multi-file)
# ============================================================

def diff_key(line, ignore_case, ignore_ws):
    """What a line is compared as (case / blanks optionally dropped)."""
    if ignore_ws:
        line = re.sub(r"\s+", "", line)
    return line.lower() if ignore_case else line


def char_view(text, ignore_case, ignore_ws):
    """Text as compared, plus the original index of every kept character."""
    chars, idx = [], []
    for i, ch in enumerate(text):
        if ignore_ws and ch.isspace():
            continue
        for c in (ch.lower() if ignore_case else ch):
            chars.append(c)
            idx.append(i)
    return "".join(chars), idx

def replace_rows(old_chunk, new_chunk, threshold=0.6, key=lambda s: s):
    """Align an uneven replace block: pair similar lines (shown as 'replace'),
    the rest become pure delete / insert."""
    left, right, j = [], [], 0
    for o in old_chunk:
        best, best_r = None, threshold
        for k in range(j, len(new_chunk)):
            r = difflib.SequenceMatcher(None, key(o), key(new_chunk[k]), autojunk=False).ratio()
            if r > best_r:
                best, best_r = k, r
        if best is None:
            left.append((o, "delete"))
            right.append(("", "pad"))
            continue
        for t in new_chunk[j:best]:
            left.append(("", "pad"))
            right.append((t, "insert"))
        left.append((o, "replace"))
        right.append((new_chunk[best], "replace"))
        j = best + 1
    for t in new_chunk[j:]:
        left.append(("", "pad"))
        right.append((t, "insert"))
    return left, right


def paint_inline(left_w, right_w, left_rows, right_rows, ignore_case=False, ignore_ws=False):
    """Highlight the exact characters that differ on paired 'replace' rows."""
    for w in (left_w, right_w):
        w.configure(state="normal")
        w.tag_remove("inline", "1.0", tk.END)
    for idx, ((lt, ltag), (rt, rtag)) in enumerate(zip(left_rows, right_rows), start=1):
        if ltag != "replace" or rtag != "replace":
            continue
        lv, li = char_view(lt, ignore_case, ignore_ws)
        rv, ri = char_view(rt, ignore_case, ignore_ws)
        sm = difflib.SequenceMatcher(None, lv, rv, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            if i2 > i1:
                left_w.tag_add("inline", "%d.%d" % (idx, li[i1]), "%d.%d" % (idx, li[i2 - 1] + 1))
            if j2 > j1:
                right_w.tag_add("inline", "%d.%d" % (idx, ri[j1]), "%d.%d" % (idx, ri[j2 - 1] + 1))
    for w in (left_w, right_w):
        w.configure(state="disabled")


def _equal_rows(o_chunk, n_chunk, key):
    """Matching block: pair the real lines; blank-line runs may differ in length."""
    left, right = [], []
    oi = [k for k, t in enumerate(o_chunk) if key(t)]
    ni = [k for k, t in enumerate(n_chunk) if key(t)]
    po = pn = 0

    def gap(ob, nb):
        for t in range(max(len(ob), len(nb))):
            left.append((ob[t] if t < len(ob) else "", "equal"))
            right.append((nb[t] if t < len(nb) else "", "equal"))

    for a, b in zip(oi, ni):
        gap(o_chunk[po:a], n_chunk[pn:b])
        left.append((o_chunk[a], "equal"))
        right.append((n_chunk[b], "equal"))
        po, pn = a + 1, b + 1
    gap(o_chunk[po:], n_chunk[pn:])
    return left, right


def build_diff_rows(old, new, ignore_case=False, ignore_ws=False):
    """Align two scripts side by side.
    Returns (left_rows, right_rows, change_rows); rows are (text, tag), equal length."""
    if not old.strip():
        lines = new.splitlines()
        right = [(line, "insert") for line in lines] or [("", "equal")]
        left = [("(no backup — New SP)", "pad")] + [("", "pad")] * (len(right) - 1)
        change_rows = list(range(len(lines)))
        return left, right, change_rows

    key = lambda s: diff_key(s, ignore_case, ignore_ws)
    old_lines, new_lines = old.splitlines(), new.splitlines()
    if ignore_ws:   # blank lines don't take part in matching
        oi = [i for i, t in enumerate(old_lines) if key(t)]
        ni = [j for j, t in enumerate(new_lines) if key(t)]
    else:
        oi, ni = list(range(len(old_lines))), list(range(len(new_lines)))

    matcher = difflib.SequenceMatcher(
        None, [key(old_lines[i]) for i in oi], [key(new_lines[j]) for j in ni], autojunk=False)
    ops = matcher.get_opcodes()
    left, right = [], []
    po = pn = 0
    for n, (tag, i1, i2, j1, j2) in enumerate(ops):
        last = n == len(ops) - 1
        o_end = len(old_lines) if last else (oi[i2 - 1] + 1 if i2 > i1 else po)
        n_end = len(new_lines) if last else (ni[j2 - 1] + 1 if j2 > j1 else pn)
        o_chunk, n_chunk = old_lines[po:o_end], new_lines[pn:n_end]
        po, pn = o_end, n_end

        if tag != "equal" and ignore_ws:
            a = next((k for k, t in enumerate(o_chunk) if key(t)), len(o_chunk))
            b = next((k for k, t in enumerate(n_chunk) if key(t)), len(n_chunk))
            l, r = _equal_rows(o_chunk[:a], n_chunk[:b], key)   # leading blanks -> plain rows
            left += l
            right += r
            o_chunk, n_chunk = o_chunk[a:], n_chunk[b:]
            
        if tag == "equal":
            l, r = _equal_rows(o_chunk, n_chunk, key)
            left += l
            right += r
        elif tag == "replace" and len(o_chunk) == len(n_chunk):
            left += [(t, "replace") for t in o_chunk]
            right += [(t, "replace") for t in n_chunk]
        elif tag == "replace":
            l, r = replace_rows(o_chunk, n_chunk, key=key)
            left += l
            right += r
        else:  # delete / insert
            left += [(t, "delete") for t in o_chunk] + [("", "pad")] * len(n_chunk)
            right += [("", "pad")] * len(o_chunk) + [(t, "insert") for t in n_chunk]

    change_rows = [
        i for i, ((_a, lt), (_b, rt)) in enumerate(zip(left, right))
        if lt != "equal" or rt != "equal"
    ]
    return left, right, change_rows


def group_hunks(change_rows):
    """Consecutive changed rows -> blocks [(first_row, last_row), ...]."""
    hunks = []
    for row in change_rows:
        if hunks and row == hunks[-1][1] + 1:
            hunks[-1] = (hunks[-1][0], row)
        else:
            hunks.append((row, row))
    return hunks

class DiffSearch(tk.Frame):
    """Find bar for a pair of read-only diff panes (Both / Left / Right)."""

    def __init__(self, parent, left, right):
        super().__init__(parent, bg=COLOR_CARD)
        self.panes = {"left": left, "right": right}
        self.query = tk.StringVar()
        self.side = tk.StringVar(value="both")
        self.case = tk.BooleanVar(value=False)
        self.matches, self.pos = [], -1

        for w in (left, right):
            w.tag_configure("search", background="#fde68a", foreground="#78350f")
            w.tag_configure("search_current", background="#f97316", foreground="white")
            w.tag_raise("search")
            w.tag_raise("search_current")
            w.tag_raise("sel")

        for name, w in self.panes.items():
            w.bind("<Button-1>", lambda _e, n=name: self._on_pane_click(n), add="+")    

        tk.Label(self, text="Find:", font=(FONT, 9, "bold"), bg=COLOR_CARD,
                 fg=COLOR_TEXT).pack(side="left", padx=(0, 6))
        self.entry = make_entry(self, textvariable=self.query, width=28)
        self.entry.pack(side="left", ipady=3, padx=(0, 8))
        for text, value in (("Both", "both"), ("Left", "left"), ("Right", "right")):
            make_chip(self, text, self.side, value, self.refresh).pack(side="left", padx=(0, 4))
        make_chip(self, "Aa", self.case, command=self.refresh).pack(side="left", padx=(4, 8))
        make_button(self, "Prev", lambda: self.step(-1), COLOR_TEAL,
                    pady=3, padx=10, font_size=9).pack(side="left", padx=(0, 4))
        make_button(self, "Next", lambda: self.step(1), COLOR_TEAL,
                    pady=3, padx=10, font_size=9).pack(side="left")
        self.count_lbl = tk.Label(self, font=(FONT, 9, "bold"), bg=COLOR_CARD, fg=COLOR_MUTED)
        self.count_lbl.pack(side="left", padx=10)

        self.query.trace_add("write", lambda *_: self.refresh())
        self.entry.bind("<Return>", lambda _e: self.step(1))
        self.entry.bind("<Shift-Return>", lambda _e: self.step(-1))
        self.entry.bind("<Escape>", self._on_escape)

    # def focus_entry(self):
    #     pane, self.last_pane = self.last_pane, None    # a click applies to the next Ctrl+F only
    #     if pane and self.side.get() != pane:
    #         self.side.set(pane)                        # chips repaint themselves via the variable
    #         self.refresh()
    #     self.entry.focus_set()
    #     self.entry.selection_range(0, tk.END)
    #     return "break"

    def focus_entry(self):
        self.entry.focus_set()
        self.entry.selection_range(0, tk.END)
        return "break"

    def _on_pane_click(self, name):
        self.panes[name].focus_set()
        if self.side.get() != name:
            self.side.set(name)          # chips repaint immediately via the variable
            self.refresh(jump=False)     # re-scope any active search without scrolling

    def _on_escape(self, _e):
        self.side.set("both")
        self.query.set("")                    # clears the text and the highlights
        self.winfo_toplevel().focus_set()     # leave the Find box
        return "break"                        # don't let the window see this Esc

    def refresh(self, jump=True):
        """Re-run the search (call after the panes are repainted; jump=False keeps the scroll position)."""
        for w in self.panes.values():
            w.tag_remove("search", "1.0", tk.END)
            w.tag_remove("search_current", "1.0", tk.END)
        self.matches, self.pos = [], -1

        q = self.query.get()
        if q:
            n = tk.IntVar()
            for name, w in self.panes.items():
                if self.side.get() not in ("both", name):
                    continue
                start = "1.0"
                while True:
                    idx = w.search(q, start, stopindex=tk.END, nocase=not self.case.get(), count=n)
                    if not idx or not n.get():
                        break
                    end = "%s+%dc" % (idx, n.get())
                    w.tag_add("search", idx, end)
                    self.matches.append((w, name, idx, end))
                    start = end
            self.matches.sort(key=lambda m: (int(m[2].split(".")[0]), m[1] == "right",
                                             int(m[2].split(".")[1])))

        if not q:
            self.count_lbl.config(text="")
        elif not self.matches:
            self.count_lbl.config(text="No matches")
        elif jump:
            self.step(1)
        else:
            self.count_lbl.config(text="%d found" % len(self.matches))

    def step(self, direction):
        if not self.matches:
            return "break"
        self.pos = (self.pos + direction) % len(self.matches)
        w, name, a, b = self.matches[self.pos]
        for p in self.panes.values():
            p.tag_remove("search_current", "1.0", tk.END)
        w.tag_add("search_current", a, b)
        w.see(a)
        other = self.panes["right" if name == "left" else "left"]
        other.yview_moveto(w.yview()[0])      # keep both panes on the same row
        self.count_lbl.config(text="%d / %d" % (self.pos + 1, len(self.matches)))
        return "break"

class CompareWindow(tk.Toplevel):
    """Resizable side-by-side compare window.
    items: list of (name, old_text, new_text). Not transient on purpose, so the
    window keeps its own minimize / maximize buttons."""

    def __init__(self, app, items, start=0, fullscreen=False, close_on_exit=False,
                titles=("Backup (old)", "Modified (new)")):
        super().__init__(app.root)
        self.titles = titles
        self.app = app                      # shares the Diffs / Context settings with the main window
        self.close_on_exit = close_on_exit  # True -> leaving full screen closes this window
        self.items = items
        self.index = 0
        self.left_rows, self.right_rows = [], []
        self.change_rows, self.hunks = [], []
        self.display_to_full = []
        self.nav_index = -1
        self._syncing = False
        self._xsyncing = False
        self._last_esc = -10**9

        self.title("Compare Files")
        self.geometry("1400x850")
        self.minsize(900, 500)
        self.configure(bg=COLOR_BG)
        self._build()
        if fullscreen:
            self.set_fullscreen(True)
        else:
            try:
                self.state("zoomed")        # open maximized; min/max/restore still work
            except tk.TclError:
                pass
        self.show_item(start)
        self.focus_set()

    # ---------- UI ----------
    def _build(self):
        app = self.app

        # Row 1: file navigation
        nav = tk.Frame(self, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)
        nav.pack(fill="x", padx=10, pady=(10, 0))
        inner = tk.Frame(nav, bg=COLOR_CARD)
        inner.pack(fill="x", padx=10, pady=8)

        make_button(inner, "◀ Prev File", lambda: self.show_item(self.index - 1),
                    COLOR_PURPLE, pady=4, padx=10, font_size=9).pack(side="left")
        make_button(inner, "Next File ▶", lambda: self.show_item(self.index + 1),
                    COLOR_PURPLE, pady=4, padx=10, font_size=9).pack(side="left", padx=(6, 12))

        names = [name for name, _old, _new in self.items]
        # measure the longest name so the dropdown never truncates
        max_chars = max((len(n) for n in names), default=40)
        # Sensible range: never narrower than 45, never wider than 70
        width = min(max(max_chars + 1, 45), 70)

        self.file_combo = ttk.Combobox(
            inner, state="readonly", font=LABEL_FONT, width=width,
            values=names,
        )
        self.file_combo.pack(side="left", padx=(0, 8))
        self.file_combo.bind("<<ComboboxSelected>>", lambda _e: self.show_item(self.file_combo.current()))

        self.status_lbl = tk.Label(inner, font=(FONT, 9, "bold"), bg=COLOR_CARD, fg=COLOR_MUTED)
        self.status_lbl.pack(side="left", padx=(12, 0))

         # Counts, same format as the Generate URLs popup
        new_n = sum(1 for _n, o, _w in self.items if not o.strip())
        same_n = sum(1 for _n, o, w in self.items if o.strip() and normalize_sql(o) == normalize_sql(w))
        mod_n = len(self.items) - new_n - same_n

        # tk.Label(
        #     inner, font=(FONT, 9, "bold"), bg=COLOR_CARD, fg=COLOR_MUTED,
        #     text="Total: %d    New: %d    Modified: %d    Unchanged: %d" % (len(self.items), new_n, mod_n, same_n),
        # ).pack(side="left", padx=(24, 0))
        # New Modern Total Counts
        # count_bar = make_count_bar(inner)
        # count_bar.show([("Total", len(self.items)), ("New", new_n), ("Modified", mod_n), ("Unchanged", same_n)])
        # count_bar.pack(side="left", padx=(24, 0))

        # card = make_summary_card(self)
        # card.show([("Total", len(self.items)), ("New", new_n), ("Modified", mod_n), ("Unchanged", same_n)])
        # card.pack(fill="x", padx=10, pady=(8, 0))

        self.fs_btn = make_button(inner, "Full Screen (F11)", self.toggle_fullscreen,
                                  COLOR_TEAL, pady=4, padx=10, font_size=9)
        self.fs_btn.pack(side="right")
        make_button(inner, "Open in Beyond Compare", self.open_in_bc, COLOR_ACCENT,
            pady=4, padx=10, font_size=9).pack(side="right", padx=(0, 6))
        
        boxes = make_count_boxes(inner, COLOR_CARD)
        boxes.show([("Total", len(self.items)), ("New", new_n), ("Modified", mod_n), ("Unchanged", same_n)])
        boxes.pack(side="left", padx=(20, 0))

        # Row 2: view controls (variables shared with the main Diff tab)
        bar = tk.Frame(self, bg=COLOR_CARD)
        bar.pack(fill="x", padx=10, pady=(8, 0))
        for text, mode in (("All", "all"), ("Diffs", "diffs")):
            make_chip(bar, text, app._diff_mode, mode, self.repaint).pack(side="left", padx=(0, 6))
        make_chip(bar, "+ Context", app._diff_context, command=self.on_context_toggle).pack(side="left", padx=(0, 8))

        make_chip(bar, "Ignore Case", app._diff_ignore_case, command=self.reload).pack(side="left", padx=(0, 6))
        make_chip(bar, "Ignore Blanks", app._diff_ignore_ws, command=self.reload).pack(side="left", padx=(0, 8))
        
        make_button(bar, "Prev Change", self.prev_change, COLOR_TEAL,
                    pady=3, padx=10, font_size=9).pack(side="left", padx=(0, 4))
        make_button(bar, "Next Change", self.next_change, COLOR_TEAL,
                    pady=3, padx=10, font_size=9).pack(side="left")
        tk.Label(
            bar, text="F7/F8 prev/next change   Ctrl+←/→ prev/next file   Ctrl+F find   F11 full screen",
            font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_MUTED,
        ).pack(side="right")

        # Row 3: context spinboxes
        bar2 = tk.Frame(self, bg=COLOR_CARD)
        bar2.pack(fill="x", padx=10, pady=(6, 0))

        def title(text, padx):
            tk.Label(bar2, text=text, font=(FONT, 9, "bold"), bg=COLOR_CARD, fg=COLOR_TEXT).pack(
                side="left", padx=padx)

        def spin(label, var):
            tk.Label(bar2, text=label, font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_TEXT).pack(
                side="left", padx=(0, 4))
            make_spin(bar2, var, self.repaint).pack(side="left", padx=(0, 12))

        title("Context lines:", (0, 8))
        spin("Before", app._ctx_before)
        spin("After", app._ctx_after)
        title("Comment-only changes:", (8, 8))
        spin("Before", app._ctx_cmt_before)
        spin("After", app._ctx_cmt_after)

        # Panes: one shared vertical scrollbar, one horizontal scrollbar per side
        panes = tk.Frame(self, bg=COLOR_CARD)
        panes.pack(fill="both", expand=True, padx=10, pady=10)
        panes.columnconfigure(0, weight=1)
        panes.columnconfigure(1, weight=1)
        panes.rowconfigure(1, weight=1)

        make_field_label(panes, self.titles[0]).grid(row=0, column=0, sticky="w", pady=(0, 4))
        make_field_label(panes, self.titles[1]).grid(row=0, column=1, sticky="w", padx=(8, 0), pady=(0, 4))

        self.left = self._make_text(panes)
        self.left.grid(row=1, column=0, sticky="nsew", padx=(0, 4))
        self.right = self._make_text(panes)
        self.right.grid(row=1, column=1, sticky="nsew", padx=(4, 0))

        self.vbar = ttk.Scrollbar(panes, orient="vertical", command=self._yview)
        self.vbar.grid(row=1, column=2, sticky="ns")
        self.hbar = ttk.Scrollbar(panes, orient="horizontal", command=self._xview)
        self.hbar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        self.left.configure(xscrollcommand=self._on_xscroll, yscrollcommand=self._on_yscroll)
        self.right.configure(xscrollcommand=self._on_xscroll, yscrollcommand=self._on_yscroll)
        bind_horizontal_wheel(
            (self.left, self.right),
            lambda n: self._xview("scroll", n, "units"),
        )

        self.finder = DiffSearch(self, self.left, self.right)
        self.finder.pack(fill="x", padx=10, pady=(6, 0), before=panes)
        self.bind("<Control-f>", lambda _e: self.finder.focus_entry())
        self.bind("<F3>", lambda _e: self.finder.step(1))
        self.bind("<Shift-F3>", lambda _e: self.finder.step(-1))

        self.bind("<F8>", lambda _e: self.next_change())
        self.bind("<F7>", lambda _e: self.prev_change())
        self.bind("<Control-Right>", lambda _e: self.show_item(self.index + 1))
        self.bind("<Control-Left>", lambda _e: self.show_item(self.index - 1))
        self.bind("<F11>", self.toggle_fullscreen)
        self.bind("<Escape>", self.on_escape)

    def _make_text(self, parent):
        w = tk.Text(
            parent, font=("Consolas", 10), bg="#fafbfc", fg=COLOR_TEXT, relief="flat", bd=0,
            wrap=tk.NONE, highlightthickness=1, highlightbackground=COLOR_BORDER,
            highlightcolor=COLOR_ACCENT, selectbackground="#bfdbfe", padx=8, pady=8,
        )
        w.tag_configure("equal", background="#fafbfc", foreground=COLOR_TEXT)
        w.tag_configure("insert", background="#dcfce7", foreground="#14532d")
        w.tag_configure("delete", background="#fee2e2", foreground="#7f1d1d")
        w.tag_configure("replace", background="#fffbeb", foreground=COLOR_TEXT)
        w.tag_configure("pad", background="#f1f5f9", foreground="#94a3b8")
        # w.tag_configure("inline", background="#fde047", foreground="#422006")
        w.tag_configure("current_change", background="#93c5fd")
        # w.tag_raise("sel")

        w.tag_configure("inline", background="#facc15", foreground="#422006")
        w.tag_raise("inline")          # above the line-level replace colour
        w.tag_raise("current_change")  # keep navigation highlight on top
        w.tag_raise("sel")

        w.configure(state="disabled")
        bind_clean_copy(w)              # clean copy
        return w

    # ---------- scrolling ----------
    def _yview(self, *args):
        self.left.yview(*args)
        self.right.yview(*args)

    def _xview(self, *args):
        self.left.xview(*args)
        self.right.xview(*args)

    def _on_yscroll(self, first, last):
        self.vbar.set(first, last)
        if self._syncing:
            return
        self._syncing = True
        try:
            self.left.yview_moveto(first)
            self.right.yview_moveto(first)
        finally:
            self._syncing = False

    def _on_xscroll(self, first, last):
        self.hbar.set(first, last)
        if self._xsyncing:
            return
        self._xsyncing = True
        try:
            self.left.xview_moveto(first)
            self.right.xview_moveto(first)
        finally:
            self._xsyncing = False

    def on_escape(self, event):
        """Not full screen: Esc closes. Full screen: Esc twice within 0.8s exits."""
        if not self.attributes("-fullscreen"):
            self.destroy()
            return
        if event.time - self._last_esc <= 800:
            self.set_fullscreen(False)
            self._last_esc = -10**9
            return
        self._last_esc = event.time

    def toggle_fullscreen(self, _event=None):
        self.set_fullscreen(not bool(self.attributes("-fullscreen")))

    def set_fullscreen(self, on):
        if not on and self.close_on_exit:
            self.destroy()
            return
        self.attributes("-fullscreen", on)
        self.fs_btn.config(text="Double Esc exit full screen" if on else "Full Screen (F11)")

    # ---------- content ----------
    def open_in_bc(self):
        name, old, new = self.items[self.index]
        self.app.open_in_beyond_compare(name.replace("  [New]", ""), old, new)
        
    def show_item(self, i):
        i %= len(self.items)
        self.index = i
        name, old, new = self.items[i]
        self.left_rows, self.right_rows, self.change_rows = build_diff_rows(
            old, new, self.app._diff_ignore_case.get(), self.app._diff_ignore_ws.get())
        self.hunks = group_hunks(self.change_rows)
        self.nav_index = -1

        self.file_combo.current(i)
        self.title("Compare Files - %s  (%d / %d)" % (name, i + 1, len(self.items)))
        if not old.strip():
            info = "new SP"
        elif self.hunks:
            info = "%d change block(s)" % len(self.hunks)
        else:
            info = "identical"
        self.status_lbl.config(text="%d / %d    %s" % (i + 1, len(self.items), info))

        self.repaint()
        self.after_idle(self.next_change)   # jump to the first change

    def reload(self):
        self.show_item(self.index)

    def on_context_toggle(self):
        if self.app._diff_context.get() and self.app._diff_mode.get() == "all":
            self.app._diff_mode.set("diffs")
        self.repaint()

    def repaint(self):
        app = self.app
        n = len(self.left_rows)
        if app._diff_mode.get() == "all" or not self.change_rows:
            show = list(range(n))
        elif not app._diff_context.get():
            show = list(self.change_rows)
        else:
            left_cmt = comment_flags(self.left_rows)
            right_cmt = comment_flags(self.right_rows)
            before = spin_value(app._ctx_before, 5)
            after = spin_value(app._ctx_after, 5)
            c_before = spin_value(app._ctx_cmt_before, 2)
            c_after = spin_value(app._ctx_cmt_after, 2)
            keep = set()
            for h0, h1 in self.hunks:
                only_comments = all(left_cmt[r] and right_cmt[r] for r in range(h0, h1 + 1))
                b, a = (c_before, c_after) if only_comments else (before, after)
                keep.update(range(max(0, h0 - b), min(n - 1, h1 + a) + 1))
            show = sorted(keep)

        self.display_to_full = show
        left_view, right_view = with_width_pad(
            [self.left_rows[r] for r in show], [self.right_rows[r] for r in show]
        )
        self._paint(self.left, left_view)
        self._paint(self.right, right_view)
        paint_inline(self.left, self.right, left_view, right_view,
                app._diff_ignore_case.get(), app._diff_ignore_ws.get())
        self.finder.refresh(jump=False)

    @staticmethod
    def _paint(widget, rows):
        widget.configure(state="normal")
        widget.delete("1.0", tk.END)
        for text, tag in rows:
            widget.insert(tk.END, text + "\n", tag)
        widget.configure(state="disabled")

    # ---------- change navigation (block-wise) ----------
    def next_change(self):
        self._step(1)

    def prev_change(self):
        self._step(-1)

    def _step(self, direction):
        if not self.hunks:
            return
        if self.nav_index < 0:
            self.nav_index = 0 if direction > 0 else len(self.hunks) - 1
        else:
            self.nav_index = (self.nav_index + direction) % len(self.hunks)
        first, last = self.hunks[self.nav_index]
        try:
            d_first = self.display_to_full.index(first) + 1
            d_last = self.display_to_full.index(last) + 1
        except ValueError:
            return
        for w in (self.left, self.right):
            w.tag_remove("current_change", "1.0", tk.END)
            w.tag_add("current_change", "%d.0" % d_first, "%d.end" % d_last)
        self._yview("%d.0" % max(1, d_first - 3))
        self.after(1200, lambda: [w.tag_remove("current_change", "1.0", tk.END)
                                  for w in (self.left, self.right)])

# ============================================================
#               MAIN APP
# ============================================================

class SPFileGenerator:
    def __init__(self, root):
        self.root = root
        self.root.title("Stored Procedure SQL File Generator")
        self.root.geometry("1100x780")
        self.root.minsize(900, 640)
        self.root.configure(bg=COLOR_BG)
        apply_ttk_theme()

        cfg = load_config()
        self.crf_root_var = tk.StringVar(value=cfg.get("crf_root") or CRF_ROOT)
        self.crf_var = tk.StringVar(value=cfg.get("crf_number", ""))
        self.sit_folder_var = tk.StringVar(value=cfg.get("sit_folder", ""))
        saved_folder = cfg.get("script_folder")
        self.script_folder_var = tk.StringVar(value=saved_folder if saved_folder in SCRIPT_FOLDERS else SCRIPT_FOLDERS[0])
        self.sp_name_var = tk.StringVar()
        self.is_new_var = tk.BooleanVar(value=False)
        
        self.recent_sps = list(cfg.get("recent_sps") or [])
        self.mutes = cfg.get("mutes") or {}   # {crf folder: [muted sp names]}
        self.sp_order = cfg.get("sp_order") or {}   # {crf folder: [sp names, first to last]}
        self.holds = cfg.get("holds") or {}   # {crf folder: [held sp names]}
        self.sps_order_off = cfg.get("sps_order_off") or {}   # {crf folder: True when the custom order is switched off}
        self.show_held = tk.BooleanVar(value=True)
        self.bc_path = cfg.get("beyond_compare_path", "")
        # When True and is_new: on Generate, use SP name from Modified tab content
        # and rename the on-disk file (replace old filename with the new name).
        self.rename_from_script_var = tk.BooleanVar(value=False)
        # Path of the SP file that was opened (so we can delete/rename it if name changes).
        self._opened_sp_path = None
        # Recent sample URLs for the URL generator dropdown (most recent first)
        self.sample_urls = list(cfg.get("sample_urls") or [])

        # Recent CRF numbers for the dropdown (most recent first)
        self.crf_numbers = list(cfg.get("crf_numbers") or [])
        last_crf = cfg.get("crf_number", "").strip()
        if last_crf and last_crf.lower() not in [c.lower() for c in self.crf_numbers]:
            self.crf_numbers.insert(0, last_crf)   # migrate existing single saved value

        self._build_ui()
        self._clean_state = self._tab_state()

        shutil.rmtree(BC_TEMP_DIR, ignore_errors=True)   # old Beyond Compare temp copies
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def save_settings(self):
        try:
            save_config({
                "crf_root": self.crf_root_var.get().strip(),
                "crf_number": self.crf_var.get().strip(),
                "crf_numbers": self.crf_numbers[:MAX_RECENT_CRFS],
                "sit_folder": self.sit_folder_var.get().strip(),
                "sample_urls": self.sample_urls[:MAX_RECENT_URLS],
                "script_folder": self.script_folder_var.get(),
                "recent_sps": self.recent_sps[:MAX_RECENT_SPS],
                "mutes": self.mutes,
                "sp_order": self.sp_order,
                "holds": self.holds,
                "sps_order_off": self.sps_order_off,
                "beyond_compare_path": self.bc_path,
            })
        except OSError:
            pass  # settings are a convenience; never block the tool

    def remember_sample_url(self, url):
        """Push url to the front of recent sample URLs (deduped) and persist."""
        url = (url or "").strip()
        if not url:
            return
        # Keep unique, most-recent first
        self.sample_urls = [url] + [u for u in self.sample_urls if u.lower() != url.lower()]
        self.sample_urls = self.sample_urls[:MAX_RECENT_URLS]
        self.save_settings()

    def remember_crf_number(self, crf):
        """Push crf to the front of the recent CRF numbers (deduped) and persist."""
        crf = (crf or "").strip()
        if not crf:
            return
        self.crf_numbers = ([crf] + [c for c in self.crf_numbers if c.lower() != crf.lower()])[:MAX_RECENT_CRFS]
        self.crf_combo["values"] = self.crf_numbers
        self.save_settings()

    def remember_sp(self, name):
        name = (name or "").strip()
        if not name:
            return
        self.recent_sps = ([name] + [s for s in self.recent_sps if s.lower() != name.lower()])[:MAX_RECENT_SPS]
        self.sp_combo["values"] = self.recent_sps
        self.save_settings()

    # ---- risky-warning mute (per SP) ----
    # ---- verify mutes (per CRF + SP) ----
    def _mute_crf_key(self):
        path = os.path.normpath(self.sit_folder_var.get().strip())
        if os.path.basename(path) in SCRIPT_FOLDERS:
            path = os.path.dirname(path)
        # return os.path.basename(path).lower()
        try:
            rel = os.path.relpath(path, self.crf_root_var.get().strip())
        except ValueError:      # different drive
            rel = ".."
        return (os.path.basename(path) if rel.startswith("..") else rel).lower()

    def is_muted(self, sp_name):
        return sp_name.lower() in self.mutes.get(self._mute_crf_key(), [])

    def toggle_mute(self, sp_name):
        key = self._mute_crf_key()
        sps = set(self.mutes.get(key, [])) ^ {sp_name.lower()}
        if sps:
            self.mutes[key] = sorted(sps)
        else:
            self.mutes.pop(key, None)
        self.save_settings()

    # ---- hold / not deployed (per CRF + SP) ----
    def is_held(self, sp_name):
        return sp_name.lower() in self.holds.get(self._mute_crf_key(), [])

    def toggle_hold(self, sp_name):
        key = self._mute_crf_key()
        sps = set(self.holds.get(key, [])) ^ {sp_name.lower()}
        if sps:
            self.holds[key] = sorted(sps)
        else:
            self.holds.pop(key, None)
        self.save_settings()
        self.update_hold_label()

    def update_hold_label(self):
        if self.is_held(clean_sp_name(self.sp_name_var.get())):
            self.hold_lbl.grid()
        else:
            self.hold_lbl.grid_remove()    

    # ---- unsaved changes ----
    def _tab_state(self):
        return (self.modified_text.get("1.0", "end-1c").rstrip(),
                self.backup_text.get("1.0", "end-1c").rstrip())

    def mark_clean(self):
        self._clean_state = self._tab_state()

    def confirm_discard(self):
        """True when the tabs match what was last opened/saved, or the user agrees to discard edits."""
        if self._tab_state() == self._clean_state:
            return True
        return messagebox.askyesno(
            "Unsaved Changes",
            "The Modified / Backup tabs have changes that were not written to files.\n\nDiscard them?",
            icon="warning",
        )

    # ---- Beyond Compare ----
    def get_bc_path(self):
        if self.bc_path and os.path.isfile(self.bc_path):
            return self.bc_path
        for p in BC_CANDIDATES + (shutil.which("BCompare") or "",):
            if p and os.path.isfile(p):
                self.bc_path = p
                self.save_settings()
                return p
        messagebox.showinfo("Beyond Compare", "Select BCompare.exe (portable or installed).")
        p = filedialog.askopenfilename(
            title="Select BCompare.exe",
            filetypes=[("BCompare.exe", "BCompare.exe"), ("Executable", "*.exe")],
        )
        if not p:
            return None
        self.bc_path = p
        self.save_settings()
        return p

    def open_in_beyond_compare(self, name, old_text, new_text):
        bc = self.get_bc_path()
        if not bc:
            return
        safe = re.sub(r"[^\w.\-]+", "_", name).strip("_") or "SP"
        try:
            left_dir = os.path.join(BC_TEMP_DIR, "Backup")
            right_dir = os.path.join(BC_TEMP_DIR, "Modified")
            os.makedirs(left_dir, exist_ok=True)
            os.makedirs(right_dir, exist_ok=True)
            left = os.path.join(left_dir, safe + ".sql")
            right = os.path.join(right_dir, safe + ".sql")
            for path, text in ((left, old_text), (right, new_text)):
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(text)
            subprocess.Popen(
                [bc, left, right, "/title1=Backup_" + safe, "/title2=Modified_" + safe],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception as ex:
            messagebox.showerror("Beyond Compare", str(ex))

    def open_diff_in_bc(self):
        modified = self.modified_text.get("1.0", "end-1c")
        backup = "" if self.is_new_var.get() else self.backup_text.get("1.0", "end-1c")
        if not modified.strip():
            messagebox.showwarning("Modified SP Required", "Enter or open the modified SP script.")
            return
        name = clean_sp_name(self.sp_name_var.get()) or extract_sp_name(modified) or "Current_SP"
        self.open_in_beyond_compare(name, backup, modified)    

    def on_close(self):
        if not self.confirm_discard():
            return
        self.save_settings()
        self.root.destroy()

    def open_output_folder(self):
        output_dir = self.sit_folder_var.get().strip()
        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning(
                "Output Folder Required",
                "Select or find the exact CRF Scripts output folder first.",
            )
            return
        os.startfile(output_dir)

    def open_fullscreen_diff(self):
        modified = self.modified_text.get("1.0", "end-1c")
        backup = "" if self.is_new_var.get() else self.backup_text.get("1.0", "end-1c")
        if not modified.strip():
            messagebox.showwarning("Modified SP Required", "Enter or open the modified SP script.")
            return
        name = clean_sp_name(self.sp_name_var.get()) or extract_sp_name(modified) or "Current SP"
        CompareWindow(self, [(name, backup, modified)], fullscreen=True, close_on_exit=True)

    def _scripts_plan(self, src, dst, with_backup):
        """[(src_file, dst_file)] for every file under src (Backup subfolder optional)."""
        pairs = []
        for dirpath, _dirs, files in os.walk(src):
            rel = os.path.relpath(dirpath, src)
            if not with_backup and rel.split(os.sep)[0] == "Backup":
                continue
            for f in files:
                stem, ext = os.path.splitext(f)
                if ext.lower() == ".sql" and self.is_held(re.sub(r"_old$", "", stem, flags=re.I)):
                    continue
                pairs.append((os.path.join(dirpath, f), os.path.normpath(os.path.join(dst, rel, f))))
        return pairs

    def compare_script_folders(self, src, dst):
        """Compare two Scripts folders: dst (e.g. SIT) is 'old' on the left, src (e.g. Dev) is 'new' on the right."""
        a, b = list_sql(src), list_sql(dst)
        a, b = ({n: p for n, p in d.items() if not self.is_held(n[:-4])} for d in (a, b))
        src_name, dst_name = os.path.basename(src), os.path.basename(dst)
        diff, only_src, only_dst, same = [], [], [], []
        try:
            for name in sorted(set(a) | set(b), key=str.lower):
                new = read_sql(a[name]) if name in a else ""
                old = read_sql(b[name]) if name in b else ""
                label = name[:-4]
                if name not in b:
                    only_src.append((label + "  [only in " + src_name + "]", old, new))
                elif name not in a:
                    only_dst.append((label + "  [only in " + dst_name + "]", old, new))
                elif normalize_sql(old) == normalize_sql(new):
                    same.append((label, old, new))
                else:
                    diff.append((label, old, new))
        except Exception as ex:
            messagebox.showerror("Read Failed", str(ex))
            return
        items = diff + only_src + only_dst + same      # changed first, identical last
        if not items:
            messagebox.showinfo("Compare Scripts", "No SQL files found in either folder.")
            return
        CompareWindow(self, items, 0, titles=(dst_name, src_name))

    def _swap_plan(self, src, dst, with_backup):
        """{sp name: [(src_file, dst_file), ...]} for SPs that differ between the two Scripts folders.
        A side that has no file is still listed, so swapping moves the file across."""
        names = {}
        for folder in (src, dst):
            for n in list_sql(folder):
                base = re.sub(r"_modified$", "", n[:-4], flags=re.I)
                names.setdefault(base.lower(), base)
        plan = {}
        for base in names.values():
            if self.is_held(base):
                continue
            a, b = sp_file(src, base), sp_file(dst, base)
            # keep the file name when the other side has no file
            if not os.path.isfile(a):
                a = os.path.join(src, os.path.basename(b))
            if not os.path.isfile(b):
                b = os.path.join(dst, os.path.basename(a))
            pairs = [(a, b)]
            if with_backup:
                pairs.append(tuple(os.path.join(f, "Backup", base + ".sql") for f in (src, dst)))
            pairs = [(x, y) for x, y in pairs
                     if (os.path.isfile(x) or os.path.isfile(y))
                     and not (os.path.isfile(x) and os.path.isfile(y) and filecmp.cmp(x, y, shallow=False))]
            if pairs:
                plan[base] = pairs
        return plan

    @staticmethod
    def _swap_files(a, b):
        """Exchange two files (or move the only existing one). File dates travel with the content."""
        has_a, has_b = os.path.isfile(a), os.path.isfile(b)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        os.makedirs(os.path.dirname(b), exist_ok=True)
        if has_a and has_b:
            tmp = a + ".swaptmp"
            os.replace(a, tmp)
            os.replace(b, a)
            os.replace(tmp, b)
        elif has_a:
            os.replace(a, b)
        elif has_b:
            os.replace(b, a)

    def open_swap_dialog(self, src, dst, with_backup):
        """Pick SPs and exchange their files between two Scripts folders."""
        plan = self._swap_plan(src, dst, with_backup)
        src_name, dst_name = os.path.basename(src), os.path.basename(dst)
        if not plan:
            messagebox.showinfo("Swap Scripts", "No differences between " + src_name + " and " + dst_name + ".")
            return

        def mtime(path):
            return os.path.getmtime(path) if os.path.isfile(path) else 0

        def stamp(path):
            return time.strftime("%d-%b-%Y %H:%M", time.localtime(mtime(path))) if mtime(path) else "(no file)"

        win = tk.Toplevel(self.root)
        win.title("Swap Scripts")
        win.geometry("760x420")
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        win.bind("<Escape>", lambda _e: win.destroy())

        tk.Label(
            win, text="Select the SPs to swap between " + src_name + " and " + dst_name
                      + " (Ctrl+click for more than one). Newest in " + src_name + " first.",
            font=(FONT, 10), bg=COLOR_BG, fg=COLOR_TEXT, anchor="w", justify="left", wraplength=720,
        ).pack(fill="x", padx=14, pady=(14, 6))

        btns = tk.Frame(win, bg=COLOR_BG)
        btns.pack(side="bottom", fill="x", padx=14, pady=(0, 14))

        tree = ttk.Treeview(win, columns=("name", "src", "dst"), show="headings", selectmode="extended")
        for col, text, width in (("name", "SP Name", 420), ("src", src_name, 150), ("dst", dst_name, 150)):
            tree.heading(col, text=text, anchor="w")
            tree.column(col, width=width, anchor="w", stretch=col == "name")
        tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        # pairs[0] is the script itself unless only the Backup differs
        order = sorted(plan, key=lambda n: (-mtime(sp_file(src, n)), n.lower()))
        for name in order:
            tree.insert("", "end", iid=name, values=(name, stamp(sp_file(src, name)), stamp(sp_file(dst, name))))

        def do_swap():
            picked = tree.selection()
            if not picked:
                messagebox.showinfo("Nothing Selected", "Select one or more SPs first.", parent=win)
                return
            pairs = [p for name in picked for p in plan[name]]
            files = "\n".join(
                os.path.relpath(a, src) + ("" if os.path.isfile(a) and os.path.isfile(b)
                                          else "   (moves to %s)" % (dst_name if os.path.isfile(a) else src_name))
                for a, b in pairs)
            if not messagebox.askyesno(
                "Swap Files", "Swap between " + src_name + " and " + dst_name + ":\n\n" + files,
                icon="warning", parent=win,
            ) or not self.confirm_discard():
                return
            try:
                for a, b in pairs:
                    self._swap_files(a, b)
            except OSError as ex:
                messagebox.showerror("Swap Failed", str(ex) + "\n\nCheck both folders before retrying.", parent=win)
                return
            win.destroy()

            # reload the tabs if the open SP was swapped
            current = clean_sp_name(self.sp_name_var.get()).lower()
            if current in (n.lower() for n in picked):
                self.mark_clean()
                if os.path.isfile(sp_file(self.sit_folder_var.get().strip(), current)):
                    self.open_sp_files()
                else:
                    self.clear_inputs(notify=False)
            messagebox.showinfo("Swapped", "%d SP(s) swapped between %s and %s." % (len(picked), src_name, dst_name))

        make_button(btns, "Swap Selected", do_swap, COLOR_ORANGE, bold=True).pack(side="right")
        make_button(btns, "Cancel", win.destroy, "#64748b").pack(side="right", padx=(0, 8))
        win.grab_set()
        tree.focus_set()

    def copy_scripts_to(self):
        """Copy every file from the current Scripts Folder (optionally with Backup) into another Scripts Folder of the same CRF."""
        src = self.sit_folder_var.get().strip()
        if not src or not os.path.isdir(src) or os.path.basename(src) not in SCRIPT_FOLDERS:
            messagebox.showwarning(
                "Source Folder Required",
                "Select or find the CRF Scripts folder (SIT/Dev/QA/Staging) first.",
            )
            return

        crf_folder = os.path.dirname(src)
        src_name = os.path.basename(src)
        others = [f for f in SCRIPT_FOLDERS if f != src_name]
        target_var = tk.StringVar(value=others[0])
        backup_var = tk.BooleanVar(value=True)

        win = tk.Toplevel(self.root)
        win.title("Copy Scripts To")
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        win.resizable(False, False)
        win.bind("<Escape>", lambda _e: win.destroy())

        card = make_card(win, "Copy Scripts To")
        card.pack(fill="both", expand=True, padx=14, pady=14)
        body = tk.Frame(card, bg=COLOR_CARD)
        body.pack(fill="both", expand=True, padx=18, pady=14)

        tk.Label(body, text=os.path.basename(crf_folder), font=(FONT, 9), bg=COLOR_CARD,
                 fg=COLOR_MUTED, anchor="w").pack(fill="x")

        flow = tk.Frame(body, bg=COLOR_CARD)
        flow.pack(fill="x", pady=(10, 0))
        tk.Label(flow, text=src_name, font=(FONT, 9, "bold"), bg="#f1f5f9", fg=COLOR_TEXT,
                 padx=14, pady=6, highlightthickness=1, highlightbackground=COLOR_BORDER).pack(side="left")
        tk.Label(flow, text="→", font=(FONT, 14), bg=COLOR_CARD, fg=COLOR_MUTED).pack(side="left", padx=10)
        for i, name in enumerate(others):
            make_chip(flow, name, target_var, name).pack(side="left", padx=(0 if i == 0 else 6, 0))

        make_check(body, "Include Backup folder", backup_var).pack(anchor="w", pady=(14, 0))

        info = tk.Label(body, justify="left", anchor="w", font=(FONT, 9), bg="#f1f5f9",
                        fg=COLOR_MUTED, padx=10, pady=8, wraplength=460)
        info.pack(fill="x", pady=(14, 0))

        def refresh(*_):
            target = target_var.get()
            dst = os.path.join(crf_folder, target)
            pairs = self._scripts_plan(src, dst, backup_var.get())
            new = sum(not os.path.exists(d) for _s, d in pairs)
            same = sum(os.path.isfile(d) and filecmp.cmp(s, d, shallow=False) for s, d in pairs)
            a, b = list_sql(src), list_sql(dst)
            a, b = ({n: p for n, p in d.items() if not self.is_held(n[:-4])} for d in (a, b))
            info.config(text=(
                "Copy: %d file(s) - %d new, %d will be overwritten, %d already identical\n"
                "Compare: %d common SQL file(s), %d only in %s, %d only in %s"
                % (len(pairs), new, len(pairs) - new - same, same,
                   len(set(a) & set(b)), len(set(a) - set(b)), src_name, len(set(b) - set(a)), target)
            ))

            held = [n[:-4] for n in list_sql(src) if self.is_held(n[:-4])]
            if held:
                info.config(text=info.cget("text") + "\nOn hold, skipped: %d\n%s" % (len(held), "\n".join(held)))

        target_var.trace_add("write", refresh)
        backup_var.trace_add("write", refresh)
        refresh()

        def do_copy():
            target = target_var.get()
            dst = os.path.join(crf_folder, target)
            pairs = self._scripts_plan(src, dst, backup_var.get())
            if not pairs:
                messagebox.showinfo("Copy Scripts", "No files to copy.", parent=win)
                return
            clashes = [d for s, d in pairs if os.path.isfile(d) and not filecmp.cmp(s, d, shallow=False)]
            if clashes and not messagebox.askyesno(
                "Overwrite Files",
                str(len(clashes)) + " file(s) in " + target + " differ and will be overwritten.\n\nContinue?",
                icon="warning", parent=win,
            ):
                return
            try:
                for s, d in pairs:
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(s, d)
            except OSError as ex:
                messagebox.showerror("Copy Failed", str(ex), parent=win)
                return
            win.destroy()
            messagebox.showinfo("Copied", str(len(pairs)) + " file(s) copied from " + src_name + " to " + target + ".")

        def do_compare():
            dst = os.path.join(crf_folder, target_var.get())
            if not os.path.isdir(dst):
                messagebox.showwarning("Compare Scripts", target_var.get() + " folder does not exist yet.", parent=win)
                return
            win.destroy()
            self.compare_script_folders(src, dst)

        def do_swap():
            dst = os.path.join(crf_folder, target_var.get())
            with_backup = backup_var.get()
            win.destroy()
            self.open_swap_dialog(src, dst, with_backup)

        btns = tk.Frame(body, bg=COLOR_CARD)
        btns.pack(fill="x", pady=(16, 0))
        make_button(btns, "Compare", do_compare, COLOR_PURPLE).pack(side="left")
        make_button(btns, "Swap…", do_swap, COLOR_ORANGE).pack(side="left", padx=(8, 0))
        make_button(btns, "Copy", do_copy, COLOR_GREEN, bold=True).pack(side="right")
        make_button(btns, "Cancel", win.destroy, "#64748b").pack(side="right", padx=(0, 8))
        win.bind("<Return>", lambda _e: do_copy())

        win.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 3
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        win.grab_set()
        win.focus_set()

    def open_order_dialog(self):
        output_dir = self.sit_folder_var.get().strip()
        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning(
                "Output Folder Required",
                "Select or find the exact CRF Scripts output folder first.",
            )
            return
        key = self._mute_crf_key()

        win = tk.Toplevel(self.root)
        win.title("Compare Files Order")
        win.geometry("520x460")
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        win.bind("<Escape>", lambda _e: win.destroy())

        tk.Label(
            win,
            text="One SP per line. SPs above the  ...  line go first, SPs below it go last.\n"
                 "All other SPs are sorted dynamically (New first, related SPs grouped).",
            font=(FONT, 10), bg=COLOR_BG, fg=COLOR_TEXT, anchor="w", justify="left",
        ).pack(fill="x", padx=14, pady=(14, 6))

        btns = tk.Frame(win, bg=COLOR_BG)
        btns.pack(side="bottom", fill="x", padx=14, pady=(0, 14))

        use_order_var = tk.BooleanVar(value=not self.sps_order_off.get(key))
        opt = tk.Frame(win, bg=COLOR_CARD, highlightthickness=1, highlightbackground=COLOR_BORDER)
        opt.pack(side="bottom", fill="x", padx=14, pady=(0, 8))
        make_check(opt, "Use this custom order for this CRF (off = dynamic sorting)",
                   use_order_var, bold=False).pack(anchor="w", padx=10, pady=8)

        box = make_code_box(win, wrap=tk.NONE, undo=True)
        box.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        top, bottom = split_sp_order(self.sp_order.get(key))
        box.insert("1.0", "\n".join(top + ["..."] + bottom))
        bind_select_all(box)
        box.focus_set()

        def save():
            top, bottom, past_sep = [], [], False
            for line in box.get("1.0", "end-1c").splitlines():
                s = line.strip()
                if s and re.fullmatch(r"(\.+|…)", s):    # separator line
                    past_sep = True
                    continue
                name = clean_sp_name(s)
                if name:
                    (bottom if past_sep else top).append(name)
            if top or bottom:
                self.sp_order[key] = {"top": top, "bottom": bottom}
            else:
                self.sp_order.pop(key, None)   # empty = default order
            if use_order_var.get():
                self.sps_order_off.pop(key, None)
            else:
                self.sps_order_off[key] = True    
            self.save_settings()
            win.destroy()

        make_button(btns, "Save", save, COLOR_GREEN, bold=True).pack(side="right")
        make_button(btns, "Cancel", win.destroy, "#64748b").pack(side="right", padx=(0, 8))
        win.grab_set()

    def ordered_sp_names(self, rank):
        """Dynamic order, with the CRF's custom (⇅) SPs pinned first / last."""
        crf_key = self._mute_crf_key()
        if self.sps_order_off.get(crf_key):
            top, bottom = [], []                      # custom order switched off: fully dynamic
        else:
            top, bottom = split_sp_order(self.sp_order.get(crf_key))
        top_idx = {n.lower(): i for i, n in enumerate(top)}
        bottom_idx = {n.lower(): i for i, n in enumerate(bottom)}

        def key(name):
            low = name.lower()
            if low in top_idx:
                return (0, top_idx[low])
            if low in bottom_idx:
                return (2, bottom_idx[low])
            return (1, 0)

        return sorted(sort_sp_names(rank), key=key)   # stable: the rest keep the dynamic order

    def open_compare_files(self):
        output_dir = self.sit_folder_var.get().strip()
        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning(
                "Output Folder Required",
                "Select or find the exact CRF Scripts output folder first.",
            )
            return

        backup_dir = os.path.join(output_dir, "Backup")
        items = []
        for name in sorted(os.listdir(output_dir), key=str.lower):
            low = name.lower()
            if not low.endswith(".sql") or low.endswith("_old.sql"):
                continue
            new_path = os.path.join(output_dir, name)
            if self.is_held(name[:-4]):
                continue
            if not os.path.isfile(new_path):
                continue
            backup_path = os.path.join(backup_dir, name)
            try:
                if os.path.isfile(backup_path):
                    old_text, label = read_sql(backup_path), name[:-4]
                else:
                    old_text, label = "", name[:-4] + "  [New]"   # no backup -> new SP
                items.append((label, old_text, read_sql(new_path)))
            except Exception as ex:
                messagebox.showerror("Read Failed", name + ": " + str(ex))
                return

        # # Modified SPs first, new SPs below; alphabetical within each group
        # items.sort(key=lambda item: (item[0].endswith("  [New]"), item[0].lower()))
        
        # # Pinned SPs (⇅ dialog) first/last; the middle is sorted dynamically:
        # # New SPs, then families containing a New SP, then other families, standalone SPs last
        # crf_key = self._mute_crf_key()
        # if self.sps_order_off.get(crf_key):
        #     top, bottom = [], []                      # custom order switched off: fully dynamic
        # else:
        #     top, bottom = split_sp_order(self.sp_order.get(crf_key))
        # top_idx = {n.lower(): i for i, n in enumerate(top)}
        # bottom_idx = {n.lower(): i for i, n in enumerate(bottom)}

        rank = {}                                   # 0 = New, 1 = Modified, 2 = Unchanged
        for label, old, new in items:
            base = label.replace("  [New]", "")
            if label.endswith("  [New]"):
                rank[base] = 0
            elif normalize_sql(old) == normalize_sql(new):
                rank[base] = 2
            else:
                rank[base] = 1
                
        order = {n.lower(): i for i, n in enumerate(self.ordered_sp_names(rank))}
        items.sort(key=lambda item: order[item[0].replace("  [New]", "").lower()])

        if not items:
            messagebox.showinfo(
                "Compare Files",
                "No SQL files found in the " + self.script_folder_var.get() + " folder.",
            )
            return

        current = clean_sp_name(self.sp_name_var.get()).lower()
        start = next(
            (i for i, item in enumerate(items)
             if item[0].replace("  [New]", "").lower() == current),
            0,
        )
        CompareWindow(self, items, start)    

    def _build_ui(self):
        # ---------- Top card: CRF & SP details ----------
        card = make_card(self.root, "CRF & Stored Procedure")
        card.pack(fill="x", padx=14, pady=(14, 8))

        top = tk.Frame(card, bg=COLOR_CARD)
        top.pack(fill="x", padx=18, pady=14)
        top.columnconfigure(1, weight=1)
        top.columnconfigure(2, minsize=170)  # keeps the right-hand buttons the same width

        make_field_label(top, "CRF Number").grid(row=0, column=0, sticky="w", padx=(0, 14), pady=5)
        self.crf_combo = ttk.Combobox(top, textvariable=self.crf_var, font=LABEL_FONT,
                                      values=self.crf_numbers)
        crf_entry = self.crf_combo
        crf_entry.grid(row=0, column=1, sticky="ew", pady=5, ipady=5)
        crf_entry.bind("<Return>", lambda _event: self.resolve_sit_folder())
        crf_entry.bind("<<ComboboxSelected>>", lambda _event: self.resolve_sit_folder())
        make_button(top, "Find CRF Scripts Folder", self.resolve_sit_folder, COLOR_TEAL, pady=6).grid(
            row=0, column=2, sticky="ew", padx=(10, 0), pady=5
        )

        make_field_label(top, "CRF Root").grid(row=1, column=0, sticky="w", padx=(0, 14), pady=5)
        make_entry(top, textvariable=self.crf_root_var).grid(row=1, column=1, sticky="ew", pady=5, ipady=5)
        make_button(top, "Browse", self.browse_crf_root, COLOR_ACCENT, pady=6).grid(
            row=1, column=2, sticky="ew", padx=(10, 0), pady=5
        )

        make_field_label(top, "Output Scripts Folder").grid(row=2, column=0, sticky="w", padx=(0, 14), pady=5)
        make_entry(top, textvariable=self.sit_folder_var).grid(row=2, column=1, sticky="ew", pady=5, ipady=5)
        make_button(top, "Browse", self.browse_sit_folder, COLOR_ACCENT, pady=6).grid(
            row=2, column=2, sticky="ew", padx=(10, 0), pady=5
        )

        make_field_label(top, "SP Name").grid(row=3, column=0, sticky="w", padx=(0, 14), pady=5)
        self.sp_combo = ttk.Combobox(top, textvariable=self.sp_name_var, font=LABEL_FONT, values=self.recent_sps)
        sp_entry = self.sp_combo
        sp_entry.grid(row=3, column=1, sticky="ew", pady=5, ipady=5)
        sp_entry.bind("<Return>", lambda _event: self.open_sp_files())
        sp_entry.bind("<<ComboboxSelected>>", lambda _event: self.open_sp_files())
        
        make_button(top, "Open SP Files", self.open_sp_files, COLOR_TEAL, bold=True, pady=6).grid(
            row=3, column=2, sticky="ew", padx=(10, 0), pady=5
        )
        make_button(top, "Other Versions", self.open_other_versions, COLOR_PURPLE, pady=4).grid(
            row=4, column=2, sticky="ew", padx=(10, 0), pady=(10, 2)
        )

        make_check(
            top,
            "New SP (do not create Backup folder/file)",
            self.is_new_var,
            command=self.on_new_toggle,
        ).grid(row=4, column=1, sticky="w", pady=(10, 2))

        # Shown only when an existing single-file SP was opened (is_new).
        # If checked: on Generate use the SP name from the Modified tab script
        # and rename the on-disk file (remove old filename, write under new name).
        self.rename_cb = make_check(
            top,
            "Rename file to match SP name in Modified tab (replace old file)",
            self.rename_from_script_var,
            fg="#9a3412",
        )
        self.rename_cb.grid(row=5, column=1, sticky="w", pady=(0, 0))
        self.rename_cb.grid_remove()  # hidden until an existing New SP is loaded
        self.hold_lbl = tk.Label(top, text="ON HOLD", font=(FONT, 9, "bold"),
                                 bg="#fef3c7", fg="#9a3412", padx=8, pady=2)
        self.hold_lbl.grid(row=4, column=0, sticky="w", pady=(10, 2))
        for var in (self.sp_name_var, self.sit_folder_var):
            var.trace_add("write", lambda *_: self.update_hold_label())
        self.update_hold_label()

        # make_field_label(top, "Scripts Folder").grid(row=6, column=0, sticky="w", padx=(0, 14), pady=(8, 0))
        # folder_row = tk.Frame(top, bg=COLOR_CARD)
        # folder_row.grid(row=6, column=1, sticky="w", pady=(8, 0))
        
        # #Scripts Folders - Radio Buttons
        # for name in SCRIPT_FOLDERS:
        #     ttk.Radiobutton(
        #         folder_row, text=name, variable=self.script_folder_var, value=name,
        #         command=self.on_script_folder_change, style="Card.TRadiobutton",
        #     ).pack(side="left", padx=(0, 14))

        # ---------- Scripts Folder (segmented control) ----------
        make_field_label(top, "Scripts Folder").grid(row=6, column=0, sticky="w", padx=(0, 14), pady=(8, 0))

        folder_row = tk.Frame(top, bg=COLOR_CARD)
        folder_row.grid(row=6, column=1, sticky="w", pady=(8, 0))

        for i, name in enumerate(SCRIPT_FOLDERS):
            make_chip(folder_row, name, self.script_folder_var, name, self.on_script_folder_change).pack(side="left", padx=(0 if i == 0 else 6, 0))

        make_button(folder_row, "Copy To…", self.copy_scripts_to, COLOR_PURPLE, pady=4, padx=10, font_size=9).pack(side="left", padx=(14, 0))

        note = (
            "Enter the SP name and click Open SP Files: the modified script is read from the selected Scripts Folder (Dev/SIT/QA/Staging) and "
            "the previous version from the selected Scripts Folder (Dev/SIT/QA/Staging)\\Backup (if it exists; otherwise it is treated as a new SP). "
            "To create files, paste the scripts in the tabs; the name is detected from CREATE/ALTER PROCEDURE "
            "when SP Name is empty. When a single-file (New) SP is opened, the rename checkbox appears — "
            "check it to take the procedure name from the Modified tab and rename the file on disk."
        )
        note_label = tk.Label(
            top,
            text=note,
            wraplength=900,
            justify="left",
            font=(FONT, 9),
            bg="#f1f5f9",
            fg=COLOR_MUTED,
            padx=10,
            pady=8,
            anchor="w",
        )
        note_label.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        top.bind("<Configure>", lambda e: note_label.config(wraplength=max(300, e.width - 30)))

        # ---------- Bottom action bar (packed first so it is never pushed off-screen) ----------
        bottom = tk.Frame(self.root, bg=COLOR_BG)
        bottom.pack(side="bottom", fill="x", padx=14, pady=(0, 14))

        # make_button(bottom, "Verify SQL Files", self.verify_files, COLOR_PURPLE).pack(side="left")
        # make_button(bottom, "Open Folder", self.open_output_folder, COLOR_TEAL).pack(side="left", padx=(8, 0))
        # make_button(bottom, "Clear", self.clear_inputs, COLOR_ORANGE).pack(side="left", padx=(8, 0))
        # make_button(bottom, "Delete SP", self.delete_sp_files, "#dc2626").pack(side="left", padx=(8, 0))
        # make_button(bottom, "Generate URLs", self.open_url_generator, COLOR_ACCENT).pack(side="left", padx=(8, 0))
        # make_button(bottom, "Compare Files", self.open_compare_files, COLOR_PURPLE).pack(side="left", padx=(8, 0))
        # self.generate_button = make_button(
        #     bottom, "Generate SQL Files", self.generate, COLOR_GREEN,
        #     font_size=12, bold=True, pady=10, padx=24
        # )
        # self.generate_button.pack(side="right")

        # File actions
        file_actions = tk.Frame(bottom, bg=COLOR_BG)
        file_actions.pack(side="left")

        make_button(file_actions, "Verify SQL Files", self.verify_files, COLOR_PURPLE).pack(side="left")
        make_button(file_actions, "Open Folder", self.open_output_folder, COLOR_TEAL).pack(side="left", padx=(8, 0))
        make_button(file_actions, "Generate URLs", self.open_url_generator, COLOR_ACCENT).pack(side="left", padx=(8, 0))
        make_button(file_actions, "Compare Files", self.open_compare_files, COLOR_PURPLE).pack(side="left", padx=(8, 0))
        order_btn = make_button(file_actions, "⇅", self.open_order_dialog, COLOR_PURPLE, padx=10)
        order_btn.pack(side="left", padx=(4, 0))
        add_tooltip(order_btn, "Set SP order for Compare Files")

        # Separator between file actions and cleanup actions
        tk.Frame(bottom, bg=COLOR_BORDER, width=5).pack(side="left", fill="y", padx=14, pady=5)

        # Cleanup actions
        cleanup_actions = tk.Frame(bottom, bg=COLOR_BG)
        cleanup_actions.pack(side="left")

        make_button(cleanup_actions, "Clear", self.clear_inputs, COLOR_ORANGE).pack(side="left")
        make_button(cleanup_actions, "Delete SP", self.delete_sp_files, "#dc2626").pack(side="left", padx=(8, 0))

        # Main action, kept at the far right
        self.generate_button = make_button(
            bottom,"Generate SQL Files",self.generate,COLOR_GREEN,
            font_size=11,bold=True,pady=8.5,padx=20,
        )
        self.generate_button.pack(side="right")

        # Separator between cleanup actions and the main action
        tk.Frame(bottom, bg=COLOR_BORDER, width=1).pack(
            side="right", fill="y", padx=14, pady=5
        )

        # ---------- Notebook: Modified / Backup / Diff ----------
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        modified_frame = tk.Frame(self.notebook, bg=COLOR_CARD)
        backup_frame = tk.Frame(self.notebook, bg=COLOR_CARD)
        diff_frame = tk.Frame(self.notebook, bg=COLOR_CARD)

        self.notebook.add(modified_frame, text="Modified SP")
        self.notebook.add(backup_frame, text="Backup SP")
        self.notebook.add(diff_frame, text="Diff")

        self.modified_text = make_code_box(modified_frame, wrap=tk.NONE, undo=True)
        self.modified_text.pack(fill="both", expand=True, padx=10, pady=10)

        self.backup_text = make_code_box(backup_frame, wrap=tk.NONE, undo=True)
        self.backup_text.pack(fill="both", expand=True, padx=10, pady=10)

        # ---- Diff tab: side-by-side (Backup | Modified) ----
        diff_toolbar = tk.Frame(diff_frame, bg=COLOR_CARD)
        diff_toolbar.pack(fill="x", padx=10, pady=(10, 0))

        # View mode: All / Only Diffs / Context
        self._diff_mode = tk.StringVar(value="all")
        self._diff_context = tk.BooleanVar(value=False)
        self._diff_ignore_case = tk.BooleanVar(value=False)
        self._diff_ignore_ws = tk.BooleanVar(value=False)
        self._ctx_before = tk.IntVar(value=5)
        self._ctx_after = tk.IntVar(value=5)
        self._ctx_cmt_before = tk.IntVar(value=2)
        self._ctx_cmt_after = tk.IntVar(value=2)
        mode_row = tk.Frame(diff_toolbar, bg=COLOR_CARD)
        mode_row.pack(side="left")

        bind_select_all(self.modified_text)
        bind_select_all(self.backup_text)
        bind_clean_copy(self.modified_text)      # clean copy 
        bind_clean_copy(self.backup_text)        # clean copy

        self.backup_text.bind("<<Paste>>", lambda _e: self.root.after_idle(self.on_backup_paste))

        for text, mode in (("All", "all"), ("Diffs", "diffs")):
            make_chip(mode_row, text, self._diff_mode, mode, self._apply_diff_view).pack(side="left", padx=(0, 6))
        make_chip(mode_row, "+ Context", self._diff_context, command=self._on_context_toggle).pack(side="left", padx=(0, 8))
        make_chip(mode_row, "Ignore Case", self._diff_ignore_case).pack(side="left", padx=(0, 6))
        make_chip(mode_row, "Ignore Blanks", self._diff_ignore_ws).pack(side="left", padx=(0, 8))

        make_button(
            diff_toolbar, "Prev Change", self.diff_prev_change,
            COLOR_TEAL, pady=3, padx=10, font_size=9,
        ).pack(side="left", padx=(0, 4))
        make_button(
            diff_toolbar, "Next Change", self.diff_next_change,
            COLOR_TEAL, pady=3, padx=10, font_size=9,
        ).pack(side="left", padx=(0, 8))

        make_button(
            diff_toolbar, "Refresh Diff", self.refresh_diff,
            COLOR_ACCENT, pady=3, padx=10, font_size=9,
        ).pack(side="left", padx=(0, 4))
        fs_btn = make_button(
            diff_toolbar, "⛶", self.open_fullscreen_diff,
            COLOR_PURPLE, pady=1, padx=8, font_size=12,
        )
        fs_btn.pack(side="left")
        add_tooltip(fs_btn, "Full screen compare of this SP")
        make_button(
            diff_toolbar, "Open in Beyond Compare", self.open_diff_in_bc,
            COLOR_ACCENT, pady=3, padx=10, font_size=9,
        ).pack(side="left", padx=(4, 0))

        tk.Label(
            diff_toolbar,
            text="  Red = removed   Yellow = changed   Green = added",
            font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_MUTED,
        ).pack(side="left", padx=(8, 0))

        ctx_bar = tk.Frame(diff_frame, bg=COLOR_CARD)
        ctx_bar.pack(fill="x", padx=10, pady=(6, 0))

        def _ctx_title(text, padx):
            tk.Label(ctx_bar, text=text, font=(FONT, 9, "bold"), bg=COLOR_CARD, fg=COLOR_TEXT).pack(
                side="left", padx=padx
            )

        def _spin(label, var):
            tk.Label(ctx_bar, text=label, font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_TEXT).pack(
                side="left", padx=(0, 4)
            )
            make_spin(ctx_bar, var, self._apply_diff_view).pack(side="left", padx=(0, 12))

        _ctx_title("Context lines:", (0, 8))
        _spin("Before", self._ctx_before)
        _spin("After", self._ctx_after)
        _ctx_title("Comment-only changes:", (8, 8))
        _spin("Before", self._ctx_cmt_before)
        _spin("After", self._ctx_cmt_after)

        # Full aligned diff rows (before filtering by All/Diffs/Context)
        self._diff_full_left = []
        self._diff_full_right = []
        self._diff_change_rows = []   # row indices in the FULL lists that are changes
        self._diff_nav_index = -1     # index into _diff_change_rows for Next/Prev
        self._diff_display_to_full = []  # maps visible row -> full row index

        # ---- Side-by-side panes ----
        diff_panes = tk.Frame(diff_frame, bg=COLOR_CARD)
        diff_panes.pack(fill="both", expand=True, padx=10, pady=10)
        diff_panes.columnconfigure(0, weight=1)
        diff_panes.columnconfigure(1, weight=1)
        diff_panes.rowconfigure(1, weight=1)

        make_field_label(diff_panes, "Backup (old)", size=10).grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        make_field_label(diff_panes, "Modified (new)", size=10).grid(
            row=0, column=1, sticky="w", padx=(8, 0), pady=(0, 4)
        )

        self.diff_left = make_code_box(diff_panes, wrap=tk.NONE, undo=False)
        self.diff_left.grid(row=1, column=0, sticky="nsew", padx=(0, 4))
        self.diff_right = make_code_box(diff_panes, wrap=tk.NONE, undo=False)
        self.diff_right.grid(row=1, column=1, sticky="nsew", padx=(4, 0))

        # Shared horizontal scrollbar: both panes scroll sideways together
        self._xsyncing = False
        self.diff_hbar = ttk.Scrollbar(diff_panes, orient="horizontal", command=self._diff_xview)
        self.diff_hbar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.diff_left.configure(xscrollcommand=self._on_diff_xscroll)
        self.diff_right.configure(xscrollcommand=self._on_diff_xscroll)
        bind_horizontal_wheel(
            (self.diff_left, self.diff_right),
            lambda n: self._diff_xview("scroll", n, "units"),
        )

        # Read-only feel for diff panes
        for w in (self.diff_left, self.diff_right):
            w.configure(state="disabled")
            bind_clean_copy(w)                   # clean copy

        self._configure_diff_tags()
        self._bind_diff_scroll_sync()
        self.diff_search = DiffSearch(diff_frame, self.diff_left, self.diff_right)
        self.diff_search.pack(fill="x", padx=10, pady=(6, 0), before=diff_panes)
        self.root.bind("<Control-f>", lambda _e: self.diff_search.focus_entry()
                if self.notebook.index("current") == 2 else None)
        for w in (self.diff_left, self.diff_right):
            w.bind("<Control-f>", lambda _e: self.diff_search.focus_entry())
            # self.root.bind("<F3>", lambda _e: self.diff_search.step(1)
            #     if self.notebook.index("current") == 2 else None)
            # self.root.bind("<Shift-F3>", lambda _e: self.diff_search.step(-1)
            #     if self.notebook.index("current") == 2 else None)
        for var in (self._diff_ignore_case, self._diff_ignore_ws):
            var.trace_add("write", lambda *_: self.refresh_diff())


    def browse_crf_root(self):
        folder = filedialog.askdirectory(
            title="Select CRF root folder",
            initialdir=self.crf_root_var.get() if os.path.isdir(self.crf_root_var.get()) else None,
        )
        if folder:
            self.crf_root_var.set(folder)

    def browse_sit_folder(self):
        folder = filedialog.askdirectory(title="Select CRF Scripts output folder")
        if folder:
            self.sit_folder_var.set(folder)
            if os.path.basename(folder) in SCRIPT_FOLDERS:
                self.script_folder_var.set(os.path.basename(folder))

    def on_script_folder_change(self):
        # Keep the pasted/opened scripts (so SIT content can be re-targeted to QA),
        # but forget the opened file path so a rename can never delete a file in the other folder.
        self._opened_sp_path = None
        self.rename_from_script_var.set(False)
        self.rename_cb.grid_remove()
        self.set_update_mode(False)
        self.save_settings()
        if self.crf_var.get().strip():
            self.resolve_sit_folder()
            current = os.path.basename(self.sit_folder_var.get().rstrip("\\/"))
            if current in SCRIPT_FOLDERS:
                self.script_folder_var.set(current)
        else:
            current = os.path.basename(self.sit_folder_var.get().rstrip("\\/"))
            if current in SCRIPT_FOLDERS:
                self.script_folder_var.set(current)

    def offer_remove_crf(self, crf, message):
        """CRF folder not found: offer to drop it from the recent CRF list."""
        remaining = [c for c in self.crf_numbers if c.lower() != crf.lower()]
        # not in the list (typo), or CRF root itself is unavailable: just report it
        if len(remaining) == len(self.crf_numbers) or not os.path.isdir(self.crf_root_var.get().strip()):
            messagebox.showerror("CRF Folder Not Found", message)
            return
        if not messagebox.askyesno(
            "CRF Folder Not Found",
            message + "\n\nRemove " + crf + " from the recent CRF list?",
            icon="warning",
        ):
            return
        self.crf_numbers = remaining
        self.crf_combo["values"] = remaining
        self.crf_var.set("")
        if not os.path.isdir(self.sit_folder_var.get().strip()):
            self.sit_folder_var.set("")
        self.save_settings()
        
    def resolve_sit_folder(self):
        crf = self.crf_var.get().strip()
        if not crf:
            messagebox.showwarning("CRF Required", "Enter a CRF number first.")
            return

        try:
            crf_folder = find_crf_folder(self.crf_root_var.get().strip(), crf)
        except FileNotFoundError as ex:
            self.offer_remove_crf(crf, str(ex))
            return
        except Exception as ex:
            messagebox.showerror("CRF Folder Not Found", str(ex))
            return

        self.remember_crf_number(crf)

        current = self.sit_folder_var.get().strip()
        parent = os.path.dirname(current)
        if os.path.basename(current) in SCRIPT_FOLDERS and \
                os.path.normcase(parent).startswith(os.path.normcase(crf_folder) + os.sep):
            crf_folder = parent

        target = os.path.join(crf_folder, self.script_folder_var.get())
        if not os.path.isdir(target):
            if not messagebox.askyesno(
                "Create Folder",
                self.script_folder_var.get() + " does not exist under:\n\n" + crf_folder
                + "\n\nCreate it?",
            ):
                return
            try:
                os.makedirs(target)
            except OSError as ex:
                messagebox.showerror("Create Failed", str(ex))
                return
        self.sit_folder_var.set(target)

    def on_new_toggle(self):
        if self.is_new_var.get():
            self.backup_text.delete("1.0", tk.END)
            # Keep rename checkbox visible only if we previously opened an existing file
            if self._opened_sp_path:
                self.rename_cb.grid()
            else:
                self.rename_cb.grid_remove()
                self.rename_from_script_var.set(False)
        else:
            self.rename_cb.grid_remove()
            self.rename_from_script_var.set(False)

    def on_backup_paste(self):
        """Pasting a backup means the SP is not new: untick New SP and tell the user."""
        if not self.is_new_var.get() or not self.backup_text.get("1.0", "end-1c").strip():
            return
        self.is_new_var.set(False)
        self.on_new_toggle()   # hides the rename checkbox
        self.refresh_diff()
        messagebox.showinfo(
            "New SP Unchecked",
            "Backup content was pasted, so \"New SP\" has been unchecked.\n\n"
            "Click Update SQL Files to save the Backup file.",
        )

    def set_update_mode(self, update):
        """'Update SQL Files' while editing existing files, 'Generate SQL Files' otherwise."""
        self.generate_button.config(text="Update SQL Files" if update else "Generate SQL Files")

    def _set_text(self, widget, content):
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)

    def switch_to_crf_folder(self, crf_folder, script_folder):
        """Point CRF Number, Scripts Folder and Output Scripts Folder at an existing location."""
        # name = os.path.basename(crf_folder)
        root = self.crf_root_var.get().strip()
        name = os.path.relpath(crf_folder, root).split(os.sep)[0]
        m = re.match(r"[A-Za-z]+-\d+", name)
        crf = m.group(0) if m else name
        try:    # use the short CRF number only if it resolves to this same folder
            same = os.path.normcase(find_crf_folder(self.crf_root_var.get().strip(), crf)) \
                == os.path.normcase(os.path.join(root, name))
        except Exception:
            same = False
        if not same:
            crf = name
        self.crf_var.set(crf)
        self.remember_crf_number(crf)
        self.script_folder_var.set(script_folder)
        self.sit_folder_var.set(os.path.join(crf_folder, script_folder))
        self.save_settings()

    def choose_sp_location(self, message, hits):
        """Modal list of (crf_folder, script_folder); returns the chosen pair, or None for Stay Here."""
        win = tk.Toplevel(self.root)
        win.title("SP Found in Another Location")
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        win.minsize(520, 300)

        tk.Label(win, text=message, font=(FONT, 10), bg=COLOR_BG, fg=COLOR_TEXT,
                 justify="left", wraplength=580, anchor="w").pack(fill="x", padx=14, pady=(14, 6))

        table = tk.Frame(win, bg=COLOR_BG)
        table.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        tree = ttk.Treeview(table, columns=("crf", "folder"), show="headings",
                            selectmode="browse", height=min(len(hits), 8))
        tree.heading("crf", text="CRF Folder", anchor="w")
        tree.heading("folder", text="Scripts Folder", anchor="w")
        tree.column("crf", width=380, anchor="w")
        tree.column("folder", width=130, anchor="w", stretch=False)
        tree.pack(fill="both", expand=True)
        for i, (crf_folder, script_folder) in enumerate(hits):
            # tree.insert("", "end", iid=str(i), values=(os.path.basename(crf_folder), script_folder))
            tree.insert("", "end", iid=str(i), values=(os.path.relpath(crf_folder, self.crf_root_var.get().strip()), script_folder))
        tree.selection_set("0")
        tree.focus("0")

        chosen = [None]

        def accept(_e=None):
            sel = tree.selection()
            if sel:
                chosen[0] = hits[int(sel[0])]
            win.destroy()

        tree.bind("<Double-1>", lambda e: accept() if tree.identify_row(e.y) else None)
        tree.bind("<Return>", accept)
        win.bind("<Escape>", lambda _e: win.destroy())

        btns = tk.Frame(win, bg=COLOR_BG)
        btns.pack(fill="x", padx=14, pady=(0, 14))
        make_button(btns, "Switch & Open", accept, COLOR_GREEN, bold=True).pack(side="right")
        make_button(btns, "Stay Here", win.destroy, COLOR_ACCENT).pack(side="right", padx=(0, 8))

        w, h = 640, 360
        x = (win.winfo_screenwidth() - w) // 2
        y = (win.winfo_screenheight() - h) // 2
        win.geometry("{}x{}+{}+{}".format(w, h, x, y))
        tree.focus_set()
        win.grab_set()
        self.root.wait_window(win)
        return chosen[0]

    def open_other_versions(self):
        """List this SP in other folders and switch to the chosen one."""
        sp_name = clean_sp_name(self.sp_name_var.get())
        if not sp_name:
            messagebox.showwarning("SP Name Required", "Enter the stored procedure name.")
            return

        def norm(path):
            return os.path.normcase(os.path.normpath(path))

        current = norm(self.sit_folder_var.get().strip())
        hits = [(c, s) for c, s in find_sp_elsewhere(self.crf_root_var.get().strip(), sp_name)
                if norm(os.path.join(c, s)) != current]
        if not hits:
            messagebox.showinfo("Other Versions", "No other version of " + sp_name + " was found.")
            return

        pick = self.choose_sp_location(
            "Other versions of " + sp_name + " (newest file first).\n\n"
            "Select one and click Switch & Open, or click Stay Here.", hits)
        if pick and self.confirm_discard():
            self.mark_clean()       # already confirmed, so don't ask twice
            self.switch_to_crf_folder(*pick)
            self.open_sp_files()

    def open_sp_files(self):
        output_dir = self.sit_folder_var.get().strip()
        # if not output_dir or not os.path.isdir(output_dir):
        #     messagebox.showwarning(
        #         "Output Folder Required",
        #         "Enter a CRF number and click Find CRF Scripts Folder first.",
        #     )
        #     return
        has_folder = os.path.isdir(output_dir)

        sp_name = clean_sp_name(self.sp_name_var.get())
        if not sp_name:
            messagebox.showwarning("SP Name Required", "Enter the stored procedure name.")
            return
        
        if not self.confirm_discard():
            if self._opened_sp_path:   # put the name back so it matches the tabs
                name = os.path.splitext(os.path.basename(self._opened_sp_path))[0]
                self.sp_name_var.set(re.sub(r"_modified$", "", name, flags=re.I))
            return
        
        self.sp_name_var.set(sp_name)

        # modified_path = os.path.join(output_dir, sp_name + ".sql")
        modified_path = sp_file(output_dir, sp_name)
        backup_path = os.path.join(output_dir, "Backup", sp_name + ".sql")

        self.modified_text.delete("1.0", tk.END)
        self.backup_text.delete("1.0", tk.END)
        self.mark_clean()
        self.set_update_mode(False)
        self._opened_sp_path = None
        self.rename_from_script_var.set(False)
        self.rename_cb.grid_remove()

        if not has_folder or not os.path.isfile(modified_path):
            where = output_dir if has_folder else "(Output Scripts Folder is blank or missing)"
            hits = find_sp_elsewhere(self.crf_root_var.get().strip(), sp_name)
            if hits:
                pick = self.choose_sp_location(
                    "No file found for " + sp_name + " in:\n\n" + where
                    + "\n\nIt exists in the location(s) below. Select one and click Switch & Open, "
                    "or click Stay Here.",
                    hits,
                )
                if pick:
                    self.switch_to_crf_folder(*pick)
                    self.open_sp_files()
                return
            messagebox.showwarning(
                "SP Not Found",
                "No file found for " + sp_name + " in:\n\n" + where
                + ("\n\nPaste the scripts in the tabs and click Generate SQL Files to create it."
                   if has_folder else "\n\nIt was not found in any CRF folder either."),
            )
            return
    
        try:
            self._set_text(self.modified_text, read_sql(modified_path))
            self.set_update_mode(True)
            self._opened_sp_path = modified_path
            if os.path.isfile(backup_path):
                self._set_text(self.backup_text, read_sql(backup_path))
                self.is_new_var.set(False)
                self.notebook.select(0)
                self.refresh_diff()
                if not self.is_new_var.get() and self.backup_text.get("1.0", "end-1c").strip():
                    # optional: jump to Diff only when something actually changed
                    old_l = self.backup_text.get("1.0", "end-1c").splitlines()
                    new_l = self.modified_text.get("1.0", "end-1c").splitlines()
                    if old_l != new_l:
                        self.notebook.select(2)  # Diff tab index
                self.rename_cb.grid_remove()
                self.rename_from_script_var.set(False)
            else:
                # No backup file -> single file, treated as a new SP.
                self.is_new_var.set(True)
                self.rename_cb.grid()  # show the rename option
                self.refresh_diff()
        
            self.mark_clean()
            self.remember_sp(sp_name)

        except Exception as ex:
            messagebox.showerror("Read Failed", str(ex))

    def clear_inputs(self, notify=True):
        # if not messagebox.askyesno("Clear", "Clear both SQL tabs and the SP name?"):
        #     return
        if notify and not self.confirm_discard():
            return
        self._diff_full_left = []
        self._diff_full_right = []
        self._diff_change_rows = []
        self._diff_nav_index = -1
        self._diff_display_to_full = []
        self._diff_mode.set("all")
        self._diff_context.set(False)
        self._set_diff_text(self.diff_left, [])
        self._set_diff_text(self.diff_right, [])
        self.diff_search.refresh(jump=False)
        self.modified_text.delete("1.0", tk.END)
        self.backup_text.delete("1.0", tk.END)
        self.sp_name_var.set("")
        self.is_new_var.set(False)
        self.rename_from_script_var.set(False)
        self.rename_cb.grid_remove()
        self._opened_sp_path = None
        self.set_update_mode(False)
        self.notebook.select(0)
        self.mark_clean()
        if notify:
            messagebox.showinfo(
                "Clear",
                "The form has been cleared to Generate SQL Files mode."
            )

    def delete_sp_files(self):
        """Delete the SIT Scripts file and its Backup file (whichever exist) for the SP Name."""
        output_dir = self.sit_folder_var.get().strip()
        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning(
                "Output Folder Required",
                "Select or find the exact CRF Scripts output folder first.",
            )
            return

        sp_name = clean_sp_name(self.sp_name_var.get())
        if not sp_name:
            messagebox.showwarning("SP Name Required", "Enter the stored procedure name.")
            return

        targets = [
            path for path in (
                # os.path.join(output_dir, sp_name + ".sql"),
                sp_file(output_dir, sp_name),
                os.path.join(output_dir, "Backup", sp_name + ".sql"),
            ) if os.path.isfile(path)
        ]
        if not targets:
            messagebox.showinfo("Nothing to Delete", "No files found for " + sp_name + ".")
            return

        if not messagebox.askyesno(
            "Delete SP Files",
            "Permanently delete these file(s)?\n\n" + "\n".join(targets)
            + "\n\nThis cannot be undone.",
            icon="warning",
        ):
            return

        try:
            for path in targets:
                os.remove(path)
        except OSError as ex:
            messagebox.showerror("Delete Failed", str(ex))
            return

        self.clear_inputs(notify=False)
        messagebox.showinfo("Deleted", "Deleted:\n\n" + "\n".join(targets))

    def show_list_dialog(self, title, summary, rows, notes=None, notes_title="Warnings", counts=None, badge=None, note=""):
        """rows: list of (sp_name, status) tuples."""
        win = tk.Toplevel(self.root)
        win.title(title)
        win.minsize(420, 300)
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        win.bind("<Escape>", lambda _e: win.destroy())

        # tk.Label(
        #     win, text=summary, font=(FONT, 10), bg=COLOR_BG, fg=COLOR_TEXT,
        #     justify="left", wraplength=520, anchor="w",
        # ).pack(fill="x", padx=14, pady=(14, 6))
        # card = make_summary_card(win, "SQL Files Summary", summary, badge)
        # card.show(counts or [])
        # card.pack(fill="x", padx=14, pady=(14, 8))

        card = make_ratio_strip(win, footer=summary, badge=badge, note=note)
        card.show(counts or [])
        card.pack_configure(padx=14, pady=(14, 8))
        
        if notes:
            nbox = make_code_box(win, height=6, wrap=tk.WORD)
            nbox.pack(fill="x", padx=14, pady=(0, 6))
            nbox.insert("1.0", notes_title + ":\n" + "\n".join(notes))
            if notes_title == "Problems":
                nbox.tag_configure("error", foreground="#dc2626")
                nbox.tag_configure("warn", foreground="#c2410c")
                nbox.tag_add("error", "1.0", "end")
                warn_at = nbox.search("Warnings:", "1.0", stopindex="end")
                if warn_at:
                    nbox.tag_remove("error", warn_at, "end")
                    nbox.tag_add("warn", warn_at, "end")
            else:
                nbox.tag_configure("warn", foreground="#c2410c")
                nbox.tag_add("warn", "1.0", "end")
            nbox.configure(state="disabled")

        style = ttk.Style()
        style.configure(
            "SP.Treeview", font=(FONT, 10), rowheight=24,
            background="#fafbfc", fieldbackground="#fafbfc", foreground=COLOR_TEXT,
        )
        style.configure("SP.Treeview.Heading", font=(FONT, 10, "bold"))

        table = tk.Frame(win, bg=COLOR_BG)
        table.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        tree = ttk.Treeview(
            table, columns=("name", "status", "mute", "hold"), show="headings",
            style="SP.Treeview", selectmode="extended",
        )
        tree.heading("name", text="SP Name", anchor="w")
        tree.heading("status", text="Status", anchor="w")
        tree.heading("mute", text="Mute Warnings & Errors")
        tree.heading("hold", text="Hold (Not Deployed)")
        row_font = tkfont.Font(family=FONT, size=10)
        name_w = max(360, max((row_font.measure(n) for n, _s in rows), default=0) + 30)
        tree.column("name", width=name_w, anchor="w")
        tree.column("status", width=110, anchor="w", stretch=False)
        tree.column("mute", width=220, anchor="center", stretch=False)
        tree.column("hold", width=170, anchor="center", stretch=False)

        scroll = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        tree.tag_configure("error", foreground="#dc2626")
        tree.tag_configure("hold", foreground=COLOR_MUTED)

        boxes = {}      # (row id, column) -> checkbox laid over that cell
        icons = {}      # same keys -> icon laid beside the checkbox

        def toggle_and_refresh(toggle, name):
            toggle(name)
            win.destroy()
            self.root.after_idle(self.verify_files)

        def place_boxes():
            if not tree.winfo_exists():
                return
            for (iid, column), box in boxes.items():
                icon = icons[(iid, column)]
                cell = tree.bbox(iid, column)       # empty when scrolled out of view
                if cell and cell[1] + cell[3] <= tree.winfo_height():   # hide widgets on partly visible rows
                    x, y, w, h = cell
                    x0 = x + w // 2 - 22            # checkbox + gap + icon, centred in the cell
                    y0 = y + (h - ModernCheck.S) // 2
                    box.place(x=x0, y=y0, width=ModernCheck.S, height=ModernCheck.S)
                    icon.place(x=x0 + ModernCheck.S + 8, y=y0, width=StatusIcon.S, height=StatusIcon.S)
                else:
                    box.place_forget()
                    icon.place_forget()

        def refresh_boxes(*_):
            tree.after_idle(place_boxes)

        def fill():
            tree.delete(*tree.get_children())
            for widget in (*boxes.values(), *icons.values()):
                widget.destroy()
            boxes.clear()
            icons.clear()
            for name, status in rows:
                held = self.is_held(name)
                if status == "On Hold" and not self.show_held.get():
                    continue
                muted = self.is_muted(name)
                tags = ("error",) if status == "Error" else ("hold",) if held else ()
                iid = tree.insert("", "end", tags=tags, values=(name, status, "", ""))
                for column, on, toggle, kind in (("#3", muted, self.toggle_mute, "warn"),
                                                 ("#4", held, self.toggle_hold, "hold")):
                    box = ModernCheck(tree, "", tk.BooleanVar(value=on),
                                      lambda t=toggle, n=name: toggle_and_refresh(t, n))
                    box.label.pack_forget()
                    box.canvas.bind("<MouseWheel>",
                                    lambda e: tree.yview_scroll(-e.delta // 120, "units"))
                    boxes[(iid, column)] = box
                    icon = StatusIcon(tree, kind, on)
                    icon.bind("<Button-1>", lambda _e, t=toggle, n=name: toggle_and_refresh(t, n))
                    icon.bind("<MouseWheel>", lambda e: tree.yview_scroll(-e.delta // 120, "units"))
                    icons[(iid, column)] = icon
            refresh_boxes()

        tree.configure(yscrollcommand=lambda a, b: (scroll.set(a, b), refresh_boxes()))
        tree.bind("<Configure>", refresh_boxes, add="+")
        tree.bind("<ButtonRelease-1>", refresh_boxes, add="+")     # after a column resize
        fill()

        def on_click(event):
            iid = tree.identify_row(event.y)
            column = tree.identify_column(event.x)
            if not iid or column not in ("#3", "#4"):
                return None
            toggle = self.toggle_mute if column == "#3" else self.toggle_hold
            toggle(tree.item(iid, "values")[0])
            win.destroy()
            self.root.after_idle(self.verify_files)   # re-run so the notes and statuses refresh
            return "break"

        tree.bind("<Button-1>", on_click)

        def copy():
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("Nothing Selected", "Select one or more SPs first.", parent=win)
                return
            names = [tree.item(iid, "values")[0] for iid in selected]
            win.clipboard_clear()
            win.clipboard_append("\n".join(names))

        def select_all(_event=None):
            tree.selection_set(tree.get_children())
            return "break"  # stop further handling

        def on_double_click(event):
            iid = tree.identify_row(event.y)
            if not iid:
                return
            sp_name = tree.item(iid, "values")[0]
            if not sp_name:
                return
            # Same behaviour as the "Open SP Files" button
            self.sp_name_var.set(sp_name)
            win.destroy()  # close verify dialog so focus returns to main window
            self.open_sp_files()
            self.notebook.select(0)  # start on the Modified SP tab

        tree.bind("<Double-1>", on_double_click)
        tree.bind("<Control-a>", select_all)
        tree.bind("<Control-A>", select_all)  # Caps Lock / some layouts
        tree.bind("<Control-c>", lambda _e: (copy(), "break")[1])
        tree.bind("<Control-C>", lambda _e: (copy(), "break")[1])

        # Focus the tree so keyboard shortcuts work immediately
        tree.focus_set()

        btns = tk.Frame(win, bg=COLOR_BG)
        btns.pack(fill="x", padx=14, pady=(0, 14))
        make_button(btns, "Close", win.destroy, COLOR_ACCENT).pack(side="right")
        make_button(btns, "Copy", copy, COLOR_TEAL).pack(side="right", padx=(0, 8))
        if any(status == "On Hold" for _name, status in rows):
            make_chip(btns, "Show On Hold", self.show_held, command=fill).pack(side="left")

        # Center on the screen (wide enough for the longest SP name, capped to the screen)
        w = max(930, name_w + 110 + 220 + 170 + 20 + 28 + 10)
        w = min(w, win.winfo_screenwidth() - 80)
        h = 520 + (170 if notes else 0)
        x = (win.winfo_screenwidth() - w) // 2
        y = (win.winfo_screenheight() - h) // 2
        win.geometry("{}x{}+{}+{}".format(w, h, x, y))
        win.grab_set()

    def verify_files(self):
        """Check file names vs SP names, CREATE/ALTER usage, syntax sanity, orphan backups, unchanged SPs
        and risky statements (selected scripts + Backup folders and the open tabs).
        _old.sql files are skipped (change tracking) and only listed as a note."""

        scripts_tag = self.script_folder_var.get()
        output_dir = self.sit_folder_var.get().strip()
        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning(
                "Output Folder Required",
                "Select or find the exact CRF Scripts output folder first.",
            )
            return

        problems, warnings, checked, old_files = [], [], 0, []
        names_by_tag = {scripts_tag: set(), "Backup": set()}
        texts = {}

        for folder, tag in ((output_dir, scripts_tag), (os.path.join(output_dir, "Backup"), "Backup")):
            if not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder)):
                if not name.lower().endswith(".sql"):
                    continue
                if name.lower().endswith("_old.sql"):
                    old_files.append(tag + "\\" + name)
                    continue
                checked += 1
                names_by_tag[tag].add(name[:-4])
                where = tag + "\\" + name
                try:
                    content = read_sql(os.path.join(folder, name))
                except Exception as ex:
                    problems.append(where + ": could not read (" + str(ex) + ")")
                    continue
                texts[(tag, name[:-4])] = content
                if not self.is_muted(name[:-4]):
                    for issue in (
                        name_problem(name[:-4], content, where),
                        action_problem(where, content, tag == "Backup",
                                       os.path.isfile(os.path.join(output_dir, "Backup", name))),
                    ):
                        if issue:
                            problems.append(issue)
                    problems.extend(where + ": " + s for s in syntax_problems(content))
                if tag == scripts_tag and not self.is_muted(name[:-4]):
                    warnings.extend(where + ": " + s for s in risky_statements(content))

        sp_name = clean_sp_name(self.sp_name_var.get())
        if sp_name:
            tabs = [("Modified SP tab", self.modified_text.get("1.0", "end-1c"))]
            if not self.is_new_var.get():
                tabs.append(("Backup SP tab", self.backup_text.get("1.0", "end-1c")))
            for label, text in tabs:
                if not text.strip():
                    continue
                if not self.is_muted(sp_name):
                    for issue in (
                        name_problem(sp_name, text, label),
                        action_problem(label, text, label.startswith("Backup"), not self.is_new_var.get()),
                    ):
                        if issue:
                            problems.append(issue)
                    problems.extend(label + ": " + s for s in syntax_problems(text))
                if label.startswith("Modified") and not self.is_muted(sp_name):
                    warnings.extend(label + ": " + s for s in risky_statements(text))

        scripts_names, backup_names = names_by_tag[scripts_tag], names_by_tag["Backup"]
        held_sps = sorted((n for n in scripts_names | backup_names if self.is_held(n)), key=str.lower)
        held_s = len(scripts_names & set(held_sps))
        held_b = len(backup_names & set(held_sps))
        muted_n = sum(self.is_muted(n) for n in scripts_names | backup_names)

        scripts_names -= set(held_sps)
        backup_names -= set(held_sps)
        new_sps = sorted(scripts_names - backup_names, key=str.lower)
        orphan_sps = sorted(backup_names - scripts_names, key=str.lower)
        both = sorted(scripts_names & backup_names, key=str.lower)
        unchanged_sps = [
            n for n in both
            if (scripts_tag, n) in texts and ("Backup", n) in texts
            and normalize_sql(texts[(scripts_tag, n)]) == normalize_sql(texts[("Backup", n)])
        ]
        modified_sps = [n for n in both if n not in unchanged_sps]
        warnings = (
            ["Orphan backup (no script in " + scripts_tag + "): Backup\\" + n + ".sql"
             for n in orphan_sps if not self.is_muted(n)]
            + ["Unchanged (identical to Backup): " + n
               for n in unchanged_sps if not self.is_muted(n)]
            + warnings
        )

        old_note = ""
        if old_files:
            old_note = (
                "\n\nNote: " + str(len(old_files)) + " _old file(s) skipped (change tracking):\n"
                + "\n".join(old_files)
            )

        # if problems:
        #     messagebox.showerror(
        #         "Verification Failed",
        #         "Scripts Folder: " + scripts_tag + "\n\nProblems found:\n\n" + "\n".join(problems)
        #         + (("\n\nWarnings:\n" + "\n".join(warnings)) if warnings else "") + old_note,
        #     )
        #     return

        # if held_sps:
        #     old_note = "\nOn Hold: " + str(len(held_sps)) + old_note

        

        # Dynamic order: New first, then related families, standalone SPs last
        rank = {n: 0 for n in new_sps}
        rank.update({n: 1 for n in modified_sps})
        rank.update({n: 2 for n in unchanged_sps})
        status_of = {n: "New" for n in new_sps}
        status_of.update({n: "Modified" for n in modified_sps})
        status_of.update({n: "Unchanged" for n in unchanged_sps})

        rows = (
            [(n, status_of[n]) for n in self.ordered_sp_names(rank)]
            + [(n, "Orphan Backup") for n in orphan_sps]
            + [(n, "On Hold") for n in held_sps]
        )

        counts = [("Total", len(scripts_names)), ("New", len(new_sps)), ("Modified", len(modified_sps)),
            ("Unchanged", len(unchanged_sps)), ("Orphan backups", len(orphan_sps))]
        if held_sps:
            counts.append(("On Hold", len(held_sps)))

        if problems:
            bad = [
                n for n, _status in rows
                if any(p.startswith((scripts_tag + "\\" + n + ".sql:", "Backup\\" + n + ".sql:"))
                       for p in problems)
            ]
            self.show_list_dialog(
                "Verification Failed - " + scripts_tag,
                "Scripts Folder: " + scripts_tag + " · Double-click an SP to open and fix it." + old_note,
                [(n, "Error") for n in bad] + [r for r in rows if r[0] not in bad],
                notes=problems + (["", "Warnings:"] + warnings if warnings else []),
                notes_title="Problems",
                counts=counts,
                badge=("✖ %d Problem(s)" % len(problems), "#b91c1c", "#fee2e2"),
            )
            return

        files = []                                  # (count text, status)
        if new_sps:
            files.append((str(len(new_sps)), "New"))
        for title, sps in (("Modified", modified_sps), ("Unchanged", unchanged_sps)):
            if sps:
                files.append(("(%d+%d)" % (len(sps), len(sps)), title))
        if orphan_sps:
            files.append((str(len(orphan_sps)), "Orphan backups"))
        if held_sps:
            files.append(("(%d+%d)" % (held_s, held_b) if held_s and held_b else str(held_s or held_b), "On Hold"))

        summary = [("Scripts Folder: %s · %d SQL file(s)" % (scripts_tag, checked), COLOR_MUTED)]
        for i, (count, title) in enumerate(files):
            letter = "H" if title == "On Hold" else title[0]      # "O" is Orphan backups
            summary += [((" + " if i else " = ") + count + "(", COLOR_MUTED),
                        (letter, STATUS_COLORS[title]), (")", COLOR_MUTED)]
        summary.append((" · Muted checks excluded (%d SP)" % muted_n if muted_n else " · No muted checks",
                        COLOR_MUTED))
        
        badge = (("⚠ Warnings", "#b45309", "#fef3c7") if warnings
                 else ("✔ No Errors", "#15803d", "#dcfce7"))
        self.show_list_dialog(
            "Verified - " + scripts_tag + (" (with warnings)" if warnings else ""),
            summary, rows, notes=warnings, counts=counts, badge=badge, note=old_note.strip(),
        )

    def open_url_generator(self):
        win = tk.Toplevel(self.root)
        win.title("Generate SP URLs")
        win.geometry("900x800")
        win.minsize(700, 660)
        win.configure(bg=COLOR_BG)
        win.transient(self.root)
        win.bind("<Escape>", lambda _e: win.destroy())

        def _crf_folder_name():
            """Derive CRF folder basename from Output Scripts Folder (…/ECRF-xxx-…/SIT Scripts)."""
            sit = self.sit_folder_var.get().strip()
            if not sit:
                return ""
            parent = os.path.dirname(sit)
            if os.path.basename(sit).lower() in {f.lower() for f in SCRIPT_FOLDERS} and parent:
                return os.path.basename(parent)
            return ""

        card = make_card(win, "Generate SP URLs")
        card.pack(fill="both", expand=True, padx=14, pady=14)

        body = tk.Frame(card, bg=COLOR_CARD)
        body.pack(fill="both", expand=True, padx=18, pady=14)

        make_field_label(body, "Sample URL (any one SP of this CRF)").pack(fill="x", pady=(0, 4))

        # Editable Combobox so the user can type a new URL or pick a recent one
        url_var = tk.StringVar()
        url_combo = ttk.Combobox(
            body,
            textvariable=url_var,
            font=LABEL_FONT,
            values=self.sample_urls,
        )
        url_combo.pack(fill="x", ipady=3)
        url_combo.focus_set()
        if self.sample_urls:
            url_combo.set(self.sample_urls[0])  # pre-select most recent

        # ---- Scripts (DeploymentQueries) URL options ----
        scripts_row = tk.Frame(body, bg=COLOR_CARD)
        scripts_row.pack(fill="x", pady=(12, 0))
        scripts_row.columnconfigure(2, weight=1)

        include_scripts_var = tk.BooleanVar(value=True)
        crf_name_var = tk.StringVar(value=_crf_folder_name() or self.crf_var.get().strip())

        def on_scripts_toggle():
            crf_name_entry.config(state="normal" if include_scripts_var.get() else "disabled")

        make_check(
            scripts_row,
            "Include Scripts URL (DeploymentQueries)",
            include_scripts_var,
            command=on_scripts_toggle,
        ).grid(row=0, column=0, sticky="w")
        make_field_label(scripts_row, "CRF Name").grid(row=0, column=1, sticky="w", padx=(18, 8))
        crf_name_entry = make_entry(scripts_row, textvariable=crf_name_var)
        crf_name_entry.grid(row=0, column=2, sticky="ew", ipady=4)

                # ---- Fetch SP names from a Scripts folder of the open CRF ----
        fetch_row = tk.Frame(body, bg=COLOR_CARD)
        fetch_row.pack(fill="x", pady=(12, 0))
        make_field_label(fetch_row, "Load SPs from").pack(side="left", padx=(0, 12))
        fetch_var = tk.StringVar(value=self.script_folder_var.get())
        for i, name in enumerate(SCRIPT_FOLDERS):
            make_chip(fetch_row, name, fetch_var, name).pack(side="left", padx=(0 if i == 0 else 6, 0))

        def fetch_sps():
            sit = self.sit_folder_var.get().strip()
            if not sit:
                messagebox.showwarning("Folder Required", "Select or find the CRF Scripts folder first.", parent=win)
                return
            crf_dir = os.path.dirname(sit) if os.path.basename(sit) in SCRIPT_FOLDERS else sit
            folder = os.path.join(crf_dir, fetch_var.get())
            if not os.path.isdir(folder):
                messagebox.showwarning("Folder Not Found", fetch_var.get() + " does not exist under:\n\n" + crf_dir, parent=win)
                return
            found = {}
            for n, path in list_sql(folder).items():
                if not self.is_held(n[:-4]):
                    found[re.sub(r"_modified$", "", n[:-4], flags=re.I)] = path
            if not found:
                counts_lbl.show([])
                messagebox.showinfo("Fetch SP Names", "No SQL files found in " + fetch_var.get() + ".", parent=win)
                return

            new = unchanged = modified = 0
            rank = {}                                   # 0 = New, 1 = Modified, 2 = Unchanged
            for base, path in found.items():
                backup = os.path.join(folder, "Backup", base + ".sql")
                if not os.path.isfile(backup):
                    new += 1
                    rank[base] = 0
                    continue
                try:
                    same = normalize_sql(read_sql(path)) == normalize_sql(read_sql(backup))
                except Exception:
                    same = False
                if same:
                    unchanged += 1
                    rank[base] = 2
                else:
                    modified += 1
                    rank[base] = 1

            # names = sorted(found, key=lambda n: (rank[n], n.lower()))
            # names = sort_sp_names(rank)
            names = self.ordered_sp_names(rank)
            self._set_text(sp_box, "\n".join(names))
            counts_lbl.show([("Total", len(names)), ("New", new), ("Modified", modified), ("Unchanged", unchanged)])

        make_button(fetch_row, "Fetch SP Names", fetch_sps, COLOR_TEAL, pady=4, padx=10, font_size=9).pack(side="left", padx=(14, 0))
        
        sp_head = tk.Frame(body, bg=COLOR_CARD)
        sp_head.pack(fill="x", pady=(14, 4))
        make_field_label(sp_head, "SP list (one per line, or comma separated)").pack(side="left")
        # counts_lbl = make_count_bar(sp_head)      # replaces the tk.Label
        # counts_lbl.pack(side="left", padx=(14, 0))
        # counts_lbl = make_summary_card(body, "SQL Files Summary", before=sp_head, inline=True)
        counts_lbl = make_ratio_strip(body, before=sp_head)

        sp_box = make_code_box(body, height=5, wrap=tk.NONE)
        sp_box.pack(fill="both", expand=True)

        bind_select_all(sp_box)

        make_field_label(body, "Generated URLs").pack(fill="x", pady=(14, 4))
        out_box = make_code_box(body, height=5, wrap=tk.NONE)
        out_box.pack(fill="both", expand=True)

        def run():
            try:
                sample = url_var.get().strip()
                urls = build_sp_urls(sample, sp_box.get("1.0", "end-1c"))
            except ValueError as ex:
                messagebox.showwarning("Invalid Input", str(ex), parent=win)
                return

            held = {}
            for u in urls:
                name = re.split(r"[?#]", u)[0].rsplit("/", 1)[-1][:-4]
                if self.is_held(name):
                    held[u] = name
            if held and not messagebox.askyesno(
                "SP On Hold",
                "These SPs are on hold:\n\n" + "\n".join(held.values()) + "\n\nInclude them anyway?",
                icon="error", default="no", parent=win,
            ):
                urls = [u for u in urls if u not in held]

            lines = []
            if include_scripts_var.get():
                # Scripts / DeploymentQueries URL (CRF Number from main window, CRF Name from this dialog)
                scripts_url = build_scripts_url(
                    sample,
                    self.crf_var.get().strip(),
                    crf_name_var.get().strip(),
                )
                if scripts_url:
                    lines.append(scripts_url)
                else:
                    messagebox.showwarning(
                        "Scripts URL Skipped",
                        "Could not build the Scripts URL. Make sure the CRF Number is filled in "
                        "on the main window and the sample URL contains /blob/master/.",
                        parent=win,
                    )
            lines.extend(urls)

            self._set_text(out_box, "\n".join(lines))
            # Persist the successfully used sample URL and refresh the dropdown
            self.remember_sample_url(sample)
            url_combo["values"] = self.sample_urls
            url_combo.set(sample)

        def copy():
            win.clipboard_clear()
            win.clipboard_append(out_box.get("1.0", "end-1c"))

        def copy_links():
            urls = [l.strip() for l in out_box.get("1.0", "end-1c").splitlines() if l.strip()]
            if not urls:
                messagebox.showinfo("Copy as Links", "Generate URLs first.", parent=win)
                return
            try:
                copy_html_links(urls)
            except ImportError:
                messagebox.showerror("Copy as Links", "Run in CMD:  pip install pywin32", parent=win)    
        
        def clear_all():
            sp_box.delete("1.0", tk.END)
            out_box.delete("1.0", tk.END)
            counts_lbl.show([])
            sp_box.focus_set()

        btns = tk.Frame(body, bg=COLOR_CARD)
        btns.pack(fill="x", pady=(14, 0))

        # Right side: main actions (Generate URLs rightmost)
        make_button(btns, "Generate URLs", run, COLOR_GREEN, bold=True, pady=8, padx=18).pack(side="right")
        make_button(btns, "Copy", copy, COLOR_ACCENT, pady=8, padx=18).pack(side="right", padx=(0, 8))
        make_button(btns, "Copy as Links", copy_links, COLOR_TEAL, pady=8, padx=18).pack(side="right", padx=(0, 8))
        # Separator between the main actions and Clear
        tk.Frame(btns, bg=COLOR_BORDER, width=2).pack(side="right", fill="y", padx=14, pady=5)

        # Clear sits to the left of the separator
        make_button(btns, "Clear", clear_all, COLOR_ORANGE, pady=8, padx=18).pack(side="right")

    def generate(self):
        output_dir = self.sit_folder_var.get().strip()
        modified_sql = self.modified_text.get("1.0", "end-1c").strip()
        backup_sql = self.backup_text.get("1.0", "end-1c").strip()

        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning(
                "Output Folder Required",
                "Select or find the exact CRF Scripts output folder first.",
            )
            return
        if not modified_sql:
            messagebox.showwarning("Modified SP Required", "Enter or open the modified SP script.")
            self.notebook.select(0)
            return

        # Prefer name from Modified tab when rename checkbox is checked (New SP path).
        use_script_name = (
            self.is_new_var.get()
            and self.rename_from_script_var.get()
        )
        if use_script_name:
            sp_name = extract_sp_name(modified_sql)
            if not sp_name:
                messagebox.showerror(
                    "SP Name Not Found",
                    "Rename is checked, but no CREATE/ALTER PROCEDURE name was found in the "
                    "Modified tab. Fix the script or uncheck the rename option.",
                )
                self.notebook.select(0)
                return
        else:
            sp_name = clean_sp_name(self.sp_name_var.get()) or extract_sp_name(modified_sql)
            if not sp_name:
                messagebox.showerror(
                    "SP Name Not Found",
                    "Could not detect the stored procedure name. Enter it in SP Name or ensure the script "
                    "contains CREATE PROCEDURE, CREATE PROC, ALTER PROCEDURE, ALTER PROC, or "
                    "CREATE OR ALTER PROCEDURE.",
                )
                self.notebook.select(0)
                return

        # Catch a wrongly pasted script before anything is written.
        # When using script name for rename, the Modified tab is the source of truth — skip mismatch check.
        problems = []
        if not use_script_name:
            issue = name_problem(sp_name, modified_sql, "Modified SP")
            if issue:
                problems.append(issue)
        if not self.is_new_var.get() and backup_sql:
            issue = name_problem(sp_name, backup_sql, "Backup SP")
            if issue:
                problems.append(issue)
        if problems and not messagebox.askyesno(
            "SP Name Mismatch",
            "\n".join(problems) + "\n\nYou may have copied the wrong file. Write the files anyway?",
            icon="error", default="no",
        ):
            return

        if not self.is_new_var.get() and not backup_sql:
            if not messagebox.askyesno(
                "Backup SP Empty",
                "The SP is not marked as new, but the Backup SP tab is empty.\n\n"
                "Continue and update only the modified SQL file?",
            ):
                self.notebook.select(1)
                return

        # modified_path = os.path.join(output_dir, sp_name + ".sql")
        modified_path = sp_file(output_dir, sp_name)
        backup_dir = os.path.join(output_dir, "Backup")
        backup_path = os.path.join(backup_dir, sp_name + ".sql")

        # If renaming: old file path is the one we opened (or the previous SP Name).
        old_path = self._opened_sp_path
        if use_script_name and not old_path:
            # Fallback: previous name from the SP Name field
            old_name = clean_sp_name(self.sp_name_var.get())
            if old_name and old_name.lower() != sp_name.lower():
                candidate = os.path.join(output_dir, old_name + ".sql")
                if os.path.isfile(candidate):
                    old_path = candidate

        if (
            use_script_name
            and os.path.exists(modified_path)
            and (
                not old_path
                or os.path.normcase(os.path.normpath(old_path))
                != os.path.normcase(os.path.normpath(modified_path))
            )
        ):
            if not messagebox.askyesno(
                "File Exists",
                sp_name + ".sql already exists in the " + self.script_folder_var.get() + " folder.\n\nOverwrite it?",
            ):
                return

        try:
            # Write new/updated file under the (possibly new) name
            existed = os.path.exists(modified_path)
            with open(modified_path, "w", encoding="utf-8", newline="") as file:
                file.write(modified_sql.rstrip() + "\n")

            written = [("Updated: " if existed else "Created: ") + modified_path]

            # If rename was requested and the old file has a different path, remove it
            if use_script_name and old_path:
                old_path = os.path.normpath(old_path)
                new_path = os.path.normpath(modified_path)
                if os.path.normcase(old_path) != os.path.normcase(new_path) and os.path.isfile(old_path):
                    os.remove(old_path)
                    written.append("Removed old file: " + old_path)

            if not self.is_new_var.get() and backup_sql:
                existed = os.path.exists(backup_path)
                os.makedirs(backup_dir, exist_ok=True)
                with open(backup_path, "w", encoding="utf-8", newline="") as file:
                    file.write(backup_sql.rstrip() + "\n")
                written.append(("Updated: " if existed else "Created: ") + backup_path)
        except Exception as ex:
            messagebox.showerror("Update Failed", str(ex))
            return

        self.sp_name_var.set(sp_name)
        self._opened_sp_path = modified_path
        self.set_update_mode(True)
        self.mark_clean()
        self.remember_sp(sp_name)   # also saves settings
        messagebox.showinfo("Success", "SQL file(s) saved:\n\n" + "\n".join(written))
        self.refresh_diff()

    def _configure_diff_tags(self):
        """Color tags used by the Diff tab (Beyond Compare style)."""
        for widget in (self.diff_left, self.diff_right):
            widget.tag_configure("equal", background="#fafbfc", foreground=COLOR_TEXT)
            widget.tag_configure("insert", background="#dcfce7", foreground="#14532d")   # green
            widget.tag_configure("delete", background="#fee2e2", foreground="#7f1d1d")   # red
            widget.tag_configure("replace", background="#fffbeb", foreground=COLOR_TEXT)
            widget.tag_configure("pad", background="#f1f5f9", foreground="#94a3b8")
            widget.tag_configure("inline", background="#fde047", foreground="#422006")
            widget.tag_configure("current_change", background="#93c5fd")  # blue highlight for nav

            widget.tag_raise("inline")          # above the line-level replace colour
            widget.tag_raise("current_change")  # keep navigation highlight on top
            widget.tag_raise("sel")

           
    def _bind_diff_scroll_sync(self):
        """Keep left/right Diff panes scrolling together vertically."""
        def sync_from_left(*_args):
            first, last = self.diff_left.yview()
            self.diff_right.yview_moveto(first)

        def sync_from_right(*_args):
            first, last = self.diff_right.yview()
            self.diff_left.yview_moveto(first)

        # Mouse wheel on either pane moves both
        def on_mousewheel(event, source):
            # Windows / Linux
            delta = -1 * (event.delta // 120) if event.delta else (-1 if event.num == 4 else 1)
            source.yview_scroll(delta, "units")
            other = self.diff_right if source is self.diff_left else self.diff_left
            other.yview_moveto(source.yview()[0])
            return "break"

        self.diff_left.bind("<MouseWheel>", lambda e: on_mousewheel(e, self.diff_left))
        self.diff_right.bind("<MouseWheel>", lambda e: on_mousewheel(e, self.diff_right))
        # Linux
        for w in (self.diff_left, self.diff_right):
            w.bind("<Button-4>", lambda e, src=w: on_mousewheel(e, src))
            w.bind("<Button-5>", lambda e, src=w: on_mousewheel(e, src))

    def _diff_xview(self, *args):
        self.diff_left.xview(*args)
        self.diff_right.xview(*args)

    def _on_diff_xscroll(self, first, last):
        self.diff_hbar.set(first, last)
        if self._xsyncing:
            return
        self._xsyncing = True
        try:
            self.diff_left.xview_moveto(first)
            self.diff_right.xview_moveto(first)
        finally:
            self._xsyncing = False

    def _set_diff_text(self, widget, lines_with_tags):
        """lines_with_tags: list of (line_text, tag_name)."""
        widget.configure(state="normal")
        widget.delete("1.0", tk.END)
        for text, tag in lines_with_tags:
            start = widget.index("end-1c")
            widget.insert(tk.END, text + "\n")
            end = widget.index("end-1c")
            widget.tag_add(tag, start, end)
        widget.configure(state="disabled")

    # def _append_replace_block(self, left_rows, right_rows, old_chunk, new_chunk):
    #     """
    #     Color a replace hunk properly:
    #     - same number of lines → yellow (line-level edit)
    #     - different counts → red on left, green on right (structural add/remove)
    #     """
    #     if len(old_chunk) == len(new_chunk) and len(old_chunk) > 0:
    #         for o, n in zip(old_chunk, new_chunk):
    #             left_rows.append((o, "replace"))
    #             right_rows.append((n, "replace"))
    #         return

    #     # Structural change: pair similar lines, rest is delete / insert
    #     l, r = replace_rows(old_chunk, new_chunk)
    #     left_rows.extend(l)
    #     right_rows.extend(r)

    def refresh_diff(self):
        """Rebuild the full Diff alignment from Modified / Backup tabs, then apply view mode."""
        old = self.backup_text.get("1.0", "end-1c")
        new = self.modified_text.get("1.0", "end-1c")

        left_rows = []
        right_rows = []

        if self.is_new_var.get() or not old.strip():
            left_rows = [("(no backup — New SP)", "pad")]
            right_rows = [(line, "equal") for line in new.splitlines()] or [("", "equal")]
            self._diff_full_left = left_rows
            self._diff_full_right = right_rows
            self._diff_change_rows = []
            self._diff_nav_index = -1
            self._apply_diff_view()
            return

        # old_lines = old.splitlines()
        # new_lines = new.splitlines()
        # matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)

        # for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        #     if tag == "equal":
        #         for line in old_lines[i1:i2]:
        #             left_rows.append((line, "equal"))
        #         for line in new_lines[j1:j2]:
        #             right_rows.append((line, "equal"))
        #     elif tag == "replace":
        #         self._append_replace_block(
        #             left_rows, right_rows,
        #             old_lines[i1:i2], new_lines[j1:j2],
        #         )
        #     elif tag == "delete":
        #         for line in old_lines[i1:i2]:
        #             left_rows.append((line, "delete"))
        #             right_rows.append(("", "pad"))
        #     elif tag == "insert":
        #         for line in new_lines[j1:j2]:
        #             left_rows.append(("", "pad"))
        #             right_rows.append((line, "insert"))

        # # Change rows = any row that is not pure equal on both sides
        # change_rows = []
        # for idx, ((lt, ltag), (rt, rtag)) in enumerate(zip(left_rows, right_rows)):
        #     if ltag != "equal" or rtag != "equal":
        #         change_rows.append(idx)

        # self._diff_full_left = left_rows
        # self._diff_full_right = right_rows
        # self._diff_change_rows = change_rows
        # self._diff_nav_index = -1
        # self._apply_diff_view()
        left_rows, right_rows, change_rows = build_diff_rows(
        old, new, self._diff_ignore_case.get(), self._diff_ignore_ws.get())
        self._diff_full_left = left_rows
        self._diff_full_right = right_rows
        self._diff_change_rows = change_rows
        self._diff_nav_index = -1
        self._apply_diff_view()

    def _on_context_toggle(self):
        # Context only makes sense on top of Diffs, so turning it on from "All" switches to Diffs.
        if self._diff_context.get() and self._diff_mode.get() == "all":
            self._diff_mode.set("diffs")
        self._apply_diff_view()

    def _apply_diff_view(self):
        """Filter full diff into All / Only Diffs / Context and paint the panes."""
        left = list(self._diff_full_left)
        right = list(self._diff_full_right)
        if not left and not right:
            self._set_diff_text(self.diff_left, [])
            self._set_diff_text(self.diff_right, [])
            self._diff_display_to_full = []
            self.diff_search.refresh(jump=False)
            return

        mode = self._diff_mode.get()
        n = max(len(left), len(right))
        # Pad if somehow unequal (should not happen)
        while len(left) < n:
            left.append(("", "pad"))
        while len(right) < n:
            right.append(("", "pad"))

        if mode == "all":
            show = list(range(n))
        elif not self._diff_context.get():
            show = list(self._diff_change_rows)
            if not show:
                show = list(range(n))  # nothing changed — show all
        else:
            if not self._diff_change_rows:
                show = list(range(n))
            else:
                left_cmt = comment_flags(left)
                right_cmt = comment_flags(right)
                before = spin_value(self._ctx_before, 5)
                after = spin_value(self._ctx_after, 5)
                c_before = spin_value(self._ctx_cmt_before, 2)
                c_after = spin_value(self._ctx_cmt_after, 2)

                keep = set()
                for h0, h1 in self._diff_hunks():
                    only_comments = all(left_cmt[i] and right_cmt[i] for i in range(h0, h1 + 1))
                    b_ctx, a_ctx = (c_before, c_after) if only_comments else (before, after)
                    keep.update(range(max(0, h0 - b_ctx), min(n - 1, h1 + a_ctx) + 1))
                show = sorted(keep)

        self._diff_display_to_full = show
        left_view, right_view = with_width_pad(
            [left[i] for i in show], [right[i] for i in show]
        )
        self._set_diff_text(self.diff_left, left_view)
        self._set_diff_text(self.diff_right, right_view)
        paint_inline(self.diff_left, self.diff_right, left_view, right_view,
                self._diff_ignore_case.get(), self._diff_ignore_ws.get())
        self.diff_search.refresh(jump=False)

    def _diff_hunks(self):
        """Group consecutive changed rows into blocks: [(first_row, last_row), ...] in full-list indices."""
        hunks = []
        for row in self._diff_change_rows:
            if hunks and row == hunks[-1][1] + 1:
                hunks[-1] = (hunks[-1][0], row)
            else:
                hunks.append((row, row))
        return hunks

    def _scroll_to_display_row(self, display_row, end_row=None):
        """Scroll both panes to display_row and flash the whole block (display_row..end_row)."""
        if display_row < 0:
            return
        line = display_row + 1
        end_line = (end_row if end_row is not None else display_row) + 1
        for w in (self.diff_left, self.diff_right):
            w.configure(state="normal")
            w.see("%d.0" % line)
            w.tag_remove("current_change", "1.0", tk.END)
            w.tag_add("current_change", "%d.0" % line, "%d.end" % end_line)
            w.configure(state="disabled")
        self.root.after(
            1200,
            lambda: (
                self.diff_left.tag_remove("current_change", "1.0", tk.END),
                self.diff_right.tag_remove("current_change", "1.0", tk.END),
            ),
        )

    def diff_next_change(self):
        hunks = self._diff_hunks()
        if not hunks:
            return
        self._diff_nav_index = (self._diff_nav_index + 1) % len(hunks)
        self._goto_change_nav(hunks[self._diff_nav_index])

    def diff_prev_change(self):
        hunks = self._diff_hunks()
        if not hunks:
            return
        if self._diff_nav_index < 0:
            self._diff_nav_index = len(hunks) - 1
        else:
            self._diff_nav_index = (self._diff_nav_index - 1) % len(hunks)
        self._goto_change_nav(hunks[self._diff_nav_index])

    def _goto_change_nav(self, hunk):
        """Scroll to a block (first_row, last_row) given in full-list indices."""
        first, last = hunk
        if first not in self._diff_display_to_full:
            self._diff_mode.set("all")
            self._apply_diff_view()
        try:
            d_first = self._diff_display_to_full.index(first)
            d_last = self._diff_display_to_full.index(last)
        except ValueError:
            return
        self._scroll_to_display_row(d_first, d_last)

if __name__ == "__main__":
    root = tk.Tk()
    # Prefer ICO, fall back to PNG
    try:
        root.iconbitmap(resource_path("SPGenerator.ico"))
    except Exception:
        try:
            root.iconphoto(True, tk.PhotoImage(file=resource_path("SPGenerator.png")))
        except Exception:
            pass
    app = SPFileGenerator(root)
    root.mainloop()