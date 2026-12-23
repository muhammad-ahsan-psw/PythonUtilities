import json
import os
import re
import sys
import tkinter as tk
import traceback
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import time
import base64
import win32crypt

APP_TITLE = "AI Safe Sanitizer"

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "ai_sanitizer_config.json")
HISTORY_FILE = os.path.join(BASE_DIR, "ai_sanitizer_history.json")
COUNTER_FILE = os.path.join(BASE_DIR, "ai_sanitizer_counters.json")
MAX_HISTORY = 20
CLIP_POLL_MS = 600

# --------------------------------------------------------------------------
# Detection rules
# --------------------------------------------------------------------------
PLACEHOLDER_RE = re.compile(r"\[([A-Z]+_\d+)\]")
FULL_PH_RE = re.compile(r"\[[A-Z]+_\d+\]")
HILITE_RE = re.compile(FULL_PH_RE.pattern + r"|\bxxx\b")
SKIP_VALUES = {"true", "false", "null", "none", "undefined"}
SAFE_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
AUTH_SCHEMES = {"bearer", "basic", "digest", "token", "negotiate", "apikey", "ntlm"}

SECRET_KEYS = (
    r"(?:password|passwd|pwd|passphrase|secret|token|api[_-]?key|access[_-]?key|"
    r"private[_-]?key|credential|signature|auth[_-]?key)"
)
TLDS = (
    "com|net|org|io|co|gov|edu|mil|info|biz|dev|app|cloud|local|internal|corp|lan|"
    "intranet|int|pk|uk|us|in|ae|sa|de|fr|cn|ru|xyz|online|site|tech|me|ai"
)

PEM_RE = re.compile(r"-----BEGIN ([A-Z ]*PRIVATE KEY)-----.*?-----END \1-----", re.S)
HEADER_RE = re.compile(
    r"(?i)\b(authorization|proxy-authorization|cookie|set-cookie|x-api-key|api-key|"
    r"x-auth-token|x-csrf-token|x-xsrf-token|x-amz-security-token|x-access-token|"
    r"ocp-apim-subscription-key)(\s*[\"']?\s*:\s*[\"']?)([^\r\n\"']+)"
)
HOSTHDR_RE = re.compile(
    r"(?i)\b(host|hostname|x-forwarded-host)(\s*[\"']?\s*:\s*[\"']?)([A-Za-z0-9._-]+)(:\d+)?"
)
CURL_U_RE = re.compile(r"(?i)(\s(?:-u|--user)\s+[\"']?)([^\s\"']+)")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
CONN_RE = re.compile(
    r"(?i)\b(server|data source|address|addr|network address|user id|uid|user name|"
    r"username|initial catalog|database)(\s*=\s*)([^;\"'\r\n]+)"
)
KV_RE = re.compile(
    r"(?i)([\"']?[\w.-]*" + SECRET_KEYS + r"[\w.-]*[\"']?\s*[:=](?!=)\s*)"
    r"(\[[A-Z]+_\d+\]|N'[^'\r\n]*'|\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;&}\]\"']+)"
)
XML_RE = re.compile(
    r"(?is)(<([\w:.-]*" + SECRET_KEYS + r"[\w:.-]*)(?:\s[^>]*)?>)([^<]+)(</\2\s*>)"
)
URL_RE = re.compile(
    r"(?i)\b((?:https?|ftps?|wss?|sftp|ssh))://"
    r"(?:([^\s/@:\"'<>]+)(?::([^\s/@\"'<>]*))?@)?"
    r"([^\s/:?#\"'<>@]+)(:\d+)?([^\s\"'<>]*)"
)
QUERY_RE = re.compile(
    r"(?i)([?&;][^=&#\s]*?(?:key|sig|code|auth|session|sid|otp|pass)[^=&#\s]*=)([^&#\s]*)"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
UNC_RE = re.compile(r"(?<![\\\w])\\\\([A-Za-z0-9._-]+)(?=\\)")
PROFILE_RE = re.compile(r"(?i)([A-Z]:\\Users\\|/home/|/Users/)([^\\/\s\"'<>|]+)")
MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
IPV6_RE = re.compile(r"\b(?:[A-Fa-f0-9]{1,4}:){7}[A-Fa-f0-9]{1,4}\b")
IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"
)
DOMAIN_RE = re.compile(
    r"(?<![\w.-])(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+(?:" + TLDS + r")\b(?![\w-])"
)
TOKEN_RE = re.compile(
    r"\b(?=[A-Za-z0-9+_-]*\d)(?=[A-Za-z0-9+_-]*[A-Za-z])[A-Za-z0-9+_-]{32,}={0,2}"
)

EXTRA_RULES = [  # (category, regex); group 1 is kept, group 2 is masked
    ("SECRET", re.compile(r"(?i)((?<![?&\w@])(?:password|pwd)\s*=[ \t]*)([^;\"'\r\n]+)(?=;)")),
    ("SECRET", re.compile(r"(?i)(\bkey\s*=\s*\"[^\"\r\n]*" + SECRET_KEYS + r"[^\"\r\n]*\"\s+value\s*=\s*\")([^\"\r\n]+)")),
    ("SECRET", re.compile(r"(\b(?:sqlcmd|bcp|osql)\b[^\r\n]*?\s-P\s*)(\"[^\"\r\n]*\"|\S+)")),
    ("SECRET", re.compile(r"(\bNetworkCredential\s*\(\s*[^,\r\n]+,\s*\")([^\"\r\n]+)")),
    # "password is X" / "Pass: X"
    ("SECRET", re.compile(r"(?i)(\b(?:password|passwd|pwd|pass)\b[ \t]*(?:is\b|:|-)[ \t]*)(?![@\[\"'])((?=\S*[\d@#$!%^&*])\S{4,})")),
    # password word on one line, the value alone on the next
    ("SECRET", re.compile(r"(?i)(\b(?:password|passwd|pwd|pass)\b[^\r\n]*\n\s*)(?![@\[#])(?!\w+=)(?!\S*\[[A-Z]+_\d)((?=\S*\d)(?=\S*[A-Za-z@#$!%^&*])\S{4,})(?=[ \t]*$)", re.M)),
    ("CNIC", re.compile(r"()\b(\d{5}-\d{7}-\d)\b")),
    ("PHONE", re.compile(r"()(?<![\w+])((?:\+92|0092|0)[ -]?3\d{2}[ -]?\d{7})\b")),
    ("IBAN", re.compile(r"()\b(PK\d{2}[A-Z]{4}\d{16})\b")),
    ("STRN", re.compile(r"()\b(\d{2}-\d{2}-\d{4}-\d{3}-\d{2})\b")),
    ("STRN", re.compile(r"(?i)(STRN\w*[\]\"']?\s*[=:>]\s*N?[\"']?)(\d{13})\b")),
    # CNIC typed without dashes
    ("CNIC", re.compile(r"()(?<![\w.+-])([1-7]\d{12})(?![\w-])(?!\.\d)")),
    ("CONTAINER", re.compile(r"()\b([A-Z]{3}[UJZ][ -]?\d{7})\b")),
    # quoted trader names / addresses: ImporterName = '...'
    ("NAME", re.compile(r"(?i)((?:consignee|consignor|importer|exporter|trader|declarant|owner)\w*?(?:name|address)\w*[\]\"']?\s*(?:=|:|\bLIKE\b)\s*N?[\"'])([^\"'\r\n]+)")),
]

# NTN (VARCHAR 7) is a bare value, so mask it only when the text mentions NTN
NTN_HINT_RE = re.compile(r"(?i)ntn")
NTN_RE = re.compile(r"(?<!\w)(?<!\d\.)(?:\d{7}|[A-Z]\d{6})(?:-\d)?(?!\w)(?!\.\d)")

def resource_path(relative_path):
    # Bundled files (icon) live in PyInstaller's temp folder when frozen.
    return os.path.join(getattr(sys, "_MEIPASS", BASE_DIR), relative_path)
    

class Sanitizer:
    def __init__(self):
        self.rev = {}      # "[HOST_1]" -> original
        self.fwd = {}      # (category, original) -> "[HOST_1]"
        self.counts = {}
        self.stats = {}
        self.irreversible = False
        self.o = {}

    # ---- mapping ---------------------------------------------------------
    def reset(self):
        self.rev, self.fwd, self.counts, self.stats = {}, {}, {}, {}

    def load_map(self, data):
        for p, v in data.items():
            m = re.fullmatch(r"\[([A-Z]+)_(\d+)\]", p)
            if m and isinstance(v, str):
                cat, n = m.group(1), int(m.group(2))
                self.rev[p] = v
                self.fwd[(cat, v)] = p
                self.counts[cat] = max(self.counts.get(cat, 0), n)

    def restore(self, text):
        unknown = set()
        for _ in range(5):  # nested placeholders (e.g. host containing a custom term)
            def repl(m):
                p = m.group(0)
                if p in self.rev:
                    return self.rev[p]
                unknown.add(p)
                return p
            new = PLACEHOLDER_RE.sub(repl, text)
            if new == text:
                break
            text = new
        return text, sorted(unknown)

    # ---- helpers ---------------------------------------------------------
    def ph(self, cat, value):
        self.stats[cat] = self.stats.get(cat, 0) + 1
        if self.irreversible:
            return "xxx"
        key = (cat, value)
        p = self.fwd.get(key)
        if p is None:
            n = self.counts.get(cat, 0) + 1
            self.counts[cat] = n
            p = f"[{cat}_{n}]"
            self.fwd[key] = p
            self.rev[p] = value
        return p

    @staticmethod
    def _masked(v):
        v = v.strip().strip("\"'")
        return (not v) or v.lower() in SKIP_VALUES or v == "xxx" or bool(FULL_PH_RE.fullmatch(v))

    # ---- callbacks -------------------------------------------------------
    def _header(self, m):
        name, sep, val = m.groups()
        scheme = ""
        parts = val.strip().split(None, 1)
        if name.lower().endswith("authorization") and len(parts) == 2 and parts[0].lower() in AUTH_SCHEMES:
            scheme, val = parts[0] + " ", parts[1]
        if self._masked(val):
            return m.group(0)
        return f"{name}{sep}{scheme}{self.ph('SECRET', val.strip())}"

    def _hosthdr(self, m):
        name, sep, host, port = m.groups()
        if not self.o["hosts"] or host.lower() in SAFE_HOSTS or self._masked(host):
            return m.group(0)
        return f"{name}{sep}{self.ph('HOST', host)}{port or ''}"

    def _curl_u(self, m):
        if self._masked(m.group(2)):
            return m.group(0)
        return m.group(1) + self.ph("CREDS", m.group(2))

    def _conn(self, m):
        key, sep, val = m.groups()
        if self._masked(val):
            return m.group(0)
        k = key.lower()
        if k in ("user id", "uid", "user name", "username"):
            cat = "USER"
        elif k in ("initial catalog", "database"):
            cat = "DB"
        else:
            cat = "HOST"
            if not self.o["hosts"]:
                return m.group(0)
        return f"{key}{sep}{self.ph(cat, val.strip())}"

    def _kv(self, m):
        prefix, val = m.groups()
        if val[:2] in ("N'", "n'"):  # SQL unicode literal
            prefix, val = prefix + val[0], val[1:]
        if self._masked(val):
            return m.group(0)
        q = val[0] if val[0] in "\"'" else ""
        return prefix + q + self.ph("SECRET", val.strip("\"'")) + q

    def _extra(self, cat):
        def cb(m):
            if self._masked(m.group(2)):
                return m.group(0)
            return m.group(1) + self.ph(cat, m.group(2))
        return cb

    def _xml(self, m):
        open_tag, _name, val, close = m.groups()
        if self._masked(val):
            return m.group(0)
        return open_tag + self.ph("SECRET", val.strip()) + close

    def _query(self, m):
        if self._masked(m.group(2)):
            return m.group(0)
        return m.group(1) + self.ph("SECRET", m.group(2))

    def _url(self, m):
        scheme, user, pw, host, port, rest = m.groups()
        out = scheme + "://"
        if user is not None:
            out += user if self._masked(user) else self.ph("USER", user)
            if pw is not None:
                out += ":" + (pw if self._masked(pw) else self.ph("SECRET", pw))
            out += "@"
        is_ip = bool(IPV4_RE.fullmatch(host))
        do_mask = self.o["ips"] if is_ip else self.o["hosts"]
        if do_mask and host.lower() not in SAFE_HOSTS and not self._masked(host):
            out += self.ph("IP" if is_ip else "HOST", host)
        else:
            out += host
        out += port or ""
        rest = QUERY_RE.sub(self._query, rest)
        if self.o["paths"]:
            mm = re.match(r"(/[^?#]*)(.*)", rest, re.S)
            if mm and len(mm.group(1)) > 1 and not self._masked(mm.group(1)[1:]):
                rest = "/" + self.ph("PATH", mm.group(1)[1:]) + mm.group(2)
        return out + rest

    def _simple(self, cat, safe=SAFE_HOSTS):
        def cb(m):
            v = m.group(0)
            if v.lower() in safe or self._masked(v):
                return v
            return self.ph(cat, v)
        return cb

    # ---- main ------------------------------------------------------------
    def sanitize(self, text, opts, irreversible):
        self.o, self.irreversible, self.stats = opts, irreversible, {}

        for term in sorted(opts.get("custom", []), key=len, reverse=True):
            text = re.sub(re.escape(term), lambda m: self.ph("CUSTOM", m.group(0)), text, flags=re.I)

        text = PEM_RE.sub(lambda m: self.ph("KEY", m.group(0)), text)
        text = HEADER_RE.sub(self._header, text)
        text = HOSTHDR_RE.sub(self._hosthdr, text)
        text = CURL_U_RE.sub(self._curl_u, text)
        text = JWT_RE.sub(lambda m: self.ph("TOKEN", m.group(0)), text)
        for cat, rx in EXTRA_RULES:
            text = rx.sub(self._extra(cat), text)
        if NTN_HINT_RE.search(text):
            text = NTN_RE.sub(self._simple("NTN", set()), text)
        text = CONN_RE.sub(self._conn, text)
        text = KV_RE.sub(self._kv, text)
        text = XML_RE.sub(self._xml, text)
        text = URL_RE.sub(self._url, text)

        if opts["emails"]:
            text = EMAIL_RE.sub(self._simple("EMAIL", set()), text)

        text = UNC_RE.sub(
            lambda m: "\\\\" + (m.group(1) if self._masked(m.group(1)) else self.ph("HOST", m.group(1))), text
        )
        text = PROFILE_RE.sub(
            lambda m: m.group(0)
            if m.group(2).lower() in ("public", "default", "all users") or self._masked(m.group(2))
            else m.group(1) + self.ph("USER", m.group(2)),
            text,
        )
        text = MAC_RE.sub(self._simple("MAC", set()), text)
        if opts["ips"]:
            text = IPV6_RE.sub(self._simple("IP", set()), text)
            text = IPV4_RE.sub(self._simple("IP"), text)
        if opts["hosts"]:
            text = DOMAIN_RE.sub(self._simple("HOST"), text)

        text = TOKEN_RE.sub(self._simple("TOKEN", set()), text)
        return text

    def summary(self):
        if not self.stats:
            return "Nothing sensitive detected."
        total = sum(self.stats.values())
        parts = ", ".join(f"{k} x{v}" for k, v in sorted(self.stats.items()))
        return f"Masked {total} item(s): {parts}"


# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
DEFAULT_CFG = {
    "custom_terms": "",
    "mask_hosts": True,
    "mask_ips": True,
    "mask_emails": True,
    "mask_paths": False,
    "reversible": True,
    "highlight_diff": True,
}


def load_config():
    cfg = dict(DEFAULT_CFG)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k, default in DEFAULT_CFG.items():
                if k in data and isinstance(data[k], type(default)):
                    cfg[k] = data[k]
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        try:
            os.replace(CONFIG_FILE, CONFIG_FILE + ".bad")
        except OSError:
            pass
    return cfg


def save_config(cfg):
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4, ensure_ascii=False)
    os.replace(tmp, CONFIG_FILE)


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        self.san = Sanitizer()
        self._last_clip = None

        root.title(APP_TITLE)
        self._center(root, 1100, 700)

        self.custom_var = tk.StringVar(value=self.cfg["custom_terms"])
        self.hosts_var = tk.BooleanVar(value=self.cfg["mask_hosts"])
        self.ips_var = tk.BooleanVar(value=self.cfg["mask_ips"])
        self.emails_var = tk.BooleanVar(value=self.cfg["mask_emails"])
        self.paths_var = tk.BooleanVar(value=self.cfg["mask_paths"])
        self.reversible_var = tk.BooleanVar(value=self.cfg["reversible"])
        self.highlight_var = tk.BooleanVar(value=self.cfg["highlight_diff"])
        self.highlight_var.trace_add("write", lambda *a: self._highlight(self.out_box))
        self.watch_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Paste text on the left and click Sanitize.")

        self._build_ui()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(CLIP_POLL_MS, self._poll_clipboard)

    @staticmethod
    def _center(root, width, height):
        root.update_idletasks()
        x = (root.winfo_screenwidth() // 2) - (width // 2)
        y = (root.winfo_screenheight() // 2) - (height // 2)
        root.geometry(f"{width}x{height}+{x}+{y}")

    # ---- layout ----------------------------------------------------------
    def _build_ui(self):
        label_font = ("Calibri", 11)
        top = tk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=(10, 4))
        top.columnconfigure(1, weight=1)

        tk.Label(top, text="Always mask:", font=label_font).grid(row=0, column=0, sticky="w")
        tk.Entry(top, textvariable=self.custom_var, font=label_font).grid(row=0, column=1, sticky="ew", padx=5)
        tk.Label(top, text="company / server / project names; separate with ;", font=("Calibri", 9), fg="gray40").grid(
            row=0, column=2, sticky="w"
        )

        opts = tk.Frame(top)
        opts.grid(row=1, column=0, columnspan=3, sticky="w", pady=4)
        for text, var in (
            ("Hosts / domains", self.hosts_var),
            ("IPs", self.ips_var),
            ("Emails", self.emails_var),
            ("URL paths", self.paths_var),
            ("Highlight changes", self.highlight_var),
            ("Reversible (placeholders). Untick for plain xxx", self.reversible_var),
        ):
            tk.Checkbutton(opts, text=text, variable=var, font=("Calibri", 10)).pack(side="left", padx=(0, 12))
        tk.Checkbutton(
            opts,
            text="Watch clipboard (auto-sanitize anything I copy)",
            variable=self.watch_var,
            command=self.on_watch_toggle,
            font=("Calibri", 10, "bold"),
            fg="#A71D2A",
        ).pack(side="left", padx=(12, 0))

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=10, pady=4)

        # Tab 1: sanitize
        t1 = tk.Frame(nb)
        nb.add(t1, text="  Sanitize (before sending)  ")
        self.in_box, self.out_box = self._pane_pair(t1, "Original (paste here)", "Sanitized (safe to send)")
        self.out_box.tag_configure("diff", background="#FFF3A3", foreground="#8A1C1C")
        b1 = tk.Frame(t1)
        b1.grid(row=1, column=0, columnspan=2, pady=6)
        self._btn(b1, "Sanitize  >", self.sanitize_clicked, "#28a745", "#218838", bold=True)
        self._btn(b1, "Paste && Sanitize && Copy", self.paste_sanitize_copy, "#28a745", "#218838")
        self._btn(b1, "Copy Sanitized", lambda: self._copy(self.out_box), "#87CEEB", "#6BB9DC", dark=True)
        self._btn(b1, "Clear", lambda: self._clear(self.in_box, self.out_box), "#FFD8A8", "#F5C48A", dark=True)
        self._btn(b1, "Save Mapping", self.save_mapping, "#1E7B34", "#17632A")
        self._btn(b1, "Load Mapping", self.load_mapping, "#1E7B34", "#17632A")
        self._btn(b1, "Reset Mapping", self.reset_mapping, "#A71D2A", "#8B1722")

        # Tab 2: restore
        t2 = tk.Frame(nb)
        nb.add(t2, text="  Restore (AI reply)  ")
        self.ai_box, self.restored_box = self._pane_pair(t2, "AI response (paste here)", "Restored with real values")
        b2 = tk.Frame(t2)
        b2.grid(row=1, column=0, columnspan=2, pady=6)
        self._btn(b2, "Restore Originals  >", self.restore_clicked, "#28a745", "#218838", bold=True)
        self._btn(b2, "Paste && Restore", self.paste_restore, "#28a745", "#218838")
        self._btn(b2, "Copy Restored", lambda: self._copy(self.restored_box), "#87CEEB", "#6BB9DC", dark=True)
        self._btn(b2, "Clear", lambda: self._clear(self.ai_box, self.restored_box), "#FFD8A8", "#F5C48A", dark=True)

        tk.Label(self.root, textvariable=self.status_var, anchor="w", font=("Calibri", 10), fg="gray25").pack(
            fill="x", padx=12, pady=(0, 8)
        )

    def _pane_pair(self, parent, left_title, right_title):
        parent.columnconfigure(0, weight=1)
        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)
        boxes = []
        for col, title in enumerate((left_title, right_title)):
            f = tk.Frame(parent)
            f.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
            tk.Label(f, text=title, font=("Calibri", 11, "bold")).pack(anchor="w")
            box = ScrolledText(f, font=("Consolas", 9), wrap="none")
            box.pack(fill="both", expand=True)
            boxes.append(box)
        return boxes

    @staticmethod
    def _btn(parent, text, cmd, bg, active, bold=False, dark=False):
        tk.Button(
            parent,
            text=text.replace("&&", "&"),
            command=cmd,
            bg=bg,
            fg="black" if dark else "white",
            activebackground=active,
            activeforeground="black" if dark else "white",
            font=("Calibri", 10, "bold" if bold else "normal"),
            padx=10,
            pady=3,
        ).pack(side="left", padx=4)

    # ---- helpers ---------------------------------------------------------
    @staticmethod
    def _get(box):
        return box.get("1.0", "end-1c")

    @staticmethod
    def _set(box, text):
        box.delete("1.0", "end")
        box.insert("1.0", text)

    def _clear(self, *boxes):
        for b in boxes:
            b.delete("1.0", "end")

    def _highlight(self, box):
        box.tag_remove("diff", "1.0", "end")
        if not self.highlight_var.get():
            return
        for m in HILITE_RE.finditer(self._get(box)):
            box.tag_add("diff", f"1.0+{m.start()}c", f"1.0+{m.end()}c")        

    def _copy(self, box):
        self.root.clipboard_clear()
        self.root.clipboard_append(self._get(box))
        self.root.update()
        self._last_clip = self._get(box)
        self.status_var.set("Copied to clipboard.")

    def _options(self):
        custom = [t.strip() for t in re.split(r"[;,\n]+", self.custom_var.get()) if t.strip()]
        return {
            "custom": custom,
            "hosts": self.hosts_var.get(),
            "ips": self.ips_var.get(),
            "emails": self.emails_var.get(),
            "paths": self.paths_var.get(),
        }

    def _run_sanitize(self, text):
        out = self.san.sanitize(text, self._options(), not self.reversible_var.get())
        self.save_settings()
        return out

    def save_settings(self):
        self.cfg.update(
            custom_terms=self.custom_var.get().strip(),
            mask_hosts=self.hosts_var.get(),
            mask_ips=self.ips_var.get(),
            mask_emails=self.emails_var.get(),
            mask_paths=self.paths_var.get(),
            reversible=self.reversible_var.get(),
            highlight_diff=self.highlight_var.get(),
        )
        try:
            save_config(self.cfg)
        except OSError as ex:
            self.status_var.set(f"WARNING: could not save config: {ex}")

    # ---- actions ---------------------------------------------------------
    def sanitize_clicked(self):
        text = self._get(self.in_box)
        if not text.strip():
            return
        self._set(self.out_box, self._run_sanitize(text))
        self._highlight(self.out_box)
        self.status_var.set(self.san.summary() + "  - always skim the result before sending.")

    def paste_sanitize_copy(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            messagebox.showinfo("Clipboard", "Clipboard is empty or not text.")
            return
        self._set(self.in_box, text)
        out = self._run_sanitize(text)
        self._set(self.out_box, out)
        self._highlight(self.out_box)
        self._copy(self.out_box)
        self.status_var.set(self.san.summary() + "  - sanitized text is now on your clipboard.")

    def restore_clicked(self):
        text = self._get(self.ai_box)
        if not text.strip():
            return
        if not self.san.rev:
            messagebox.showinfo("Restore", "No mapping in memory. Sanitize something first or load a saved mapping.")
            return
        out, unknown = self.san.restore(text)
        self._set(self.restored_box, out)
        msg = "Restored."
        if unknown:
            msg += f" Unknown placeholders left as-is: {', '.join(unknown)}"
        self.status_var.set(msg)

    def paste_restore(self):
        try:
            self._set(self.ai_box, self.root.clipboard_get())
        except tk.TclError:
            messagebox.showinfo("Clipboard", "Clipboard is empty or not text.")
            return
        self.restore_clicked()

    def save_mapping(self):
        if not self.san.rev:
            messagebox.showinfo("Mapping", "Nothing to save yet.")
            return
        if not messagebox.askokcancel(
            "Save Mapping",
            "The mapping file contains your REAL secrets in plain text.\n"
            "Keep it local, never send it to an AI, and delete it when done.",
        ):
            return
        path = filedialog.asksaveasfilename(
            title="Save mapping", defaultextension=".json", initialfile="sanitizer_map.json", initialdir=BASE_DIR
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.san.rev, f, indent=2, ensure_ascii=False)
            self.status_var.set(f"Mapping saved: {path}")

    def load_mapping(self):
        path = filedialog.askopenfilename(title="Load mapping", filetypes=[("JSON", "*.json"), ("All", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.san.load_map(data)
            self.status_var.set(f"Mapping loaded: {len(self.san.rev)} entries in memory.")
        except (OSError, ValueError) as ex:
            messagebox.showerror("Mapping", f"Could not load mapping:\n\n{ex}")

    def reset_mapping(self):
        if messagebox.askyesno("Reset Mapping", "Forget all placeholder mappings? Old AI replies can no longer be restored."):
            self.san.reset()
            self.status_var.set("Mapping cleared.")

    # ---- clipboard watcher ----------------------------------------------
    def on_watch_toggle(self):
        if self.watch_var.get():
            try:
                self._last_clip = self.root.clipboard_get()  # ignore what is already copied
            except tk.TclError:
                self._last_clip = None
            self.status_var.set("Clipboard watch ON: new copied text is replaced with its sanitized version.")
        else:
            self.status_var.set("Clipboard watch OFF.")

    def _poll_clipboard(self):
        try:
            if self.watch_var.get():
                try:
                    clip = self.root.clipboard_get()
                except tk.TclError:
                    clip = None
                if clip and clip != self._last_clip:
                    out = self._run_sanitize(clip)
                    self._set(self.in_box, clip)
                    self._set(self.out_box, out)
                    self._highlight(self.out_box)
                    if out != clip:
                        self.root.clipboard_clear()
                        self.root.clipboard_append(out)
                        self.root.update()
                    self._last_clip = out
                    self.status_var.set("Clipboard: " + self.san.summary())
        finally:
            self.root.after(CLIP_POLL_MS, self._poll_clipboard)

    def on_close(self):
        self.save_settings()
        self.root.destroy()

class PlusApp(App):
    """Adds the summary card, edit shortcuts and history."""

    def _build_ui(self):
        super()._build_ui()
        nb = next(w for w in self.root.winfo_children() if isinstance(w, ttk.Notebook))
        self.nb = nb

        # ---- summary card (badge at top right) ----
        card = tk.Frame(self.root, bg="white", highlightthickness=1, highlightbackground="#cbd5e1")
        card.pack(fill="x", padx=10, pady=(2, 4), before=nb)
        head = tk.Frame(card, bg="white")
        head.pack(fill="x", padx=12, pady=(6, 0))
        tk.Label(head, text="Sanitize summary", font=("Segoe UI Semibold", 10), bg="white").pack(side="left")
        self.badge = tk.Label(head, font=("Segoe UI Semibold", 9), padx=8, pady=1)
        self.badge.pack(side="right")
        self.counts_bar = tk.Frame(card, bg="white")
        self.counts_bar.pack(fill="x", padx=4, pady=(2, 6))
        self._show_summary(None)

        # ---- shortcuts ----
        for box in (self.in_box, self.out_box, self.ai_box, self.restored_box):
            box.config(undo=True, maxundo=-1)
            self._bind_keys(box)

        # ---- history tab ----
        self.history = self._load_history()
        tab = tk.Frame(nb)
        nb.add(tab, text="  History  ")
        bar = tk.Frame(tab)
        bar.pack(side="bottom", pady=6)
        self._btn(bar, "Open Selected", self.open_history, "#28a745", "#218838", bold=True)
        self._btn(bar, "Clear History", self.clear_history, "#A71D2A", "#8B1722")
        self.tree = ttk.Treeview(tab, columns=("time", "count", "preview"), show="headings")
        for col, text, width in (("time", "Time", 150), ("count", "Masked", 80), ("preview", "Sanitized text", 700)):
            self.tree.heading(col, text=text, anchor="w")
            self.tree.column(col, width=width, anchor="w", stretch=col == "preview")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.tree.bind("<Double-1>", lambda _e: self.open_history())
        self.tree.bind("<Return>", lambda _e: self.open_history())
        self._fill_history()

    # ---- summary ----
    def _show_summary(self, stats):
        total = sum((stats or {}).values())
        if stats is None:
            text, fg, bg = "Not run yet", "#6b7280", "#f1f5f9"
        elif total:
            text, fg, bg = f"\u2714 {total} item(s) masked", "#15803d", "#dcfce7"
        else:
            text, fg, bg = "\u26a0 Nothing masked", "#b45309", "#fef3c7"
        self.badge.config(text=text, fg=fg, bg=bg)
        for w in self.counts_bar.winfo_children():
            w.destroy()
        for title, number in [("Total", total)] + sorted((stats or {}).items()):
            item = tk.Frame(self.counts_bar, bg="white")
            item.pack(side="left", padx=10)
            tk.Label(item, text=number, font=("Segoe UI Semibold", 13), bg="white",
                     fg="#2563eb" if number else "#1f2d3d").pack(anchor="w")
            tk.Label(item, text=title, font=("Segoe UI", 9), bg="white", fg="#6b7280").pack(anchor="w")

    # ---- shortcuts ----
    def _bind_keys(self, box):
        def undo_redo(action):
            try:
                action()
            except tk.TclError:
                pass  # nothing left to undo / redo
            self._highlight(box)

        def select_all():
            box.tag_add("sel", "1.0", "end-1c")

        keys = {
            "c": lambda: box.event_generate("<<Copy>>"),
            "x": lambda: box.event_generate("<<Cut>>"),
            "v": lambda: box.event_generate("<<Paste>>"),
            "z": lambda: undo_redo(box.edit_undo),
            "y": lambda: undo_redo(box.edit_redo),
            "a": select_all,
        }
        for key, action in keys.items():
            for k in (key, key.upper()):  # upper case = Caps Lock on
                box.bind(f"<Control-{k}>", lambda _e, a=action: (a(), "break")[1])
        box.bind("<<Copy>>", lambda _e: self._own_copy(box, cut=False))
        box.bind("<<Cut>>", lambda _e: self._own_copy(box, cut=True))

    def _own_copy(self, box, cut):
        """Copies made inside this app must not be re-sanitized by the clipboard watcher."""
        if box.tag_ranges("sel"):
            text = box.get("sel.first", "sel.last")
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self._last_clip = text
            if cut:
                box.delete("sel.first", "sel.last")
        return "break"

    @staticmethod
    def _set(box, text):
        """Replace the content as ONE undo step."""
        box.config(autoseparators=False)
        box.edit_separator()
        box.delete("1.0", "end")
        box.insert("1.0", text)
        box.edit_separator()
        box.config(autoseparators=True)

    def _clear(self, *boxes):
        for b in boxes:
            self._set(b, "")
        if self.in_box in boxes:
            self._show_summary(None)

    # ---- history ----
    def _run_sanitize(self, text):
        out = super()._run_sanitize(text)
        self._show_summary(self.san.stats)
        if self.san.stats and not (self.history and self.history[0]["output"] == out):
            self.history.insert(0, {"time": time.strftime("%d-%b-%Y %H:%M:%S"), "output": out,
                                    "stats": dict(self.san.stats), "original": text})
            del self.history[MAX_HISTORY:]
            self._save_history()
            self._fill_history()
        return out

    @staticmethod
    def _load_history():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return [h for h in data if isinstance(h, dict) and {"time", "output", "stats"} <= h.keys()]
        except (OSError, ValueError, TypeError):
            return []

    def _save_history(self):
        # "original" holds real secrets, so it stays in memory and is never written to disk
        safe = [{k: v for k, v in h.items() if k != "original"} for h in self.history]
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(safe, f, indent=2, ensure_ascii=False)
        except OSError as ex:
            self.status_var.set(f"WARNING: could not save history: {ex}")

    def _fill_history(self):
        self.tree.delete(*self.tree.get_children())
        for i, h in enumerate(self.history):
            self.tree.insert("", "end", iid=str(i), values=(
                h["time"], sum(h["stats"].values()), " ".join(h["output"].split())[:150]))

    def open_history(self):
        sel = self.tree.selection()
        if not sel:
            return
        h = self.history[int(sel[0])]
        self._set(self.in_box, h.get("original", ""))
        self._set(self.out_box, h["output"])
        self._highlight(self.out_box)
        self._show_summary(h["stats"])
        self.nb.select(0)
        self.status_var.set("Loaded from history." if "original" in h
                            else "Loaded sanitized text only (originals are not kept after closing).")

    def clear_history(self):
        if messagebox.askyesno("Clear History", "Delete all sanitize history?"):
            self.history = []
            self._save_history()
            self._fill_history()

# Paste this block ABOVE "def main():" (below PlusApp) and change  PlusApp(root)  to  ThemedApp(root)
FONT = "Segoe UI"
COLOR_BG, COLOR_TEXT, COLOR_BORDER = "#eef1f5", "#1f2d3d", "#cbd5e1"
COLOR_ACCENT, COLOR_CHECK = "#2563eb", "#6366f1"
BUTTON_COLORS = {  # old colour -> (new colour, hover)
    "#28a745": ("#16a34a", "#138f41"), "#87CEEB": ("#2563eb", "#2057cf"),
    "#FFD8A8": ("#ea580c", "#ce4d0b"), "#1E7B34": ("#0d9488", "#0b8278"),
    "#A71D2A": ("#dc2626", "#c12121"),
}


class ModernCheck(tk.Frame):
    """Rounded checkbox from the SP generator."""
    S = 18

    def __init__(self, parent, text, variable, command=None, fg=COLOR_TEXT, bold=False):
        super().__init__(parent, bg=COLOR_BG, cursor="hand2")
        self.variable, self.command, self.hover = variable, command, False
        self.canvas = tk.Canvas(self, width=self.S, height=self.S, bg=COLOR_BG, highlightthickness=0)
        self.canvas.pack(side="left")
        label = tk.Label(self, text=text, font=(FONT, 9, "bold" if bold else "normal"), bg=COLOR_BG, fg=fg)
        label.pack(side="left", padx=(6, 0))
        for w in (self, self.canvas, label):
            w.bind("<Button-1>", self._toggle)
            w.bind("<Enter>", lambda _e: self._set_hover(True))
            w.bind("<Leave>", lambda _e: self._set_hover(False))
        variable.trace_add("write", self._draw)
        self._draw()

    def _set_hover(self, state):
        self.hover = state
        self._draw()

    def _toggle(self, _e=None):
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()

    def _draw(self, *_):
        c, s, r = self.canvas, self.S, 5
        c.delete("all")
        on = bool(self.variable.get())
        x1, y1, x2, y2 = 2, 2, s - 2, s - 2
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        c.create_polygon(pts, smooth=True, width=2, fill=COLOR_CHECK if on else "white",
                         outline=COLOR_CHECK if on else ("#a5b4fc" if self.hover else "#d5d9e6"))
        if on:
            c.create_line(s * .28, s * .52, s * .43, s * .67, s * .73, s * .33,
                          fill="white", width=2, capstyle="round", joinstyle="round")

class ThemedApp(PlusApp):
    """SP generator look, and history opens in the Restore tab."""

    def _build_ui(self):
        super()._build_ui()

        buttons, pending = [], [self.root]
        while pending:
            w = pending.pop()
            pending.extend(w.winfo_children())
            if isinstance(w, tk.Button):
                buttons.append(w)
        for b in buttons:
            if b.cget("text") == "Clear":
                self._btn(b.master, "Clear All", self.clear_all, "#FFD8A8", "#F5C48A")
            elif b.cget("text") == "Clear History":
                self._btn(b.master, "Delete Selected", self.delete_history, "#A71D2A", "#8B1722")
                self._btn(b.master, "Undo Delete", self.undo_delete, "#1E7B34", "#17632A")
        self.deleted = []
        self.tree.bind("<Delete>", lambda _e: self.delete_history())
        for key in ("<Control-z>", "<Control-Z>"):
            self.tree.bind(key, lambda _e: self.undo_delete())

        self._apply_theme()
        self._sync_panes(self.in_box, self.out_box)
        self._sync_panes(self.ai_box, self.restored_box)

    def clear_all(self):
        """Empties all four boxes. Mapping and history are kept."""
        self._clear(self.in_box, self.out_box, self.ai_box, self.restored_box)
        self.status_var.set("Sanitize and Restore tabs cleared.")

    def delete_history(self):
        selected = {int(i) for i in self.tree.selection()}
        if not selected:
            self.status_var.set("Select one or more history rows first.")
        elif messagebox.askyesno("Delete History", f"Delete {len(selected)} selected item(s)?"):
            self._remove(selected)

    def clear_history(self):
        if self.history and messagebox.askyesno("Clear History", "Delete all sanitize history?"):
            self._remove(set(range(len(self.history))))

    def _remove(self, indexes):
        self.deleted.append([h for i, h in enumerate(self.history) if i in indexes])
        self.history = [h for i, h in enumerate(self.history) if i not in indexes]
        self._save_history()
        self._fill_history()
        self.status_var.set(f"Deleted {len(indexes)} item(s). Use Undo Delete to bring them back.")

    def undo_delete(self):
        if not self.deleted:
            self.status_var.set("Nothing to undo.")
            return
        self.history += self.deleted.pop()
        self.history.sort(key=lambda h: time.strptime(h["time"], "%d-%b-%Y %H:%M:%S"), reverse=True)
        del self.history[MAX_HISTORY:]
        self._save_history()
        self._fill_history()
        self.status_var.set("Delete undone.")

    # ---- look ------------------------------------------------------------
    def _apply_theme(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=COLOR_BG, borderwidth=0)
        style.configure("TNotebook.Tab", font=(FONT, 10, "bold"), padding=(14, 5),
                        background="#dbe2ea", foreground="#6b7280", borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", "white")],
                  foreground=[("selected", COLOR_ACCENT)], expand=[("selected", [0, 0, 0, 0])])
        style.configure("TScrollbar", background=COLOR_BORDER, troughcolor=COLOR_BG, bordercolor=COLOR_BG,
                        lightcolor=COLOR_BORDER, darkcolor=COLOR_BORDER, arrowcolor="#6b7280")
        style.configure("Treeview", font=(FONT, 10), rowheight=24, background="#fafbfc",
                        fieldbackground="#fafbfc", foreground=COLOR_TEXT)
        style.configure("Treeview.Heading", font=(FONT, 10, "bold"))
        self.root.configure(bg=COLOR_BG)

        variables = {str(v): v for v in (self.hosts_var, self.ips_var, self.emails_var, self.paths_var,
                                         self.highlight_var, self.reversible_var, self.watch_var)}
        pending = list(self.root.winfo_children())
        while pending:
            w = pending.pop()
            pending.extend(w.winfo_children())
            if isinstance(w, tk.Checkbutton):
                var = variables[str(w.cget("variable"))]
                watch = var is self.watch_var
                new = ModernCheck(w.master, w.cget("text"), var, self.on_watch_toggle if watch else None,
                                  "#dc2626" if watch else COLOR_TEXT, watch)
                info = w.pack_info()
                new.pack(before=w, side=info["side"], padx=info["padx"])
                w.destroy()
            elif isinstance(w, tk.Button):
                bg, hover = BUTTON_COLORS.get(w.cget("bg"), (COLOR_ACCENT, "#2057cf"))
                w.config(bg=bg, fg="white", activebackground=hover, activeforeground="white", relief="flat",
                         bd=0, font=(FONT, 9, "bold"), padx=14, pady=6, cursor="hand2")
                w.bind("<Enter>", lambda _e, b=w, c=hover: b.config(bg=c))
                w.bind("<Leave>", lambda _e, b=w, c=bg: b.config(bg=c))
            elif isinstance(w, tk.Text):
                w.config(font=("Consolas", 10), bg="#fafbfc", fg=COLOR_TEXT, relief="flat", bd=0,
                         highlightthickness=1, highlightbackground=COLOR_BORDER,
                         highlightcolor=COLOR_ACCENT, selectbackground="#bfdbfe", padx=8, pady=8)
                w.vbar.pack_forget()
                sb = ttk.Scrollbar(w.frame, orient="vertical", command=w.yview)
                sb.pack(side="right", fill="y")
                w.config(yscrollcommand=sb.set)
            elif isinstance(w, tk.Entry):
                w.config(font=(FONT, 10), relief="flat", bd=0, highlightthickness=1,
                         highlightbackground=COLOR_BORDER, highlightcolor=COLOR_ACCENT)
                w.grid_configure(ipady=4)
            elif isinstance(w, (tk.Frame, tk.Label)) and not isinstance(w, ModernCheck):
                # leave the white summary card and its badge as they are
                if w is not self.badge and w.cget("bg") != "white":
                    w.config(bg=COLOR_BG)
                    if isinstance(w, tk.Label):
                        w.config(font=(FONT, 9, "bold" if "bold" in str(w.cget("font")) else "normal"))
        self.ai_box.tag_configure("diff", background="#FFF3A3", foreground="#8A1C1C")

    # ---- history -> restore ----------------------------------------------
    def _run_sanitize(self, text):
        out = super()._run_sanitize(text)
        if self.san.stats and self.history and self.history[0]["output"] == out:
            used, todo = {}, PLACEHOLDER_RE.findall(out)
            while todo:  # includes placeholders nested inside values
                key = f"[{todo.pop()}]"
                if key in self.san.rev and key not in used:
                    used[key] = self.san.rev[key]
                    todo += PLACEHOLDER_RE.findall(used[key])
            self.history[0].update(original=text, map=used)
            self._save_history()
        return out

    def _save_history(self):
        safe = []
        for h in self.history:
            item = {k: v for k, v in h.items() if k not in ("original", "map")}
            if "map" in h:
                blob = win32crypt.CryptProtectData(json.dumps(h["map"]).encode(), None, None, None, None, 0)
                item["locked"] = base64.b64encode(blob).decode()
            safe.append(item)
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(safe, f, indent=2, ensure_ascii=False)
        except OSError as ex:
            self.status_var.set(f"WARNING: could not save history: {ex}")

    def _load_history(self):
        items = super()._load_history()
        for h in items:
            if "locked" in h:
                try:
                    blob = base64.b64decode(h["locked"])
                    h["map"] = json.loads(win32crypt.CryptUnprotectData(blob, None, None, None, 0)[1])
                    del h["locked"]
                except Exception:
                    pass  # saved by another Windows user or PC
        return items

    def open_history(self):
        sel = self.tree.selection()
        if not sel:
            return
        h = self.history[int(sel[0])]
        self._set(self.ai_box, h["output"])
        self._highlight(self.ai_box)
        restored = ""
        if not PLACEHOLDER_RE.search(h["output"]):
            msg = "Plain xxx masking cannot be restored."
        elif "map" in h:
            temp = Sanitizer()
            temp.rev = h["map"]
            restored, _unknown = temp.restore(h["output"])
            msg = "Restored from history."
        else:
            # never guess with the current mapping: the same placeholder may mean another value now
            msg = "From an earlier session: use Load Mapping, then click Restore Originals."
        self._set(self.restored_box, restored)
        self._show_summary(h["stats"])
        self.nb.select(1)
        self.status_var.set(msg)

    def __init__(self, root):
        super().__init__(root)
        seen = {}
        for h in self.history:
            for key, value in h.get("map", {}).items():
                seen.setdefault(key, set()).add(value)
        # load only keys that mean exactly one value, never guess
        self.san.load_map({k: next(iter(v)) for k, v in seen.items() if len(v) == 1})

        used = [p for h in self.history for p in PLACEHOLDER_RE.findall(h["output"])]
        used += [k.strip("[]") for k in seen]
        try:
            with open(COUNTER_FILE, "r", encoding="utf-8") as f:
                used += [f"{cat}_{n}" for cat, n in json.load(f).items()]
        except (OSError, ValueError):
            pass  # first run
        for item in used:
            cat, n = item.rsplit("_", 1)
            self.san.counts[cat] = max(self.san.counts.get(cat, 0), int(n))

    def save_settings(self):
        super().save_settings()
        try:
            with open(COUNTER_FILE, "w", encoding="utf-8") as f:
                json.dump(self.san.counts, f)  # numbers only, no secrets
        except OSError as ex:
            self.status_var.set(f"WARNING: could not save counters: {ex}")

    def reset_mapping(self):
        counts = dict(self.san.counts)
        super().reset_mapping()
        self.san.counts = counts  # never reuse a number

    def restore_clicked(self):
        text = self._get(self.ai_box)
        entry = next((h for h in self.history if h["output"].strip() == text.strip()), None)
        if entry and "map" in entry:
            temp = Sanitizer()
            temp.rev = entry["map"]
            self._set(self.restored_box, temp.restore(text)[0])
            self.status_var.set("Restored using this item's own mapping.")
            return
        if entry and not messagebox.askyesno(
                "No Saved Mapping",
                "This history item has no saved mapping, so the current one may insert WRONG values.\n\nContinue?",
                icon="warning", default="no"):
            return
        super().restore_clicked()

    def _sync_panes(self, left, right):
        from tkinter import font as tkfont
        boxes = (left, right)
        tab = left.frame.master.master
        for w in tab.grid_slaves(row=1):      # move the buttons down one row
            w.grid_configure(row=2)
        state = {"col": 0, "active": left}
        char = tkfont.Font(font=left.cget("font")).measure("0")

        def metrics():
            longest = max(len(line.expandtabs()) for b in boxes for line in self._get(b).split("\n"))
            visible = max(1, (min(b.winfo_width() for b in boxes) - 20) // char)
            return max(1, longest + 2), visible

        def scroll(col):                      # both panes go to the same character column
            longest, visible = metrics()
            state["col"] = max(0, min(int(col), longest - visible))
            for b in boxes:
                b.xview_moveto(0)
                b.xview_scroll(state["col"], "units")
            draw()

        def draw():
            longest, visible = metrics()
            if state["col"] > max(0, longest - visible):
                scroll(state["col"])
                return
            bar.set(state["col"] / longest, min(1.0, (state["col"] + visible) / longest))

        def command(action, value, unit=None):
            longest, visible = metrics()
            if action == "moveto":
                scroll(float(value) * longest)
            else:
                scroll(state["col"] + int(value) * (visible if unit == "pages" else 4))

        def wheel(event):
            scroll(state["col"] + (-8 if event.delta > 0 else 8))
            return "break"

        bar = ttk.Scrollbar(tab, orient="horizontal", command=command)
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=4)

        for box, other in ((left, right), (right, left)):
            vbar = next(c for c in box.frame.winfo_children() if isinstance(c, ttk.Scrollbar))

            def on_y(first, last, src=box, dst=other, sb=vbar):
                sb.set(first, last)
                if state["active"] is src and self._get(src) and self._get(dst):
                    dst.yview_moveto(first)

            box.config(yscrollcommand=on_y, xscrollcommand=lambda *_: self.root.after_idle(draw))
            for w in (box, vbar):
                w.bind("<Enter>", lambda _e, b=box: state.update(active=b), add="+")
            box.bind("<Shift-MouseWheel>", wheel)        

def main():
    root = tk.Tk()
    root.report_callback_exception = lambda exc, val, tb: messagebox.showerror(
        "Unexpected error", "".join(traceback.format_exception(exc, val, tb))
    )

    # Prefer ICO, fall back to PNG
    try:
        root.iconbitmap(resource_path("content_sanitizer.ico"))
    except Exception:
        try:
            root.iconphoto(True, tk.PhotoImage(file=resource_path("content_sanitizer.png")))
        except Exception:
            pass

    # App(root)
    # PlusApp(root)
    ThemedApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()