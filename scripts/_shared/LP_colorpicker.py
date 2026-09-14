"""LP_colorpicker.py

Shared colour-picker widgets for the LP Harmony tools.

Extracted verbatim from ``LP_backdrop_tool.py`` so the Backdrop tool and the
Marker tool present the *same* picker: a swatch, an editable combo of W3 browser
colour names, a searchable "Library" table, a themed ``QColorDialog`` and a
direct RGBA / RGB text field.

Design notes
------------
* ``build_browser_catalog()`` needs ``QtGui.QColor`` so it is built lazily and
  cached on first use.
* ``ColorEditor`` carries *no* stylesheet of its own - it inherits the styling of
  whatever dialog embeds it, via the object names ``colorEditor`` /
  ``colorSwatch`` / ``colorNameCombo`` / ``compactButton`` / ``miniLabel`` /
  ``hexValue``. The Backdrop tool's dialog stylesheet already targets those, so
  its picker renders unchanged. Embedders that want the same look must style the
  same object names (the Marker theme does).
* ``ColorLibraryDialog`` and the ``QColorDialog`` popup *do* carry their own QSS;
  the defaults below are the Backdrop tool's current strings. Pass ``qss=`` /
  ``picker_qss=`` to override.
* ``alpha=False`` (Marker tool) hides the alpha channel end to end - the text
  field shows ``r, g, b`` and the picker has no alpha slider.

PySide6 is imported lazily inside the widgets so the pure helpers
(``_parse_rgba`` etc.) stay importable in the offline test environment.

Author: Lilian Penzo
Version: 1.0
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

RGBA = Tuple[int, int, int, int]
RGB = Tuple[int, int, int]


# W3 browser colour names - the list the Backdrop tool has always used.
_BROWSER_COLOR_NAMES = [
    "AliceBlue", "AntiqueWhite", "Aqua", "Aquamarine", "Azure", "Beige", "Bisque", "Black",
    "BlanchedAlmond", "Blue", "BlueViolet", "Brown", "BurlyWood", "CadetBlue", "Chartreuse",
    "Chocolate", "Coral", "CornflowerBlue", "Cornsilk", "Crimson", "Cyan", "DarkBlue",
    "DarkCyan", "DarkGoldenRod", "DarkGray", "DarkGrey", "DarkGreen", "DarkKhaki",
    "DarkMagenta", "DarkOliveGreen", "DarkOrange", "DarkOrchid", "DarkRed", "DarkSalmon",
    "DarkSeaGreen", "DarkSlateBlue", "DarkSlateGray", "DarkSlateGrey", "DarkTurquoise",
    "DarkViolet", "DeepPink", "DeepSkyBlue", "DimGray", "DimGrey", "DodgerBlue", "FireBrick",
    "FloralWhite", "ForestGreen", "Fuchsia", "Gainsboro", "GhostWhite", "Gold", "GoldenRod",
    "Gray", "Grey", "Green", "GreenYellow", "HoneyDew", "HotPink", "IndianRed", "Indigo",
    "Ivory", "Khaki", "Lavender", "LavenderBlush", "LawnGreen", "LemonChiffon", "LightBlue",
    "LightCoral", "LightCyan", "LightGoldenRodYellow", "LightGray", "LightGrey", "LightGreen",
    "LightPink", "LightSalmon", "LightSeaGreen", "LightSkyBlue", "LightSlateGray",
    "LightSlateGrey", "LightSteelBlue", "LightYellow", "Lime", "LimeGreen", "Linen", "Magenta",
    "Maroon", "MediumAquaMarine", "MediumBlue", "MediumOrchid", "MediumPurple",
    "MediumSeaGreen", "MediumSlateBlue", "MediumSpringGreen", "MediumTurquoise",
    "MediumVioletRed", "MidnightBlue", "MintCream", "MistyRose", "Moccasin", "NavajoWhite",
    "Navy", "OldLace", "Olive", "OliveDrab", "Orange", "OrangeRed", "Orchid", "PaleGoldenRod",
    "PaleGreen", "PaleTurquoise", "PaleVioletRed", "PapayaWhip", "PeachPuff", "Peru", "Pink",
    "Plum", "PowderBlue", "Purple", "RebeccaPurple", "Red", "RosyBrown", "RoyalBlue",
    "SaddleBrown", "Salmon", "SandyBrown", "SeaGreen", "SeaShell", "Sienna", "Silver",
    "SkyBlue", "SlateBlue", "SlateGray", "SlateGrey", "Snow", "SpringGreen", "SteelBlue", "Tan",
    "Teal", "Thistle", "Tomato", "Turquoise", "Violet", "Wheat", "White", "WhiteSmoke",
    "Yellow", "YellowGreen",
]


@dataclass(frozen=True)
class ColorSelection:
    label: str
    rgba: RGBA

    @property
    def rgb(self) -> RGB:
        return self.rgba[0], self.rgba[1], self.rgba[2]


# --------------------------------------------------------------------------- #
# Pure helpers (no Qt - importable offline)
# --------------------------------------------------------------------------- #

def _coerce_channel(value) -> Optional[int]:
    try:
        channel = int(value)
    except Exception:
        return None
    return max(0, min(255, channel))


def _extract_rgba(value) -> Optional[RGBA]:
    """Best-effort RGBA out of a Harmony Colour, a sequence, or None."""
    if value is None:
        return None

    attr_sets = (
        ("r", "g", "b", "a"),
        ("red", "green", "blue", "alpha"),
        ("red", "green", "blue", "opacity"),
    )
    for attrs in attr_sets:
        channels = []
        for attr_name in attrs:
            if not hasattr(value, attr_name):
                break
            channel = _coerce_channel(getattr(value, attr_name))
            if channel is None:
                break
            channels.append(channel)
        if len(channels) == 4:
            return tuple(channels)  # type: ignore[return-value]

    try:
        seq = list(value)
    except Exception:
        seq = []
    if len(seq) >= 4:
        channels = [_coerce_channel(item) for item in seq[:4]]
        if all(channel is not None for channel in channels):
            return tuple(channels)  # type: ignore[return-value]
    if len(seq) == 3:
        channels = [_coerce_channel(item) for item in seq[:3]]
        if all(channel is not None for channel in channels):
            return channels[0], channels[1], channels[2], 255

    return None


def _format_rgba(rgba: RGBA, include_alpha: bool = True) -> str:
    if include_alpha:
        return f"{rgba[0]}, {rgba[1]}, {rgba[2]}, {rgba[3]}"
    return f"{rgba[0]}, {rgba[1]}, {rgba[2]}"


def _rgba_to_hex(rgba: RGBA, include_alpha: bool = False) -> str:
    if include_alpha:
        return "#{:02X}{:02X}{:02X}{:02X}".format(*rgba)
    return "#{:02X}{:02X}{:02X}".format(rgba[0], rgba[1], rgba[2])


def _parse_rgba(text: str) -> Optional[RGBA]:
    """Parse '12, 34, 56' or '12 34 56 78' into an RGBA 4-tuple (alpha -> 255)."""
    parts = [item for item in re.split(r"[^0-9]+", text.strip()) if item]
    if len(parts) not in (3, 4):
        return None

    values = []
    for part in parts:
        try:
            number = int(part)
        except ValueError:
            return None
        if number < 0 or number > 255:
            return None
        values.append(number)

    if len(values) == 3:
        values.append(255)

    return values[0], values[1], values[2], values[3]


def _parse_rgb(text: str) -> Optional[RGB]:
    """Parse into an RGB 3-tuple; any alpha component is dropped."""
    rgba = _parse_rgba(text)
    if rgba is None:
        return None
    return rgba[0], rgba[1], rgba[2]


# --------------------------------------------------------------------------- #
# W3 catalog (needs QtGui.QColor - lazy + cached)
# --------------------------------------------------------------------------- #

_CATALOG_CACHE = None


def build_browser_catalog():
    """Return ``(colors, by_name, name_by_rgba)`` for the W3 colour names.

    * ``colors``       - list[ColorSelection], one visible row per unique RGB
    * ``by_name``      - dict[str casefold -> ColorSelection] (aliases resolve)
    * ``name_by_rgba`` - dict[RGBA -> str] reverse lookup
    """
    global _CATALOG_CACHE
    if _CATALOG_CACHE is not None:
        return _CATALOG_CACHE

    from PySide6 import QtGui

    colors: List[ColorSelection] = []
    by_name: Dict[str, ColorSelection] = {}
    name_by_rgba: Dict[RGBA, str] = {}
    by_rgba_selection: Dict[RGBA, ColorSelection] = {}
    for name in _BROWSER_COLOR_NAMES:
        qcolor = QtGui.QColor(name)
        if not qcolor.isValid():
            continue
        rgba = (qcolor.red(), qcolor.green(), qcolor.blue(), 255)
        existing = by_rgba_selection.get(rgba)
        if existing is not None:
            by_name[name.casefold()] = existing
            continue
        selection = ColorSelection(name, rgba)
        colors.append(selection)
        by_name[name.casefold()] = selection
        name_by_rgba.setdefault(rgba, name)
        by_rgba_selection[rgba] = selection

    _CATALOG_CACHE = (colors, by_name, name_by_rgba)
    return _CATALOG_CACHE


def label_for_rgba(rgba: RGBA) -> str:
    """Name of a W3 colour matching ``rgba`` exactly, else ``'Custom'``."""
    _colors, _by_name, name_by_rgba = build_browser_catalog()
    return name_by_rgba.get((rgba[0], rgba[1], rgba[2], 255), "Custom")


# --------------------------------------------------------------------------- #
# Default stylesheets (the Backdrop tool's current strings)
# --------------------------------------------------------------------------- #

DEFAULT_LIBRARY_QSS = """
QDialog {
    background-color: #0b1326;
    color: #dae2fd;
    font-family: "Hanken Grotesk", "Segoe UI", sans-serif;
}
QLabel#dialogSubTitle {
    color: #b9c8de;
    font-size: 13px;
    background-color: transparent;
}
QLineEdit, QTableWidget {
    background-color: #171f33;
    border: 1px solid #424754;
    border-radius: 8px;
    color: #dae2fd;
    font-size: 14px;
}
QLineEdit {
    min-height: 34px;
    padding: 0 12px;
}
QLineEdit:focus, QTableWidget:focus {
    border: 1px solid #4d8eff;
}
QTableWidget {
    gridline-color: #3d455a;
    selection-background-color: #324c77;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #222a3d;
    color: #c2c6d6;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #424754;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 11px;
}
QDialogButtonBox {
    background-color: transparent;
}
QDialogButtonBox QPushButton {
    min-height: 30px;
    min-width: 78px;
    border-radius: 10px;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 1px;
    border: 1px solid #424754;
    background-color: #222a3d;
    color: #dae2fd;
}
QDialogButtonBox QPushButton:hover {
    background-color: #2d3550;
}
"""

DEFAULT_PICKER_QSS = """
QDialog {
    background-color: #0b1326;
    color: #dae2fd;
    font-family: "Hanken Grotesk", "Segoe UI", sans-serif;
}
QWidget {
    background-color: transparent;
    color: #dae2fd;
}
QLineEdit, QSpinBox {
    background-color: #171f33;
    border: 1px solid #424754;
    border-radius: 6px;
    min-height: 24px;
    color: #dae2fd;
}
QLineEdit:focus, QSpinBox:focus {
    border: 1px solid #4d8eff;
}
QPushButton {
    min-height: 28px;
    min-width: 70px;
    border-radius: 8px;
    border: 1px solid #424754;
    background-color: #222a3d;
    color: #dae2fd;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 11px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2d3550;
}
"""


# --------------------------------------------------------------------------- #
# Widgets (PySide6 imported lazily via the factory functions below)
# --------------------------------------------------------------------------- #

_WIDGETS_BUILT = False
ColorLibraryDialog = None  # type: ignore[assignment]
ColorEditor = None  # type: ignore[assignment]
ColorButton = None  # type: ignore[assignment]


def _build_widget_classes():
    """Define the Qt widget classes once PySide6 is importable."""
    global _WIDGETS_BUILT, ColorLibraryDialog, ColorEditor, ColorButton
    if _WIDGETS_BUILT:
        return

    from PySide6 import QtCore, QtGui, QtWidgets

    class _ColorLibraryDialog(QtWidgets.QDialog):
        """Searchable table of the W3 browser colour names."""

        def __init__(self, current_name: str, parent=None, *, qss: str = DEFAULT_LIBRARY_QSS) -> None:
            super().__init__(parent)
            self._selected_name = current_name
            self._colors, self._by_name, _ = build_browser_catalog()
            self.setWindowTitle("Browser Color Library")
            self.resize(660, 520)
            self._build_ui()
            self.setStyleSheet(qss)
            self._populate_table()
            self._select_name(current_name)

        def _build_ui(self) -> None:
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(18, 18, 18, 18)
            root.setSpacing(12)

            header = QtWidgets.QLabel("W3 browser color names")
            header.setObjectName("dialogSubTitle")
            root.addWidget(header)

            self.search_edit = QtWidgets.QLineEdit()
            self.search_edit.setPlaceholderText("Filter by name or hex...")
            self.search_edit.textChanged.connect(self._filter_rows)
            root.addWidget(self.search_edit)

            self.table = QtWidgets.QTableWidget(0, 4)
            self.table.setHorizontalHeaderLabels(["", "Name", "Hex", "RGBA"])
            self.table.verticalHeader().setVisible(False)
            self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
            self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
            self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
            self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            self.table.cellDoubleClicked.connect(self._accept_selection)
            root.addWidget(self.table, 1)

            buttons = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.StandardButton.Ok
                | QtWidgets.QDialogButtonBox.StandardButton.Cancel
            )
            buttons.accepted.connect(self._confirm_selection)
            buttons.rejected.connect(self.reject)
            root.addWidget(buttons)

        def _populate_table(self) -> None:
            self.table.setRowCount(len(self._colors))
            for row, selection in enumerate(self._colors):
                # A real child widget, not a QTableWidgetItem: a host dialog
                # that styles QTableView::item (e.g. Build Markers' theme,
                # which sets it to transparent) overrides setBackground() on
                # an item, but never touches an embedded widget's own style.
                r, g, b, a = selection.rgba
                swatch = QtWidgets.QWidget()
                swatch.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)
                swatch.setStyleSheet(f"background-color: rgba({r}, {g}, {b}, {a});")

                def _select_row(_event, _row=row) -> None:
                    self.table.selectRow(_row)

                def _accept_row(_event, _row=row) -> None:
                    self._accept_selection(_row, 0)

                swatch.mousePressEvent = _select_row
                swatch.mouseDoubleClickEvent = _accept_row
                self.table.setCellWidget(row, 0, swatch)

                name_item = QtWidgets.QTableWidgetItem(selection.label)
                hex_item = QtWidgets.QTableWidgetItem(_rgba_to_hex(selection.rgba))
                rgba_item = QtWidgets.QTableWidgetItem(_format_rgba(selection.rgba))
                self.table.setItem(row, 1, name_item)
                self.table.setItem(row, 2, hex_item)
                self.table.setItem(row, 3, rgba_item)

        def _select_name(self, name: str) -> None:
            target = name.casefold().strip()
            if not target:
                return
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 1)
                if item and str(item.text()).casefold() == target:
                    self.table.selectRow(row)
                    self.table.scrollToItem(item, QtWidgets.QAbstractItemView.ScrollHint.PositionAtCenter)
                    return

        def _filter_rows(self, text: str) -> None:
            needle = text.casefold().strip()
            for row in range(self.table.rowCount()):
                name_item = self.table.item(row, 1)
                hex_item = self.table.item(row, 2)
                haystack = " ".join(
                    [
                        str(name_item.text()) if name_item else "",
                        str(hex_item.text()) if hex_item else "",
                    ]
                ).casefold()
                self.table.setRowHidden(row, bool(needle) and needle not in haystack)

        def _accept_selection(self, row: int, _column: int) -> None:
            item = self.table.item(row, 1)
            if item:
                self._selected_name = str(item.text())
                self.accept()

        def _confirm_selection(self) -> None:
            current_row = self.table.currentRow()
            if current_row < 0:
                QtWidgets.QMessageBox.warning(self, "Color Library", "Select a color from the library.")
                return
            item = self.table.item(current_row, 1)
            if item is None:
                QtWidgets.QMessageBox.warning(self, "Color Library", "Select a color from the library.")
                return
            self._selected_name = str(item.text())
            self.accept()

        def selected_name(self) -> str:
            return self._selected_name

    class _ColorEditor(QtWidgets.QWidget):
        """Swatch + named-colour combo + Library + Picker + RGBA/RGB field.

        Inherits styling from the embedding dialog via object names.
        """

        def __init__(
            self,
            field_label: str,
            initial_color: ColorSelection,
            parent=None,
            *,
            alpha: bool = True,
            library_qss: str = DEFAULT_LIBRARY_QSS,
            picker_qss: str = DEFAULT_PICKER_QSS,
        ) -> None:
            super().__init__(parent)
            self._field_label = field_label
            self._initial_color = initial_color
            self._alpha = bool(alpha)
            self._library_qss = library_qss
            self._picker_qss = picker_qss
            self._colors, self._by_name, self._name_by_rgba = build_browser_catalog()
            self.setObjectName("colorEditor")
            self._build_ui()
            self.set_selection(initial_color)

        # -- construction --------------------------------------------------- #
        def _build_ui(self) -> None:
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(6)

            top_row = QtWidgets.QHBoxLayout()
            top_row.setSpacing(6)

            self.swatch = QtWidgets.QFrame()
            self.swatch.setObjectName("colorSwatch")
            self.swatch.setFixedSize(32, 32)
            top_row.addWidget(self.swatch, 0, QtCore.Qt.AlignmentFlag.AlignTop)

            self.name_combo = QtWidgets.QComboBox()
            self.name_combo.setObjectName("colorNameCombo")
            self.name_combo.setEditable(True)
            self.name_combo.setInsertPolicy(QtWidgets.QComboBox.InsertPolicy.NoInsert)
            self.name_combo.addItems([selection.label for selection in self._colors])
            completer = QtWidgets.QCompleter([selection.label for selection in self._colors], self)
            completer.setCaseSensitivity(QtCore.Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(QtCore.Qt.MatchFlag.MatchContains)
            self.name_combo.setCompleter(completer)
            combo_line_edit = self.name_combo.lineEdit()
            if combo_line_edit is not None:
                combo_line_edit.editingFinished.connect(self._sync_from_name)
            self.name_combo.activated.connect(self._sync_from_name)
            top_row.addWidget(self.name_combo, 1)

            self.library_btn = QtWidgets.QPushButton("Library")
            self.library_btn.setObjectName("compactButton")
            self.library_btn.clicked.connect(self._open_library)
            top_row.addWidget(self.library_btn)

            self.pick_btn = QtWidgets.QPushButton("Picker")
            self.pick_btn.setObjectName("compactButton")
            self.pick_btn.clicked.connect(self._open_picker)
            top_row.addWidget(self.pick_btn)

            root.addLayout(top_row)

            rgba_row = QtWidgets.QHBoxLayout()
            rgba_row.setSpacing(6)

            rgba_label = QtWidgets.QLabel("RGBA" if self._alpha else "RGB")
            rgba_label.setObjectName("miniLabel")
            rgba_row.addWidget(rgba_label)

            self.rgba_edit = QtWidgets.QLineEdit()
            self.rgba_edit.setPlaceholderText("255, 255, 255, 255" if self._alpha else "255, 255, 255")
            self.rgba_edit.editingFinished.connect(self._sync_from_rgba)
            rgba_row.addWidget(self.rgba_edit, 1)

            self.hex_label = QtWidgets.QLabel()
            self.hex_label.setObjectName("hexValue")
            rgba_row.addWidget(self.hex_label)

            root.addLayout(rgba_row)

        # -- helpers ------------------------------------------------------- #
        def _lookup_named_color(self, name: str) -> Optional[ColorSelection]:
            return self._by_name.get(name.casefold().strip())

        def _update_swatch(self, rgba: RGBA) -> None:
            self.swatch.setStyleSheet(
                "background-color: rgba({0}, {1}, {2}, {3});"
                "border: 1px solid #5e6475; border-radius: 10px;".format(*rgba)
            )
            self.hex_label.setText(_rgba_to_hex(rgba, include_alpha=self._alpha and rgba[3] != 255))

        def _apply_invalid_state(self, invalid: bool) -> None:
            self.rgba_edit.setProperty("invalid", invalid)
            self.rgba_edit.style().unpolish(self.rgba_edit)
            self.rgba_edit.style().polish(self.rgba_edit)

        def _format(self, rgba: RGBA) -> str:
            return _format_rgba(rgba, include_alpha=self._alpha)

        def _name_key(self, rgba: RGBA) -> RGBA:
            # In alpha mode a non-opaque colour must not match an opaque W3 name
            # (keeps parity with the Backdrop tool's exact-4-tuple lookup).
            if self._alpha:
                return (rgba[0], rgba[1], rgba[2], rgba[3])
            return (rgba[0], rgba[1], rgba[2], 255)

        # -- public API -------------------------------------------------- #
        def set_selection(self, selection: ColorSelection) -> None:
            name_match = self._name_by_rgba.get(self._name_key(selection.rgba))
            display_label = name_match or selection.label or "Custom"
            index = self.name_combo.findText(display_label, QtCore.Qt.MatchFlag.MatchFixedString)
            if index >= 0:
                self.name_combo.setCurrentIndex(index)
            else:
                self.name_combo.setEditText(display_label)
            self.rgba_edit.setText(self._format(selection.rgba))
            self._apply_invalid_state(False)
            self._update_swatch(selection.rgba)

        def reset(self) -> None:
            self.set_selection(self._initial_color)

        def value(self) -> Tuple[Optional[ColorSelection], Optional[str]]:
            rgba = _parse_rgba(self.rgba_edit.text())
            if rgba is None:
                unit = "RGBA" if self._alpha else "RGB"
                return None, f"{self._field_label} {unit} must use values between 0 and 255."
            if not self._alpha:
                rgba = (rgba[0], rgba[1], rgba[2], 255)

            entered_name = self.name_combo.currentText().strip()
            label = self._name_by_rgba.get(self._name_key(rgba))
            if label is None and entered_name:
                label = entered_name if self._lookup_named_color(entered_name) else "Custom"
            return ColorSelection(label or "Custom", rgba), None

        # -- slots ------------------------------------------------------- #
        def _sync_from_name(self, *_args) -> None:
            selection = self._lookup_named_color(self.name_combo.currentText())
            if selection is None:
                return
            self.set_selection(selection)

        def _sync_from_rgba(self) -> None:
            rgba = _parse_rgba(self.rgba_edit.text())
            self._apply_invalid_state(rgba is None)
            if rgba is None:
                return
            if not self._alpha:
                rgba = (rgba[0], rgba[1], rgba[2], 255)
            label = self._name_by_rgba.get(self._name_key(rgba), "Custom")
            self.set_selection(ColorSelection(label, rgba))

        def _open_library(self) -> None:
            dialog = _ColorLibraryDialog(
                self.name_combo.currentText().strip(), parent=self, qss=self._library_qss
            )
            if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                return
            selection = self._lookup_named_color(dialog.selected_name())
            if selection is not None:
                self.set_selection(selection)

        def _open_picker(self) -> None:
            current = _parse_rgba(self.rgba_edit.text()) or self._initial_color.rgba
            start = QtGui.QColor(current[0], current[1], current[2], current[3] if self._alpha else 255)
            picker = QtWidgets.QColorDialog(start, self)
            picker.setWindowTitle(f"Color Picker {self._field_label}")
            picker.setOption(
                QtWidgets.QColorDialog.ColorDialogOption.ShowAlphaChannel, self._alpha
            )
            picker.setOption(QtWidgets.QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
            picker.setStyleSheet(self._picker_qss)
            if picker.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                return
            chosen = picker.selectedColor()
            if not chosen.isValid():
                return
            alpha_val = chosen.alpha() if self._alpha else 255
            rgba = (chosen.red(), chosen.green(), chosen.blue(), alpha_val)
            self.set_selection(
                ColorSelection(self._name_by_rgba.get(self._name_key(rgba), "Custom"), rgba)
            )

    class _ColorButton(QtWidgets.QWidget):
        """Compact swatch + hex label that opens the picker on click.

        Sized for a table cell. Self-contained styling (no ancestor QSS needed).
        Emits ``colorChanged(int, int, int)`` after a confirmed pick.
        """

        colorChanged = QtCore.Signal(int, int, int)

        def __init__(
            self,
            initial_rgb,
            parent=None,
            *,
            field_label: str = "Color",
            picker_qss: str = DEFAULT_PICKER_QSS,
            library_qss: str = DEFAULT_LIBRARY_QSS,
            show_hex: bool = True,
        ) -> None:
            super().__init__(parent)
            r, g, b = (int(initial_rgb[0]), int(initial_rgb[1]), int(initial_rgb[2]))
            self._rgb: RGB = (r, g, b)
            self._field_label = field_label
            self._picker_qss = picker_qss
            self._library_qss = library_qss
            self._enabled_editing = True
            self.setFixedHeight(26)
            self.setStyleSheet("background-color: transparent;")

            row = QtWidgets.QHBoxLayout(self)
            row.setContentsMargins(6, 0, 6, 0)
            row.setSpacing(8)
            row.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter)

            self._swatch = QtWidgets.QPushButton()
            self._swatch.setFixedSize(22, 16)
            self._swatch.setFlat(True)
            self._swatch.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            self._swatch.clicked.connect(self._choose)
            row.addWidget(self._swatch, 0)

            self._hex = QtWidgets.QLabel()
            self._hex.setMinimumWidth(66)
            self._hex.setStyleSheet(
                "background-color: transparent; color: #cfd8ef;"
                " font-family: Consolas, monospace; font-size: 11px;"
            )
            self._hex.setVisible(show_hex)
            row.addWidget(self._hex, 0)

            self._refresh()

        def _refresh(self) -> None:
            r, g, b = self._rgb
            border = "#8892ad" if self._enabled_editing else "#3a3f52"
            self._swatch.setStyleSheet(
                f"QPushButton {{ background-color: rgb({r},{g},{b});"
                f" border: 1px solid {border}; border-radius: 3px; }}"
            )
            self._hex.setText("#{:02X}{:02X}{:02X}".format(r, g, b))
            self.setToolTip("" if not self._enabled_editing else f"{self._field_label}: click to change")

        def rgb(self) -> RGB:
            return self._rgb

        def set_rgb(self, rgb) -> None:
            self._rgb = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
            self._refresh()

        def setEditingEnabled(self, enabled: bool) -> None:
            self._enabled_editing = bool(enabled)
            self._swatch.setEnabled(self._enabled_editing)
            self._refresh()

        def _choose(self) -> None:
            if not self._enabled_editing:
                return
            start = ColorSelection(label_for_rgba((*self._rgb, 255)), (*self._rgb, 255))
            dialog = _SwatchPickerDialog(
                start,
                self._field_label,
                parent=self,
                picker_qss=self._picker_qss,
                library_qss=self._library_qss,
            )
            if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                return
            sel, _err = dialog.editor.value()
            if sel is None:
                return
            self.set_rgb(sel.rgb)
            self.colorChanged.emit(*self._rgb)

    class _SwatchPickerDialog(QtWidgets.QDialog):
        """Tiny modal wrapper around a ``_ColorEditor`` for the ColorButton."""

        def __init__(self, selection: ColorSelection, field_label: str, parent=None, *, picker_qss, library_qss) -> None:
            super().__init__(parent)
            self.setWindowTitle(f"{field_label}")
            self.setStyleSheet(picker_qss + _SWATCH_DIALOG_EXTRA_QSS)
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(14, 14, 14, 14)
            root.setSpacing(10)
            self.editor = _ColorEditor(
                field_label, selection, parent=self, alpha=False,
                library_qss=library_qss, picker_qss=picker_qss,
            )
            root.addWidget(self.editor)
            buttons = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.StandardButton.Ok
                | QtWidgets.QDialogButtonBox.StandardButton.Cancel
            )
            buttons.accepted.connect(self._on_ok)
            buttons.rejected.connect(self.reject)
            root.addWidget(buttons)

        def _on_ok(self) -> None:
            _sel, err = self.editor.value()
            if err:
                QtWidgets.QMessageBox.warning(self, "Color", err)
                return
            self.accept()

    ColorLibraryDialog = _ColorLibraryDialog
    ColorEditor = _ColorEditor
    ColorButton = _ColorButton
    _WIDGETS_BUILT = True


# Extra object-name styling so an embedded _ColorEditor looks right inside the
# minimal _SwatchPickerDialog (which has no dialog-level theme of its own).
_SWATCH_DIALOG_EXTRA_QSS = """
QComboBox {
    background-color: #171f33;
    border: 1px solid #424754;
    border-radius: 8px;
    color: #dae2fd;
    min-height: 30px;
    padding: 0 10px;
}
QLabel#miniLabel {
    color: #c2c6d6;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}
QLabel#hexValue {
    color: #adc6ff;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    min-width: 78px;
}
QPushButton#compactButton {
    min-height: 28px;
    min-width: 66px;
    background-color: #222a3d;
    color: #dae2fd;
    border: 1px solid #424754;
    border-radius: 8px;
}
QPushButton#compactButton:hover {
    background-color: #2d3550;
}
QFrame#colorSwatch {
    border: 1px solid #5e6475;
    border-radius: 10px;
    background-color: #171f33;
}
"""


def get_color_editor_class():
    """Return the ``ColorEditor`` Qt class, building it on first call."""
    _build_widget_classes()
    return ColorEditor


def get_color_library_dialog_class():
    _build_widget_classes()
    return ColorLibraryDialog


def get_color_button_class():
    """Return the ``ColorButton`` Qt class, building it on first call."""
    _build_widget_classes()
    return ColorButton


def make_color_editor(field_label: str, initial_color: ColorSelection, parent=None, **kwargs):
    """Convenience factory - builds the widget classes then instantiates."""
    _build_widget_classes()
    return ColorEditor(field_label, initial_color, parent, **kwargs)


def make_color_button(initial_rgb, parent=None, **kwargs):
    _build_widget_classes()
    return ColorButton(initial_rgb, parent, **kwargs)
