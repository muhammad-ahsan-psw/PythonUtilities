import sys
import re
import uuid
import base64
from pathlib import Path
from PySide6.QtGui import QDesktopServices
from PySide6.QtPdf import QPdfDocument
from PySide6.QtCore import QUrl, Qt, QSize, QMarginsF, QSizeF

from PySide6.QtGui import (
    QAction,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
    QTextListFormat,
    QFont,
    QPageSize,
    QPageLayout,
    QTextLength, 
    QTextTable,
    QTextOption,
    QImage,
    QBrush,
    QColor,
    QIcon,
    QPainter,
    QPixmap
)
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QFileDialog,
    QMessageBox,
    QToolBar,
    QSpinBox,
    QLabel,
    QDialog,
    QDialogButtonBox,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QFrame,
    QColorDialog,
    QMenu,
    QToolButton
)
from PySide6.QtPrintSupport import QPrinter


APP_TITLE = "CRF PDF Generator"
CRF_PATTERN = re.compile(r"\bECRF-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+\b", re.IGNORECASE)
CRF_ROOT = Path(r"D:\Documents\CRFs")
FONT_SIZES = [8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 36, 48, 72]
COLOR_CHOICES = [
    ("Black", "#000000"), ("Red", "#ff0000"), ("Dark Red", "#c00000"),
    ("Orange", "#ffc000"), ("Yellow", "#ffff00"), ("Green", "#00b050"),
    ("Light Blue", "#00b0f0"), ("Blue", "#0070c0"), ("Purple", "#7030a0"),
    ("White", "#ffffff"),
]

# ============================================================
#               THEME (matches Live Issue Folder tool)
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


def darken(hex_color, factor=0.88):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return "#{:02x}{:02x}{:02x}".format(int(r * factor), int(g * factor), int(b * factor))


def style_button(btn, bg, bold=False, size=10, padding="8px 18px"):
    """Flat button with hover and disabled states."""
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(
        f"QPushButton {{ background: {bg}; color: white; border: none; padding: {padding};"
        f" font-weight: {'bold' if bold else 'normal'}; font-size: {size}pt; }}"
        f"QPushButton:hover {{ background: {darken(bg)}; }}"
        f"QPushButton:disabled {{ background: #9ca3af; }}"
    )


def field_label(text):
    label = QLabel(text)
    label.setObjectName("fieldLabel")
    return label


APP_STYLE = f"""
QMainWindow, QDialog {{ background: {COLOR_BG}; }}
QLabel, QLineEdit, QPushButton, QToolButton, QSpinBox, QStatusBar {{
    font-family: "{FONT}"; font-size: 10pt; color: {COLOR_TEXT};
}}
QLabel {{ background: transparent; }}
QLabel#fieldLabel {{ font-weight: bold; }}
QLabel#cardHeader {{
    background: {COLOR_HEADER}; color: white; font-size: 11pt; font-weight: bold;
    padding: 11px 16px;
}}
QFrame#card {{ background: {COLOR_CARD}; border: 1px solid {COLOR_BORDER}; }}
QLineEdit, QSpinBox {{
    background: #ffffff; border: 1px solid {COLOR_BORDER}; padding: 5px 6px;
}}
QLineEdit:focus, QSpinBox:focus {{ border: 1px solid {COLOR_ACCENT}; }}
QTextEdit {{
    background: #fafbfc; border: 1px solid {COLOR_BORDER}; padding: 8px;
    selection-background-color: #bfdbfe; selection-color: {COLOR_TEXT};
}}
QTextEdit:focus {{ border: 1px solid {COLOR_ACCENT}; }}
QToolBar {{
    background: {COLOR_CARD}; border: none; border-bottom: 1px solid {COLOR_BORDER};
    spacing: 4px; padding: 4px 12px;
}}
QToolButton {{ background: transparent; border: none; padding: 5px 10px; }}
QToolButton:hover {{ background: #e5e9f0; }}
QToolButton:checked {{ background: #dbeafe; color: {COLOR_ACCENT}; }}
QToolButton[popupMode="1"], QToolButton[popupMode="2"] {{ padding-right: 16px; }}
QPushButton {{ background: {COLOR_ACCENT}; color: white; border: none; padding: 8px 16px; }}
QPushButton:hover {{ background: {darken(COLOR_ACCENT)}; }}
QPushButton:disabled {{ background: #9ca3af; }}
QTableWidget {{
    background: #ffffff; border: 1px solid {COLOR_BORDER}; gridline-color: {COLOR_BORDER};
}}
QHeaderView::section {{
    background: {COLOR_HEADER}; color: white; border: none; padding: 6px; font-weight: bold;
}}
QStatusBar {{ background: {COLOR_CARD}; color: {COLOR_MUTED}; border-top: 1px solid {COLOR_BORDER}; }}
"""

class TableDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Insert Table")
        self.resize(650, 450)

        layout = QVBoxLayout(self)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Rows:"))

        self.rows = QSpinBox()
        self.rows.setRange(1, 50)
        self.rows.setValue(3)
        controls.addWidget(self.rows)

        controls.addWidget(QLabel("Columns:"))

        self.columns = QSpinBox()
        self.columns.setRange(1, 20)
        self.columns.setValue(3)
        controls.addWidget(self.columns)

        self.create_button = QPushButton("Create Grid")
        self.create_button.clicked.connect(self.create_grid)
        controls.addWidget(self.create_button)
        controls.addStretch()

        layout.addLayout(controls)

        self.table = QTableWidget(3, 3)
        self.table.setHorizontalHeaderLabels(["Column 1", "Column 2", "Column 3"])
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        layout.addWidget(self.table)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def create_grid(self):
        rows = self.rows.value()
        columns = self.columns.value()

        self.table.setRowCount(rows)
        self.table.setColumnCount(columns)

        for c in range(columns):
            self.table.setHorizontalHeaderItem(
                c, QTableWidgetItem(f"Column {c + 1}")
            )

        for r in range(rows):
            for c in range(columns):
                if self.table.item(r, c) is None:
                    self.table.setItem(r, c, QTableWidgetItem(""))

        self.table.resizeColumnsToContents()

    def get_html(self):
        rows = self.table.rowCount()
        columns = self.table.columnCount()

        html = [
            '<table border="1" cellspacing="0" cellpadding="5" '
            'style="border-collapse:collapse; width:100%;">'
        ]

        headers = []
        for c in range(columns):
            item = self.table.horizontalHeaderItem(c)
            headers.append(item.text() if item else f"Column {c + 1}")

        html.append("<tr>")
        for header in headers:
            html.append(
                '<td style="font-weight:bold; background:#eeeeee;">'
                + self.escape_html(header)
                + "</td>"
            )
        html.append("</tr>")

        for r in range(rows):
            html.append("<tr>")
            for c in range(columns):
                item = self.table.item(r, c)
                value = item.text() if item else ""
                html.append("<td>" + self.escape_html(value) + "</td>")
            html.append("</tr>")

        html.append("</table><p></p>")
        return "".join(html)

    @staticmethod
    def escape_html(value):
        return (
            value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )


class RichTextEditor(QTextEdit):
    """Rich document editor with images and tables."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptRichText(True)
        self.setAcceptDrops(True)
        self.setUndoRedoEnabled(True)
        self.setPlaceholderText(
            "Paste your CRF content here...\n\n"
            "Ctrl+V can preserve rich text and images from supported applications."
        )

    def insertFromMimeData(self, source):
        if source.hasHtml():
            self.insertHtml(self.sanitize_pasted_html(source.html()))
        elif source.hasText():
            self.insertPlainText(source.text())
        else:
            super().insertFromMimeData(source)

    @staticmethod
    def sanitize_pasted_html(html):
        html = re.sub(r"<!--\[if[^>]*>.*?<!\[endif\]-->", "", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
        html = re.sub(r"<xml>.*?</xml>", "", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"<v:[^>]*>.*?</v:[^>]*>", "", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"</?v:[^>]*/?>", "", html, flags=re.IGNORECASE)
        html = re.sub(r"</?o:[^>]*/?>", "", html, flags=re.IGNORECASE)
        html = re.sub(r'<div class="qF8_5".*?</div>', "", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"<button\b.*?</button>", "", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"\s*!important", "", html, flags=re.IGNORECASE)

        def clean_style(match):
            style_content = match.group(1)
            declarations = []
            for d in style_content.split(";"):
                d = d.strip()
                if not d:
                    continue
                if re.match(r"^(width|height)\s*:", d, re.IGNORECASE):
                    continue
                # Outlook's resets: Qt reads these as "make it normal/zero"
                if re.match(r"^font\s*:\s*inherit$", d, re.IGNORECASE):
                    continue                      # was cancelling <b>
                if re.match(r"^padding\s*:", d, re.IGNORECASE):
                    continue                      # let cellpadding apply
                if re.match(r"^font-weight\s*:\s*(400|normal)$", d, re.IGNORECASE):
                    continue                      # lets <b> win
                if re.match(r"^color\s*:\s*(white|#fff(?:fff)?|rgb\(\s*255\s*,\s*255\s*,\s*255\s*\))$", d, re.IGNORECASE):
                    d = "color:#000000"          # white text is invisible on the white PDF
                if re.match(r"^margin\s*:\s*0(px)?$", d, re.IGNORECASE):
                    d = "margin-top:0px; margin-bottom:10px"
                # Drop ALL border-related declarations here — Qt mishandles
                # Outlook's per-side longhand/shorthand border CSS. We add
                # our own simple, explicit borders further below instead.
                if re.match(r"^border(-[a-z]+)*\s*:", d, re.IGNORECASE) and \
                   not d.lower().startswith("border-collapse"):
                    continue
                declarations.append(d)
            if not declarations:
                return ""
            return f'style="{"; ".join(declarations)}"'

        html = re.sub(r'style="([^"]*)"', clean_style, html, flags=re.IGNORECASE)
        html = re.sub(r'(<font\b[^>]*\scolor=")(?:white|#fff(?:fff)?)(")', r'\1#000000\2', html, flags=re.IGNORECASE)

        html = re.sub(r'\swidth="\d+(\.\d+)?(px)?"', "", html, flags=re.IGNORECASE)
        html = re.sub(r'\sheight="\d+(\.\d+)?(px)?"', "", html, flags=re.IGNORECASE)
        html = re.sub(r'\sclass="Mso[^"]*"', "", html, flags=re.IGNORECASE)
        html = re.sub(r'\sstyle=""', "", html)
        html = re.sub(r'\sclass=""', "", html)

        # Force simple, explicit borders on every table/cell instead of
        # relying on Outlook's border CSS, which Qt renders inconsistently.
        def add_table_attrs(m):
            tag = re.sub(r'\sborder="[^"]*"', "", m.group(0), flags=re.IGNORECASE)
            return tag[:-1] + ' border="1" cellspacing="0" cellpadding="4">'

        html = re.sub(r"<table\b[^>]*>", add_table_attrs, html, flags=re.IGNORECASE)

        def add_cell_border(m):
            tag = m.group(0)
            if 'style="' in tag:
                return re.sub(r'style="', 'style="border:1px solid black; ', tag, count=1)
            return tag[:-1] + ' style="border:1px solid black;">'

        html = re.sub(r"<t[dh]\b[^>]*>", add_cell_border, html, flags=re.IGNORECASE)
        # Space after tables (Qt adds none)
        html = re.sub(r"</table>", '</table><p style="margin:0px">&nbsp;</p>', html, flags=re.IGNORECASE)

        return html

    def insert_image_file(self, filename):
        if not filename:
            return

        # Use Qt document resources so the image remains part of the rich document.
        from PySide6.QtGui import QImageReader

        reader = QImageReader(filename)
        image = reader.read()

        if image.isNull():
            raise ValueError("The selected file is not a readable image.")

        document = self.document()
        resource_name = f"image://local/{Path(filename).name}_{id(image)}"
        document.addResource(QTextDocument.ResourceType.ImageResource, resource_name, image)

        cursor = self.textCursor()
        fmt = QTextImageFormat()
        fmt.setName(resource_name)

        # Keep very large screenshots manageable inside the editor.
        max_width = max(300, self.viewport().width() - 50)
        if image.width() > max_width:
            ratio = max_width / image.width()
            fmt.setWidth(max_width)
            fmt.setHeight(image.height() * ratio)
        else:
            fmt.setWidth(image.width())
            fmt.setHeight(image.height())

        cursor.insertImage(fmt)
        self.setTextCursor(cursor)

    def insert_qimage(self, image, name):
        resource_name = f"image://pdf/{name}_{uuid.uuid4().hex}"
        self.document().addResource(QTextDocument.ResourceType.ImageResource, resource_name, image)

        fmt = QTextImageFormat()
        fmt.setName(resource_name)

        max_width = max(300, self.viewport().width() - 50)
        ratio = min(1.0, max_width / image.width())
        fmt.setWidth(image.width() * ratio)
        fmt.setHeight(image.height() * ratio)

        cursor = self.textCursor()
        cursor.insertImage(fmt)
        cursor.insertBlock()
        self.setTextCursor(cursor)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle(APP_TITLE)
        self.resize(1000, 750)
        self.setMinimumSize(800, 600)

        self.last_output_dir = str(Path.home() / "Documents")
        self._output_manually_edited = False
        self._last_generated_path = None

        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(14, 14, 14, 14)

        # Card: dark header, toolbar, then the body
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)
        outer.addWidget(card)

        header = QLabel(APP_TITLE)
        header.setObjectName("cardHeader")
        card_layout.addWidget(header)

        self.toolbar = QToolBar("Formatting")
        self.toolbar.setIconSize(QSize(18, 18))
        self.toolbar.setMovable(False)
        card_layout.addWidget(self.toolbar)
        self.setup_toolbar()

        body = QWidget()
        main_layout = QVBoxLayout(body)
        main_layout.setContentsMargins(18, 14, 18, 14)
        main_layout.setSpacing(10)
        card_layout.addWidget(body, 1)

        # Document information
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(8)

        self.crf_number = QLineEdit()
        self.crf_number.setPlaceholderText("Auto-detected from content, or enter manually")
        form.addRow(field_label("CRF Number"), self.crf_number)

        self.title = QLineEdit()
        self.title.setPlaceholderText("Optional document title")
        form.addRow(field_label("Document Title"), self.title)

        main_layout.addLayout(form)

        # Editor
        self.editor = RichTextEditor()
        main_layout.addWidget(self.editor, 1)

        # Output
        output_layout = QHBoxLayout()
        output_layout.addWidget(field_label("Output PDF"))

        self.output_path = QLineEdit()
        self.output_path.setPlaceholderText("PDF filename will be based on the CRF number")
        output_layout.addWidget(self.output_path)

        browse = QPushButton("Browse")
        style_button(browse, COLOR_ACCENT, padding="6px 14px")
        browse.clicked.connect(self.browse_output)
        output_layout.addWidget(browse)

        main_layout.addLayout(output_layout)

        # Bottom buttons
        buttons = QHBoxLayout()

        load_button = QPushButton("Load PDF")
        style_button(load_button, COLOR_PURPLE)
        load_button.clicked.connect(self.load_pdf)
        buttons.addWidget(load_button)

        buttons.addStretch()

        clear_button = QPushButton("Clear")
        style_button(clear_button, COLOR_ORANGE)
        clear_button.clicked.connect(self.clear_document)
        buttons.addWidget(clear_button)

        generate_button = QPushButton("Generate PDF")
        # style_button(generate_button, COLOR_GREEN, bold=True, size=12, padding="10px 24px")
        style_button(generate_button, COLOR_GREEN, bold=True)
        generate_button.clicked.connect(self.generate_pdf)
        buttons.addWidget(generate_button)

        self.open_button = QPushButton("Open PDF")
        style_button(self.open_button, COLOR_TEAL)
        self.open_button.setEnabled(False)
        self.open_button.clicked.connect(self.open_generated_pdf)
        buttons.addWidget(self.open_button)

        main_layout.addLayout(buttons)

        # Automatic CRF detection
        self.editor.textChanged.connect(self.auto_detect_crf)
        self.output_path.textEdited.connect(self.mark_output_edited)

        self.statusBar().showMessage("Ready")

    def setup_toolbar(self):
        bold = QAction("B", self)
        bold.setCheckable(True)
        bold.triggered.connect(self.toggle_bold)
        self.toolbar.addAction(bold)

        italic = QAction("I", self)
        italic.setCheckable(True)
        italic.triggered.connect(self.toggle_italic)
        self.toolbar.addAction(italic)

        underline = QAction("U", self)
        underline.setCheckable(True)
        underline.triggered.connect(self.toggle_underline)
        self.toolbar.addAction(underline)

        self.toolbar.addSeparator()
        self.setup_font_tools()

        self.toolbar.addSeparator()

        normal = QAction("Normal", self)
        normal.triggered.connect(lambda: self.set_font_size(11))
        self.toolbar.addAction(normal)

        h1 = QAction("H1", self)
        h1.triggered.connect(lambda: self.set_heading(20))
        self.toolbar.addAction(h1)

        h2 = QAction("H2", self)
        h2.triggered.connect(lambda: self.set_heading(16))
        self.toolbar.addAction(h2)

        self.toolbar.addSeparator()

        bullet = QAction("• Bullets", self)
        bullet.triggered.connect(self.toggle_bullets)
        self.toolbar.addAction(bullet)

        numbered = QAction("1. Numbering", self)
        numbered.triggered.connect(self.toggle_numbering)
        self.toolbar.addAction(numbered)

        self.toolbar.addSeparator()

        image_action = QAction("Insert Image", self)
        image_action.triggered.connect(self.insert_image)
        self.toolbar.addAction(image_action)

        table_action = QAction("Insert Table", self)
        table_action.triggered.connect(self.insert_table)
        self.toolbar.addAction(table_action)

        self.toolbar.addSeparator()

        left = QAction("Left", self)
        left.triggered.connect(lambda: self.editor.setAlignment(Qt.AlignmentFlag.AlignLeft))
        self.toolbar.addAction(left)

        center = QAction("Center", self)
        center.triggered.connect(lambda: self.editor.setAlignment(Qt.AlignmentFlag.AlignCenter))
        self.toolbar.addAction(center)

        right = QAction("Right", self)
        right.triggered.connect(lambda: self.editor.setAlignment(Qt.AlignmentFlag.AlignRight))
        self.toolbar.addAction(right)

    def merge_format(self, fmt):
        cursor = self.editor.textCursor()

        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)

        cursor.mergeCharFormat(fmt)
        self.editor.setTextCursor(cursor)

    def setup_font_tools(self):
        up = QAction("A▲", self)
        up.setToolTip("Increase Font Size")
        up.triggered.connect(lambda: self.step_font_size(1))
        self.toolbar.addAction(up)

        down = QAction("A▼", self)
        down.setToolTip("Decrease Font Size")
        down.triggered.connect(lambda: self.step_font_size(-1))
        self.toolbar.addAction(down)

        case_btn = QToolButton()
        case_btn.setText("Aa")
        case_btn.setToolTip("Change Case")
        case_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(case_btn)
        for label, mode in (
            ("Sentence case", "sentence"), ("lowercase", "lower"), ("UPPERCASE", "upper"),
            ("Capitalize Each Word", "title"), ("tOGGLE cASE", "toggle"),
        ):
            act = menu.addAction(label)
            act.triggered.connect(lambda _=False, m=mode: self.change_case(m))
        case_btn.setMenu(menu)
        self.toolbar.addWidget(case_btn)

        clear = QAction("Clear Format", self)
        clear.setToolTip("Clear All Formatting")
        clear.triggered.connect(self.clear_formatting)
        self.toolbar.addAction(clear)

        self.add_color_tool("ab", "Text Highlight Color", "#ffff00", self.apply_highlight, allow_none=True)
        self.add_color_tool("A", "Font Color", "#ff0000", self.apply_font_color)

    @staticmethod
    def color_icon(letter, color):
        pm = QPixmap(18, 18)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setFont(QFont(FONT, 9, QFont.Weight.Bold))
        p.setPen(QColor(COLOR_TEXT))
        p.drawText(pm.rect().adjusted(0, 0, 0, -4), Qt.AlignmentFlag.AlignCenter, letter)
        p.fillRect(1, 14, 16, 3, color)
        p.end()
        return QIcon(pm)

    def add_color_tool(self, letter, tip, default, apply, allow_none=False):
        """Split button: click applies the last colour, the arrow opens the palette."""
        state = {"color": QColor(default)}
        btn = QToolButton()
        btn.setToolTip(tip)
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        btn.setIcon(self.color_icon(letter, state["color"]))
        menu = QMenu(btn)

        def pick(color):
            state["color"] = color
            btn.setIcon(self.color_icon(letter, color))
            apply(color)

        for name, hex_value in COLOR_CHOICES:
            swatch = QPixmap(14, 14)
            swatch.fill(QColor(hex_value))
            act = QAction(QIcon(swatch), name, menu)
            act.triggered.connect(lambda _=False, h=hex_value: pick(QColor(h)))
            menu.addAction(act)

        menu.addSeparator()
        more = QAction("More Colors...", menu)

        def more_colors():
            color = QColorDialog.getColor(state["color"], self)
            if color.isValid():
                pick(color)

        more.triggered.connect(more_colors)
        menu.addAction(more)

        if allow_none:
            none = QAction("No Color", menu)
            none.triggered.connect(lambda: apply(None))
            menu.addAction(none)

        btn.setMenu(menu)
        btn.clicked.connect(lambda: apply(state["color"]))
        self.toolbar.addWidget(btn)

    def apply_font_color(self, color):
        fmt = QTextCharFormat()
        fmt.setForeground(QBrush(color))
        self.merge_format(fmt)

    def apply_highlight(self, color):
        fmt = QTextCharFormat()
        fmt.setBackground(QBrush(color) if color else QBrush(Qt.BrushStyle.NoBrush))
        self.merge_format(fmt)

    def step_font_size(self, direction):
        size = self.editor.currentCharFormat().fontPointSize() or 11
        if direction > 0:
            new = next((s for s in FONT_SIZES if s > size), FONT_SIZES[-1])
        else:
            new = next((s for s in reversed(FONT_SIZES) if s < size), FONT_SIZES[0])
        self.set_font_size(new)

    def clear_formatting(self):
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Normal)
        fmt.setFontItalic(False)
        fmt.setFontUnderline(False)
        fmt.setFontStrikeOut(False)
        fmt.setFontPointSize(11)
        fmt.setForeground(QBrush(QColor("#000000")))
        fmt.setBackground(QBrush(Qt.BrushStyle.NoBrush))
        self.merge_format(fmt)

    @staticmethod
    def apply_case(text, mode):
        if mode == "upper":
            return text.upper()
        if mode == "lower":
            return text.lower()
        if mode == "toggle":
            return text.swapcase()
        if mode == "title":
            return re.sub(r"[^\W_]+", lambda m: m.group(0)[0].upper() + m.group(0)[1:], text)
        return re.sub(r"(^\s*|[.!?]\s+|\u2029\s*)([^\W\d_])",
                      lambda m: m.group(1) + m.group(2).upper(), text.lower())

    def change_case(self, mode):
        """Change case in place, keeping each character's own formatting (and images/tables)."""
        cursor = self.editor.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        doc = self.editor.document()
        text = "".join(doc.characterAt(p) for p in range(start, end))
        new = self.apply_case(text, mode)
        if len(new) != len(text):
            return

        edit = QTextCursor(doc)
        edit.beginEditBlock()
        for i, (old_c, new_c) in enumerate(zip(text, new)):
            if old_c == new_c:
                continue
            edit.setPosition(start + i)
            edit.setPosition(start + i + 1, QTextCursor.MoveMode.KeepAnchor)
            edit.insertText(new_c, edit.charFormat())
        edit.endEditBlock()

        sel = self.editor.textCursor()
        sel.setPosition(start)
        sel.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(sel)    

    def toggle_bold(self):
        fmt = QTextCharFormat()
        current = self.editor.currentCharFormat().fontWeight()
        fmt.setFontWeight(
            QFont.Weight.Normal
            if current == QFont.Weight.Bold
            else QFont.Weight.Bold
        )
        self.merge_format(fmt)

    def toggle_italic(self):
        fmt = QTextCharFormat()
        fmt.setFontItalic(not self.editor.currentCharFormat().fontItalic())
        self.merge_format(fmt)

    def toggle_underline(self):
        fmt = QTextCharFormat()
        fmt.setFontUnderline(not self.editor.currentCharFormat().fontUnderline())
        self.merge_format(fmt)

    def set_font_size(self, size):
        fmt = QTextCharFormat()
        fmt.setFontPointSize(size)
        self.merge_format(fmt)

    def set_heading(self, size):
        cursor = self.editor.textCursor()
        cursor.select(QTextCursor.SelectionType.BlockUnderCursor)

        fmt = QTextCharFormat()
        fmt.setFontPointSize(size)
        fmt.setFontWeight(QFont.Weight.Bold)
        cursor.mergeCharFormat(fmt)

        self.editor.setTextCursor(cursor)

    def toggle_bullets(self):
        cursor = self.editor.textCursor()
        cursor.createList(QTextListFormat.Style.ListDisc)

    def toggle_numbering(self):
        cursor = self.editor.textCursor()
        cursor.createList(QTextListFormat.Style.ListDecimal)

    def insert_image(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)",
        )

        if not filename:
            return

        try:
            self.editor.insert_image_file(filename)
        except Exception as exc:
            QMessageBox.critical(self, "Image Error", str(exc))

    def insert_table(self):
        dialog = TableDialog(self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            cursor = self.editor.textCursor()
            cursor.insertHtml(dialog.get_html())
            self.editor.setTextCursor(cursor)

    def auto_detect_crf(self):
        content = self.editor.toPlainText()
        match = CRF_PATTERN.search(content)

        if match:
            detected = match.group(0).upper()

            # Only replace when the user has not manually changed the field.
            if not self.crf_number.hasFocus() or not self.crf_number.text().strip():
                self.crf_number.setText(detected)
                self.auto_fill_output_path()

    def mark_output_edited(self):
        self._output_manually_edited = True

    def auto_fill_output_path(self):
        if self._output_manually_edited:
            return

        crf = self.crf_number.text().strip()
        if not crf:
            return

        crf_folder = CRF_ROOT / crf
        default_name = self.safe_filename(crf) + ".pdf"
        self.output_path.setText(str(crf_folder / default_name))

    def open_generated_pdf(self):
        if self._last_generated_path and self._last_generated_path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._last_generated_path)))
        else:
            QMessageBox.warning(
                self,
                "File Not Found",
                "The generated PDF could not be found. It may have been moved or deleted.",
            )
            self.open_button.setEnabled(False)

    def load_pdf(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select PDF",
            self.last_output_dir,
            "PDF Files (*.pdf)",
        )

        if not filename:
            return

        pdf = QPdfDocument(self)
        pdf.load(filename)

        if pdf.status() != QPdfDocument.Status.Ready or pdf.pageCount() == 0:
            QMessageBox.critical(
                self,
                "PDF Error",
                "Could not open the PDF. It may be corrupt or password-protected.",
            )
            return

        stem = Path(filename).stem
        image_pages = 0

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for page in range(pdf.pageCount()):
                # Prefer the text layer so the content is selectable/copyable.
                text = pdf.getAllText(page).text().strip()
                if text:
                    self.editor.insertPlainText(text + "\n\n")
                else:
                    # No text layer (scanned page): fall back to an image.
                    image_pages += 1
                    size = pdf.pagePointSize(page)
                    image = pdf.render(
                        page, QSize(int(size.width() * 2), int(size.height() * 2))
                    )
                    self.editor.insert_qimage(image, f"{stem}_p{page + 1}")
        finally:
            QApplication.restoreOverrideCursor()
            pdf.close()

        # Fallback: take the CRF number from the filename if content had none.
        match = CRF_PATTERN.search(stem)
        if match and not self.crf_number.text().strip():
            self.crf_number.setText(match.group(0).upper())
            self.auto_fill_output_path()

        self.last_output_dir = str(Path(filename).parent)

        message = f"Loaded: {filename}"
        if image_pages:
            message += f" ({image_pages} page(s) had no text and were inserted as images)"
        self.statusBar().showMessage(message)

    def browse_output(self):
        suggested = self.crf_number.text().strip() or "CRF_Document"
        suggested = self.safe_filename(suggested) + ".pdf"

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save PDF",
            str(Path(self.last_output_dir) / suggested),
            "PDF Files (*.pdf)",
        )

        if filename:
            self.output_path.setText(filename)
            self.last_output_dir = str(Path(filename).parent)

    def clear_document(self):
        answer = QMessageBox.question(
            self,
            "Clear Document",
            "Are you sure you want to clear the current document?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if answer == QMessageBox.StandardButton.Yes:
            self.editor.clear()
            self.crf_number.clear()
            self.title.clear()
            self.output_path.clear()
            self._output_manually_edited = False
            self._last_generated_path = None
            self.open_button.setEnabled(False)

    @staticmethod
    def fit_images_to_page(doc, max_width=670, max_height=950):
        for block in _iter_blocks(doc):
            for it in block:
                frag = it.fragment()
                fmt = frag.charFormat()
                if not frag.isValid() or not fmt.isImageFormat():
                    continue
                img_fmt = fmt.toImageFormat()
                w, h = img_fmt.width(), img_fmt.height()

                if w <= 0 or h <= 0:
                    w, h = MainWindow._image_size(doc, img_fmt.name())

                if w <= 0 or h <= 0:
                    # Size unknown: force it to the page width; Qt keeps the aspect ratio
                    img_fmt.setWidth(max_width)
                else:
                    scale = min(1.0, max_width / w, max_height / h)
                    if scale >= 1.0:
                        continue
                    img_fmt.setWidth(w * scale)
                    img_fmt.setHeight(h * scale)

                cur = QTextCursor(doc)
                cur.setPosition(frag.position())
                cur.setPosition(frag.position() + frag.length(),
                                QTextCursor.MoveMode.KeepAnchor)
                cur.setCharFormat(img_fmt)

                # Shrink to fit BOTH page width and page height
                scale = min(1.0, max_width / w, max_height / h)
                if scale < 1.0:
                    img_fmt.setWidth(w * scale)
                    img_fmt.setHeight(h * scale)
                    cur = QTextCursor(doc)
                    cur.setPosition(frag.position())
                    cur.setPosition(frag.position() + frag.length(),
                                    QTextCursor.MoveMode.KeepAnchor)
                    cur.setCharFormat(img_fmt)
    
    @staticmethod
    def _image_size(doc, name):
        """Find a pasted image's real size from a data: URI, a file path, or a document resource."""
        img = QImage()
        try:
            if name.startswith("data:"):
                img = QImage.fromData(base64.b64decode(name.split(",", 1)[1]))
            else:
                path = QUrl(name).toLocalFile() if name.startswith("file:") else name
                img = QImage(path)
                if img.isNull():
                    res = doc.resource(QTextDocument.ResourceType.ImageResource, QUrl(name))
                    if isinstance(res, QImage):
                        img = res
        except Exception:
            pass
        return (img.width(), img.height()) if not img.isNull() else (0, 0)
    
    @staticmethod
    def fit_tables_to_page(doc):
        """Make every (nested) table 100% of the available width with auto columns."""
        def walk(frame):
            for child in frame.childFrames():
                if isinstance(child, QTextTable):
                    fmt = child.format()
                    fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
                    fmt.setColumnWidthConstraints([])
                    child.setFormat(fmt)
                walk(child)

        walk(doc.rootFrame())

    @staticmethod
    def safe_filename(name):
        name = re.sub(r'[<>:"/\\|?*]', "_", name)
        return name.strip().rstrip(".") or "CRF_Document"

    @staticmethod
    def next_available_path(path):
        counter = 2
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")

        while candidate.exists():
            counter += 1
            candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")

        return candidate

    def generate_pdf(self):
        if not self.editor.toPlainText().strip() and not self.editor.document().blockCount():
            QMessageBox.warning(
                self,
                "No Content",
                "Please paste or enter some content before generating the PDF.",
            )
            return

        crf = self.crf_number.text().strip()

        if not crf:
            match = CRF_PATTERN.search(self.editor.toPlainText())
            if match:
                crf = match.group(0).upper()
                self.crf_number.setText(crf)

        if not crf:
            QMessageBox.warning(
                self,
                "CRF Number Required",
                "CRF Number was not detected. Please enter it manually.",
            )
            self.crf_number.setFocus()
            return

        # In case the field is still empty (e.g. user typed CRF number but
        # tabbed away before the live auto-fill ran), try once more here.
        if not self.output_path.text().strip():
            self.auto_fill_output_path()

        output = self.output_path.text().strip()

        if not output:
            QMessageBox.warning(
                self,
                "Output Path Required",
                "Please enter or confirm an output path before generating the PDF.",
            )
            self.output_path.setFocus()
            return

        if not output.lower().endswith(".pdf"):
            output += ".pdf"

        output_path = Path(output)

        if output_path.exists():
            answer = QMessageBox.question(
                self,
                "File Already Exists",
                f"A file already exists at:\n\n{output_path}\n\n"
                "Do you want to generate a new copy? The existing file will be kept as-is.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )

            if answer != QMessageBox.StandardButton.Yes:
                self.statusBar().showMessage("Generation cancelled — existing file kept.")
                return

            output_path = self.next_available_path(output_path)
            self.output_path.setText(str(output_path))

        if not output_path.parent.exists():
            QMessageBox.critical(
                self,
                "Folder Not Found",
                f"The output folder does not exist:\n\n{output_path.parent}\n\n"
                "Please create it first, then generate the PDF again.",
            )
            return

        try:
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(str(output_path))

            page_layout = QPageLayout(
                QPageSize(QPageSize.PageSizeId.A4),
                QPageLayout.Orientation.Portrait,
                QMarginsF(15, 15, 15, 15),
                QPageLayout.Unit.Millimeter,
            )
            printer.setPageLayout(page_layout)

            # Add title only if supplied, without disturbing the user's pasted
            # document content/order.
            if self.title.text().strip():
                doc = QTextDocument()
                title_html = (
                    '<div style="text-align:center; margin-bottom:15px;">'
                    '<span style="font-size:18pt; font-weight:bold;">'
                    + self.escape_html(self.title.text().strip())
                    + "</span></div>"
                )
                doc.setHtml(title_html + self.editor.document().toHtml())
            else:
                doc = self.editor.document().clone()

            # Keep the editor's rich document as the source so text, formatting,
            # images and tables remain in their original sequence.
            # Wrap long unbroken strings (URLs, SP names) instead of running off the page
            opt = doc.defaultTextOption()
            opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
            doc.setDefaultTextOption(opt)

            self.fit_tables_to_page(doc)
            self.fit_images_to_page(doc)
            # Size the document to the printable area so the 15 mm margins are the real margins
            doc.documentLayout().setPaintDevice(printer)
            doc.setPageSize(QSizeF(printer.pageRect(QPrinter.Unit.DevicePixel).size()))
            doc.setDocumentMargin(0)
            doc.print_(printer)

            self.output_path.setText(str(output_path))
            self.last_output_dir = str(output_path.parent)
            self._last_generated_path = output_path
            self.open_button.setEnabled(True)

            QMessageBox.information(
                self,
                "PDF Generated",
                f"PDF generated successfully.\n\n{output_path}",
            )
            self.statusBar().showMessage(f"Generated: {output_path}")

        except Exception as exc:
            QMessageBox.critical(
                self,
                "PDF Generation Error",
                f"Could not generate the PDF.\n\n{exc}",
            )

    @staticmethod
    def escape_html(value):
        return (
            value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

def _iter_blocks(doc):
    block = doc.begin()
    while block.isValid():
        yield block
        block = block.next()
        
def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setStyle("Fusion")        # makes stylesheets render consistently
    app.setStyleSheet(APP_STYLE)
    
    window = MainWindow()
    window.show()

    sys.exit(app.exec())



if __name__ == "__main__":
    main()