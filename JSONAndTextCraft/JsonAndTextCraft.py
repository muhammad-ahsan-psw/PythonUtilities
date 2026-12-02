"""
JSON & Text Craft - Beautify JSON, Comma Separator, Remove Duplicates, Add Quotes.

Inspired by delim.co, dedupelist.com and phrasefix.com/tools/add-quotes-to-text.
Pure logic lives at the top (no Tk dependency) so it can be tested/reused;
the UI is built under __main__.
"""
import json
import sys
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

# ============================================================
#               LOGIC
# ============================================================
DELIMITERS = {
    "Comma (,)": ",",
    "Semicolon (;)": ";",
    "Pipe (|)": "|",
    "Tab": "\t",
    "Space": " ",
    "Newline": "\n",
    "Custom": None,
}

QUOTE_STYLES = {
    "None": ("", ""),
    'Double  "text"': ('"', '"'),
    "Single  'text'": ("'", "'"),
    "Backtick  `text`": ("`", "`"),
    "Smart  \u201ctext\u201d": ("\u201c", "\u201d"),
    "Smart single  \u2018text\u2019": ("\u2018", "\u2019"),
    "Guillemets  \u00abtext\u00bb": ("\u00ab", "\u00bb"),
    "Custom": None,
}

SORT_MODES = ["Keep order", "A \u2192 Z", "Z \u2192 A"]

# every opening/closing pair Remove Quotes will recognise
_QUOTE_PAIRS = [('"', '"'), ("'", "'"), ("`", "`"),
                ("\u201c", "\u201d"), ("\u2018", "\u2019"), ("\u00ab", "\u00bb")]


def split_lines(text, trim=True, skip_empty=True):
    lines = text.splitlines()
    if trim:
        lines = [l.strip() for l in lines]
    if skip_empty:
        lines = [l for l in lines if l.strip() != ""]
    return lines


def beautify_json(text, indent=4):
    return json.dumps(json.loads(text), indent=indent, ensure_ascii=False)


def minify_json(text):
    return json.dumps(json.loads(text), separators=(",", ":"), ensure_ascii=False)


def wrap_items(items, prefix, suffix):
    return [f"{prefix}{i}{suffix}" for i in items]


def to_delimited(items, delimiter, space_after=False, trailing=False):
    sep = delimiter + (" " if space_after and delimiter not in ("\n", " ") else "")
    out = sep.join(items)
    return out + delimiter if trailing and items else out


def from_delimited(text, delimiter, trim=True, skip_empty=True):
    """Reverse of to_delimited: split on delimiter, one item per line."""
    if delimiter == "\n":
        parts = text.splitlines()
    else:
        parts = text.replace("\r\n", "\n").replace("\n", delimiter).split(delimiter)
    if trim:
        parts = [p.strip() for p in parts]
    if skip_empty:
        parts = [p for p in parts if p != ""]
    return parts


def remove_duplicates(items, case_sensitive=True, sort_mode="Keep order", duplicates_only=False):
    """Returns (result_items, removed_count). Keeps the first occurrence."""
    seen, unique, dupes = set(), [], []
    for it in items:
        key = it if case_sensitive else it.lower()
        if key in seen:
            dupes.append(it)
        else:
            seen.add(key)
            unique.append(it)
    result = dupes if duplicates_only else unique
    if duplicates_only:  # list each repeated value once
        result = list(dict.fromkeys(d if case_sensitive else d.lower() for d in dupes))
    if sort_mode == "A \u2192 Z":
        result = sorted(result, key=lambda s: s.lower())
    elif sort_mode == "Z \u2192 A":
        result = sorted(result, key=lambda s: s.lower(), reverse=True)
    return result, len(dupes)


def strip_quotes(item):
    s = item.strip()
    for o, c in _QUOTE_PAIRS:
        if len(s) >= 2 and s.startswith(o) and s.endswith(c):
            return s[len(o):-len(c)]
    return item


# ============================================================
#               THEME (matches the RTM generator)
# ============================================================
FONT = "Segoe UI"
COLOR_BG = "#eef1f5"
COLOR_CARD = "#ffffff"
COLOR_HEADER = "#1f2d3d"
COLOR_TEXT = "#1f2d3d"
COLOR_BORDER = "#cbd5e1"
COLOR_ACCENT = "#2563eb"
COLOR_GREEN = "#16a34a"
COLOR_TEAL = "#0d9488"
COLOR_PURPLE = "#7c3aed"
COLOR_ORANGE = "#ea580c"
COLOR_GRAY = "#64748b"


def _darken(hex_color, factor=0.88):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return "#{:02x}{:02x}{:02x}".format(int(r * factor), int(g * factor), int(b * factor))


def make_button(parent, text, command, bg, font_size=10, bold=True, pady=8, padx=12):
    hover = _darken(bg)
    btn = tk.Button(
        parent, text=text, command=command,
        font=(FONT, font_size, "bold" if bold else "normal"),
        bg=bg, fg="white", activebackground=hover, activeforeground="white",
        relief="flat", bd=0, padx=padx, pady=pady, cursor="hand2",
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=hover))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg))
    return btn


def make_entry(parent, **kwargs):
    return tk.Entry(
        parent, font=(FONT, 10), bg="#ffffff", fg=COLOR_TEXT,
        relief="flat", bd=0, highlightthickness=1,
        highlightbackground=COLOR_BORDER, highlightcolor=COLOR_ACCENT,
        insertbackground=COLOR_TEXT, **kwargs
    )


def make_label(parent, text, bold=True, size=10):
    return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                    bg=COLOR_CARD, fg=COLOR_TEXT, anchor="w")


def make_check(parent, text, var):
    return tk.Checkbutton(
        parent, text=text, variable=var, font=(FONT, 9), bg=COLOR_CARD, fg=COLOR_TEXT,
        activebackground=COLOR_CARD, selectcolor=COLOR_CARD, cursor="hand2",
    )


def make_text(parent):
    return ScrolledText(
        parent, font=("Consolas", 10), wrap=tk.NONE, undo=True,
        bg="#fafbfc", fg=COLOR_TEXT, relief="flat", bd=0,
        highlightthickness=1, highlightbackground=COLOR_BORDER,
        highlightcolor=COLOR_ACCENT, insertbackground=COLOR_TEXT,
        selectbackground="#bfdbfe", padx=8, pady=8,
    )


# ============================================================
#               UI
# ============================================================
class TextUtilityApp:
    def __init__(self, root):
        self.root = root
        root.title("JSON & Text Craft")
        root.configure(bg=COLOR_BG)
        w, h = 1250, 760
        x = (root.winfo_screenwidth() // 2) - (w // 2)
        y = (root.winfo_screenheight() // 2) - (h // 2)
        root.geometry(f"{w}x{h}+{x}+{y}")
        root.minsize(1000, 600)

        # option variables
        self.delim_var = tk.StringVar(value="Comma (,)")
        self.quote_var = tk.StringVar(value="None")
        self.sort_var = tk.StringVar(value=SORT_MODES[0])
        self.trim_var = tk.BooleanVar(value=True)
        self.skip_empty_var = tk.BooleanVar(value=True)
        self.case_var = tk.BooleanVar(value=True)
        self.space_after_var = tk.BooleanVar(value=False)
        self.trailing_var = tk.BooleanVar(value=False)
        self.dupes_only_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Paste text on the left, pick an action.")

        self._build()
        self.txt_in.focus_set()
        self._update_counts()

    # ---------- layout ----------
    def _build(self):
        card = tk.Frame(self.root, bg=COLOR_CARD, highlightthickness=1,
                        highlightbackground=COLOR_BORDER)
        card.pack(fill="both", expand=True, padx=14, pady=14)
        tk.Label(card, text="JSON & Text Craft", font=(FONT, 11, "bold"), bg=COLOR_HEADER,
                 fg="white", anchor="w", padx=16, pady=11).pack(fill="x")

        body = tk.Frame(card, bg=COLOR_CARD)
        body.pack(fill="both", expand=True, padx=18, pady=14)

        # status bar (bottom)
        tk.Label(body, textvariable=self.status_var, font=(FONT, 9), bg=COLOR_CARD,
                 fg=COLOR_GRAY, anchor="w").pack(side="bottom", fill="x", pady=(8, 0))

        self._build_options(body)
        self._build_actions(body)
        self._build_panes(body)

    def _build_options(self, parent):
        opts = tk.Frame(parent, bg=COLOR_CARD)
        opts.pack(fill="x", pady=(0, 8))

        # row 1: delimiter / quotes / sort
        r1 = tk.Frame(opts, bg=COLOR_CARD)
        r1.pack(fill="x", pady=(0, 6))

        make_label(r1, "Delimiter").pack(side="left", padx=(0, 6))
        cb_d = ttk.Combobox(r1, textvariable=self.delim_var, values=list(DELIMITERS),
                            state="readonly", width=14)
        cb_d.pack(side="left", padx=(0, 6))
        self.ent_delim = make_entry(r1, width=6)
        self.ent_delim.pack(side="left", ipady=3, padx=(0, 18))
        self.ent_delim.insert(0, ",")

        make_label(r1, "Quotes").pack(side="left", padx=(0, 6))
        cb_q = ttk.Combobox(r1, textvariable=self.quote_var, values=list(QUOTE_STYLES),
                            state="readonly", width=20)
        cb_q.pack(side="left", padx=(0, 6))
        make_label(r1, "Prefix", bold=False, size=9).pack(side="left", padx=(4, 3))
        self.ent_prefix = make_entry(r1, width=6)
        self.ent_prefix.pack(side="left", ipady=3)
        make_label(r1, "Suffix", bold=False, size=9).pack(side="left", padx=(8, 3))
        self.ent_suffix = make_entry(r1, width=6)
        self.ent_suffix.pack(side="left", ipady=3, padx=(0, 18))

        make_label(r1, "Sort").pack(side="left", padx=(0, 6))
        ttk.Combobox(r1, textvariable=self.sort_var, values=SORT_MODES,
                     state="readonly", width=12).pack(side="left")

        # row 2: checkboxes
        r2 = tk.Frame(opts, bg=COLOR_CARD)
        r2.pack(fill="x")
        for text, var in [
            ("Trim whitespace", self.trim_var),
            ("Skip empty lines", self.skip_empty_var),
            ("Case sensitive (dedupe)", self.case_var),
            ("Show duplicates only", self.dupes_only_var),
            ("Space after delimiter", self.space_after_var),
            ("Trailing delimiter", self.trailing_var),
        ]:
            make_check(r2, text, var).pack(side="left", padx=(0, 12))

    def _build_actions(self, parent):
        bar = tk.Frame(parent, bg=COLOR_CARD)
        bar.pack(fill="x", pady=(0, 10))

        make_button(bar, "Beautify JSON", self.do_beautify, COLOR_TEAL).pack(side="left")
        make_button(bar, "Minify JSON", self.do_minify, COLOR_TEAL).pack(side="left", padx=(6, 14))
        make_button(bar, "Comma Separate", self.do_delimit, COLOR_GREEN).pack(side="left")
        make_button(bar, "Split to Lines", self.do_split, COLOR_GREEN).pack(side="left", padx=(6, 14))
        make_button(bar, "Remove Duplicates", self.do_dedupe, COLOR_ORANGE).pack(side="left", padx=(0, 14))
        make_button(bar, "Add Quotes", self.do_add_quotes, COLOR_PURPLE).pack(side="left")
        make_button(bar, "Remove Quotes", self.do_remove_quotes, COLOR_PURPLE).pack(side="left", padx=(6, 0))

    def _build_panes(self, parent):
        panes = tk.Frame(parent, bg=COLOR_CARD)
        panes.pack(fill="both", expand=True)
        panes.columnconfigure(0, weight=1, uniform="p")
        panes.columnconfigure(1, weight=1, uniform="p")
        panes.rowconfigure(1, weight=1)

        # headers
        hl = tk.Frame(panes, bg=COLOR_CARD)
        hl.grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 4))
        make_label(hl, "Input").pack(side="left")
        make_button(hl, "Clear", self.clear_input, COLOR_GRAY, 9, pady=3, padx=10).pack(side="right")
        make_button(hl, "Paste", self.paste_input, COLOR_ACCENT, 9, pady=3, padx=10).pack(side="right", padx=(0, 6))

        hr = tk.Frame(panes, bg=COLOR_CARD)
        hr.grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 4))
        make_label(hr, "Output").pack(side="left")
        make_button(hr, "Copy", self.copy_output, COLOR_ACCENT, 9, pady=3, padx=10).pack(side="right")
        make_button(hr, "\u2190 Use as Input", self.output_to_input, COLOR_GRAY, 9,
                    pady=3, padx=10).pack(side="right", padx=(0, 6))

        self.txt_in = make_text(panes)
        self.txt_in.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        self.txt_out = make_text(panes)
        self.txt_out.grid(row=1, column=1, sticky="nsew", padx=(6, 0))

        self.txt_in.bind("<KeyRelease>", lambda e: self._update_counts())
        self.txt_in.bind("<<Paste>>", lambda e: self.root.after(10, self._update_counts))

    # ---------- helpers ----------
    def _input(self):
        return self.txt_in.get("1.0", "end-1c")

    def _set_output(self, text, msg=None):
        self.txt_out.delete("1.0", tk.END)
        self.txt_out.insert("1.0", text)
        if msg:
            self.status_var.set(msg)

    def _update_counts(self):
        text = self._input()
        n = len(text.splitlines())
        self.status_var.set(f"Input: {n} line(s), {len(text)} character(s)")

    def _delimiter(self):
        d = DELIMITERS[self.delim_var.get()]
        if d is None:
            d = self.ent_delim.get().replace("\\t", "\t").replace("\\n", "\n")
        return d

    def _quotes(self):
        pair = QUOTE_STYLES[self.quote_var.get()]
        if pair is None:
            return self.ent_prefix.get(), self.ent_suffix.get()
        return pair

    def _lines(self):
        return split_lines(self._input(), self.trim_var.get(), self.skip_empty_var.get())

    # ---------- actions ----------
    def do_beautify(self):
        try:
            self._set_output(beautify_json(self._input()), "JSON beautified.")
        except Exception as ex:
            messagebox.showerror("Invalid JSON", str(ex))

    def do_minify(self):
        try:
            self._set_output(minify_json(self._input()), "JSON minified.")
        except Exception as ex:
            messagebox.showerror("Invalid JSON", str(ex))

    def do_delimit(self):
        items = self._lines()
        if not items:
            self.status_var.set("Nothing to convert.")
            return
        pre, suf = self._quotes()
        delim = self._delimiter()
        if not delim:
            messagebox.showwarning("Delimiter", "Enter a custom delimiter.")
            return
        out = to_delimited(wrap_items(items, pre, suf), delim,
                           self.space_after_var.get(), self.trailing_var.get())
        self._set_output(out, f"{len(items)} item(s) joined.")

    def do_split(self):
        delim = self._delimiter()
        if not delim:
            messagebox.showwarning("Delimiter", "Enter a custom delimiter.")
            return
        items = from_delimited(self._input(), delim, self.trim_var.get(), self.skip_empty_var.get())
        pre, suf = self._quotes()
        self._set_output("\n".join(wrap_items(items, pre, suf)), f"Split into {len(items)} line(s).")

    def do_dedupe(self):
        items = self._lines()
        result, removed = remove_duplicates(
            items, self.case_var.get(), self.sort_var.get(), self.dupes_only_var.get())
        if self.dupes_only_var.get():
            msg = f"{len(items)} line(s): {len(result)} repeated value(s) found."
        else:
            msg = f"{len(items)} line(s): {removed} duplicate(s) removed, {len(result)} unique."
        self._set_output("\n".join(result), msg)

    def do_add_quotes(self):
        items = self._lines()
        pre, suf = self._quotes()
        if not pre and not suf:  # style "None" -> default to double quotes
            pre = suf = '"'
        self._set_output("\n".join(wrap_items(items, pre, suf)), f"Quotes added to {len(items)} line(s).")

    def do_remove_quotes(self):
        items = [strip_quotes(i) for i in self._lines()]
        self._set_output("\n".join(items), f"Quotes removed from {len(items)} line(s).")

    # ---------- io ----------
    def paste_input(self):
        try:
            clip = self.root.clipboard_get()
        except tk.TclError:
            return
        self.txt_in.delete("1.0", tk.END)
        self.txt_in.insert("1.0", clip)
        self._update_counts()

    def clear_input(self):
        self.txt_in.delete("1.0", tk.END)
        self._update_counts()

    def copy_output(self):
        text = self.txt_out.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status_var.set(f"Copied {len(text)} character(s) to clipboard.")

    def output_to_input(self):
        text = self.txt_out.get("1.0", "end-1c")
        self.txt_in.delete("1.0", tk.END)
        self.txt_in.insert("1.0", text)
        self.txt_out.delete("1.0", tk.END)
        self._update_counts()


if __name__ == "__main__":
    root = tk.Tk()
    TextUtilityApp(root)
    root.mainloop()
