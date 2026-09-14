"""
Backdrop configuration tool for selected Harmony backdrops.

This module shows a PySide6 dialog inspired by the HTML mockup and applies
backdrop title and color updates to the current selection.

Author: Lilian Penzo
Version: 1.0
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any, List, Optional, Sequence, Tuple

# Put the script folder on sys.path so `from LP_colorpicker import ...` resolves
# regardless of where Harmony's interpreter starts (createPyObject does not add
# the file's directory reliably).
_env_script_dir = os.getenv("TOONBOOM_GLOBAL_SCRIPT_LOCATION", "").strip().replace("\\", "/")
_self_file = globals().get("__file__", "")
for _d in (
    os.path.dirname(os.path.abspath(_self_file)) if _self_file else "",
    _env_script_dir,
    (_env_script_dir.rstrip("/") + "/harmony") if _env_script_dir else "",
):
    if _d and _d not in sys.path:
        sys.path.insert(0, _d)

from ToonBoom import harmony

from LP_colorpicker import (  # noqa: E402
    ColorSelection,
    build_browser_catalog,
    get_color_editor_class,
)

WINDOW_TITLE = "Backdrop Tool"
HISTORY_LABEL = "Backdrop Tool"
WINDOW_MIN_WIDTH = 540

RGBA = Tuple[int, int, int, int]

DEFAULT_BACKDROP_COLOR: RGBA = (25, 25, 112, 255)
DEFAULT_TEXT_COLOR: RGBA = (255, 255, 255, 255)
TEXT_COLOR_ATTRS = (
    "title_font_colour",
    "description_font_colour",
)

@dataclass(frozen=True)
class BackdropFormState:
    apply_title: bool
    title: str
    apply_backdrop_color: bool
    backdrop_color: ColorSelection
    apply_text_color: bool
    text_color: ColorSelection
    create_backdrop: bool = False


@dataclass
class ApplySummary:
    selected_count: int = 0
    title_updates: int = 0
    color_updates: int = 0
    text_color_updates: int = 0
    unsupported_text_color: bool = False

    def to_message(self) -> str:
        lines = [
            f"Selected backdrops: {self.selected_count}",
            f"Titles updated: {self.title_updates}",
            f"Backdrop colors updated: {self.color_updates}",
            f"Text colors updated: {self.text_color_updates}",
        ]
        if self.unsupported_text_color:
            lines.append(
                "Text color is not available on the current Harmony Python backdrop API."
            )
        return "\n".join(lines)


def _selected_backdrops(scene) -> List[Any]:
    """Return selected backdrops across Harmony bridge variants."""
    selection = scene.selection
    try:
        return list(selection.backdrops.list())
    except Exception:
        try:
            return list(selection.backdrops)
        except Exception:
            return []


def _selected_nodes(scene) -> List[Any]:
    """Return currently selected nodes across Harmony bridge variants."""
    selection = scene.selection
    try:
        return list(selection.nodes.list())
    except Exception:
        try:
            return list(selection.nodes)
        except Exception:
            return []


def _to_harmony_colour(rgba: Sequence[int]):
    return harmony.Colour(*rgba)


def _backdrop_title(backdrop: Any) -> str:
    title = getattr(backdrop, "title", "")
    return str(title or "")


def _coerce_channel(value: Any) -> Optional[int]:
    try:
        channel = int(value)
    except Exception:
        return None
    return max(0, min(255, channel))


def _extract_rgba(value: Any) -> Optional[RGBA]:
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

    return None


def _apply_title(backdrop: Any, new_title: str) -> bool:
    if _backdrop_title(backdrop) == new_title:
        return False
    setattr(backdrop, "title", new_title)
    return True


def _apply_backdrop_color(backdrop: Any, color_value: RGBA) -> bool:
    new_color = _to_harmony_colour(color_value)
    try:
        current = getattr(backdrop, "colour")
        if _extract_rgba(current) == color_value:
            return False
    except Exception:
        pass
    setattr(backdrop, "colour", new_color)
    return True


def _apply_text_color(backdrop: Any, color_value: RGBA) -> Tuple[bool, bool]:
    new_color = _to_harmony_colour(color_value)
    applied = False
    supported = False
    for attr_name in TEXT_COLOR_ATTRS:
        if not hasattr(backdrop, attr_name):
            continue
        supported = True
        try:
            if _extract_rgba(getattr(backdrop, attr_name)) != color_value:
                setattr(backdrop, attr_name, new_color)
                applied = True
        except Exception:
            pass
    return applied, supported


def apply_changes(backdrops: Sequence[Any], state: BackdropFormState) -> ApplySummary:
    summary = ApplySummary(selected_count=len(backdrops))
    if not backdrops:
        return summary

    project = harmony.session().project
    project.history.begin(HISTORY_LABEL)
    try:
        for backdrop in backdrops:
            if state.apply_title and state.title:
                if _apply_title(backdrop, state.title):
                    summary.title_updates += 1

            if state.apply_backdrop_color:
                if _apply_backdrop_color(backdrop, state.backdrop_color.rgba):
                    summary.color_updates += 1

            if state.apply_text_color:
                changed, supported = _apply_text_color(backdrop, state.text_color.rgba)
                if changed:
                    summary.text_color_updates += 1
                if not supported:
                    summary.unsupported_text_color = True
    finally:
        project.history.end()

    return summary


_NODE_VIEW_W = 200      # approximate node box width in node-view units
_NODE_VIEW_H = 30       # approximate node box height in node-view units
_BACKDROP_PAD_X   = 100 # padding on the left and right sides
_BACKDROP_PAD_TOP = 80  # padding above the nodes
_BACKDROP_PAD_BOT = 60  # padding below the nodes


def _create_backdrop(scene, nodes: List[Any], state: "BackdropFormState") -> bool:
    """Create a new backdrop surrounding the bounding rect of selected nodes.

    Uses node.rect (official BackdropList API) when available; falls back to
    node.position.x/y + a fixed node size when not.
    """
    if not nodes:
        return False

    # ── Strategy 1: node.rect (documented in BackdropList.create() example) ──
    rect = None
    used_fallback = False
    for node in nodes:
        try:
            node_rect = node.rect
            if node_rect is None:
                continue
            if rect is None:
                rect = node_rect
            else:
                rect.add(node_rect)
        except Exception:
            pass

    # ── Strategy 2: build AllocatedRect2D from node.position.x / .y ─────────
    if rect is None:
        used_fallback = True
        xs: List[float] = []
        ys: List[float] = []
        for node in nodes:
            try:
                xs.append(float(node.position.x))
                ys.append(float(node.position.y))
            except Exception:
                pass

        if not xs:
            return False

        min_x = min(xs) - _BACKDROP_PAD_X
        min_y = min(ys) - _BACKDROP_PAD_TOP
        width  = max(xs) + _NODE_VIEW_W + _BACKDROP_PAD_X - min_x
        height = max(ys) + _NODE_VIEW_H + _BACKDROP_PAD_BOT - min_y

        try:
            rect = harmony.AllocatedRect2D(width, height, min_x, min_y)
        except Exception:
            return False

    if rect is None:
        return False

    # strategy 1 rects have no padding yet; strategy 2 already includes it.
    if not used_fallback:
        try:
            rect.expand(_BACKDROP_PAD_X, _BACKDROP_PAD_TOP, _BACKDROP_PAD_X, _BACKDROP_PAD_BOT)
        except Exception:
            pass

    # Resolve target group from the first node so nested groups work correctly.
    parent_group = scene.top
    try:
        parent_group = nodes[0].parent_group()
    except Exception:
        pass

    project = harmony.session().project
    project.history.begin(HISTORY_LABEL)
    try:
        new_backdrop = parent_group.backdrops.create(rect)
        if state.apply_title and state.title:
            try:
                new_backdrop.title = state.title
            except Exception:
                pass
        if state.apply_backdrop_color:
            try:
                new_backdrop.colour = _to_harmony_colour(state.backdrop_color.rgba)
            except Exception:
                pass
    finally:
        project.history.end()

    return True


def _show_popup(message: str, *, title: str = WINDOW_TITLE, warning: bool = False) -> None:
    """Display a Qt popup message when available, otherwise fallback to console."""
    try:
        from PySide6 import QtWidgets
    except Exception:
        print(message)
        return

    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])

    parent = QtWidgets.QApplication.activeWindow()
    if warning:
        QtWidgets.QMessageBox.warning(parent, title, message)
    else:
        QtWidgets.QMessageBox.information(parent, title, message)


def _launch_dialog(backdrops: Sequence[Any], nodes: Sequence[Any]) -> Optional[BackdropFormState]:
    try:
        from PySide6 import QtCore, QtWidgets
    except Exception as exc:
        print(f"[{WINDOW_TITLE}] PySide6 unavailable: {exc}")
        return None

    browser_colors, browser_by_name, browser_name_by_rgba = build_browser_catalog()

    def label_for_rgba(rgba: RGBA) -> str:
        return browser_name_by_rgba.get(rgba, "Custom")

    def color_from_backdrop(backdrop: Any, attr_name: str, fallback: RGBA) -> ColorSelection:
        try:
            rgba = _extract_rgba(getattr(backdrop, attr_name)) or fallback
        except Exception:
            rgba = fallback
        return ColorSelection(label_for_rgba(rgba), rgba)

    def build_initial_state() -> BackdropFormState:
        first_backdrop = backdrops[0] if backdrops else None
        title = ""
        backdrop_color = color_from_backdrop(first_backdrop, "colour", DEFAULT_BACKDROP_COLOR)
        text_color = color_from_backdrop(first_backdrop, TEXT_COLOR_ATTRS[0], DEFAULT_TEXT_COLOR)
        return BackdropFormState(
            apply_title=not bool(backdrops),
            title=title,
            apply_backdrop_color=True,
            backdrop_color=backdrop_color,
            apply_text_color=False,
            text_color=text_color,
            create_backdrop=not bool(backdrops),
        )

    initial = build_initial_state()
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    parent = QtWidgets.QApplication.activeWindow()

    # Colour picker widgets live in LP_colorpicker.py (shared with the Marker
    # tool). The Backdrop dialog's stylesheet styles them via their object names
    # (colorEditor / colorSwatch / colorNameCombo / compactButton / miniLabel /
    # hexValue), so the picker renders exactly as before.
    ColorEditor = get_color_editor_class()

    class BackdropDialog(QtWidgets.QDialog):
        def __init__(
            self,
            form_state: BackdropFormState,
            parent=None,
            *,
            has_backdrops: bool = False,
            has_nodes: bool = False,
        ) -> None:
            super().__init__(parent)
            self._initial_state = form_state
            self._has_backdrops = has_backdrops
            self._has_nodes = has_nodes
            self.setWindowTitle(WINDOW_TITLE)
            self.setMinimumWidth(WINDOW_MIN_WIDTH)
            self.resize(640, 380)
            self._build_ui()
            self._apply_theme()
            self._sync_enabled_state()

        def _build_ui(self) -> None:
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(16, 18, 16, 16)
            root.setSpacing(10)

            title = QtWidgets.QLabel(WINDOW_TITLE)
            title.setObjectName("dialogTitle")
            title.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
            root.addWidget(title)

            subtitle = QtWidgets.QLabel(
                "Use browser color names, the library table, the Qt picker, or direct RGBA values."
            )
            subtitle.setObjectName("dialogSubTitle")
            subtitle.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
            root.addWidget(subtitle)

            card = QtWidgets.QFrame()
            card.setObjectName("configCard")
            card_layout = QtWidgets.QVBoxLayout(card)
            card_layout.setContentsMargins(10, 10, 10, 10)
            card_layout.setSpacing(10)

            self.create_check = QtWidgets.QCheckBox()
            self.create_check.setChecked(self._initial_state.create_backdrop)
            card_layout.addWidget(self._build_create_row())

            self.title_check = QtWidgets.QCheckBox()
            self.title_check.setChecked(self._initial_state.apply_title)
            self.title_edit = QtWidgets.QLineEdit(self._initial_state.title)
            self.title_edit.setPlaceholderText("Enter title...")
            card_layout.addWidget(self._build_row("Title", self.title_check, self.title_edit))

            self.bg_check = QtWidgets.QCheckBox()
            self.bg_check.setChecked(self._initial_state.apply_backdrop_color)
            self.bg_editor = ColorEditor("Backdrop Color", self._initial_state.backdrop_color)
            card_layout.addWidget(self._build_row("Background Color", self.bg_check, self.bg_editor))
            root.addWidget(card)

            actions = QtWidgets.QVBoxLayout()
            actions.setSpacing(6)

            self.apply_btn = QtWidgets.QPushButton("Apply Changes")
            self.apply_btn.setObjectName("applyButton")
            self.apply_btn.clicked.connect(self._on_accept)
            actions.addWidget(self.apply_btn)

            self.reset_btn = QtWidgets.QPushButton("Reset Values")
            self.reset_btn.setObjectName("resetButton")
            self.reset_btn.clicked.connect(self._reset_form)
            actions.addWidget(self.reset_btn)

            self.cancel_btn = QtWidgets.QPushButton("Cancel")
            self.cancel_btn.setObjectName("secondaryButton")
            self.cancel_btn.clicked.connect(self.reject)
            actions.addWidget(self.cancel_btn)
            root.addLayout(actions)

            footer = QtWidgets.QLabel("Created by Lilian Penzo")
            footer.setObjectName("footerLabel")
            footer.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
            root.addWidget(footer)

            self.create_check.toggled.connect(self._sync_enabled_state)
            self.title_check.toggled.connect(self._sync_enabled_state)
            self.bg_check.toggled.connect(self._sync_enabled_state)

        def _build_create_row(self) -> QtWidgets.QWidget:
            row = QtWidgets.QWidget()
            row.setObjectName("rowWrap")
            layout = QtWidgets.QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(14)
            layout.addWidget(self.create_check, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
            desc = QtWidgets.QLabel("Create new backdrop from selected nodes")
            desc.setObjectName("fieldLabel")
            layout.addWidget(desc, 1)
            return row

        def _build_row(self, label_text: str, checkbox, field) -> QtWidgets.QWidget:
            row = QtWidgets.QWidget()
            row.setObjectName("rowWrap")
            layout = QtWidgets.QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(14)

            layout.addWidget(checkbox, 0, QtCore.Qt.AlignmentFlag.AlignTop)

            field_wrap = QtWidgets.QWidget()
            field_wrap.setObjectName("fieldWrap")
            field_layout = QtWidgets.QVBoxLayout(field_wrap)
            field_layout.setContentsMargins(0, 0, 0, 0)
            field_layout.setSpacing(6)

            label = QtWidgets.QLabel(label_text)
            label.setObjectName("fieldLabel")
            field_layout.addWidget(label)
            field_layout.addWidget(field)

            layout.addWidget(field_wrap, 1)
            return row

        def _sync_enabled_state(self) -> None:
            self.title_edit.setEnabled(self.title_check.isChecked())
            self.bg_editor.setEnabled(self.bg_check.isChecked())

        def _reset_form(self) -> None:
            self.create_check.setChecked(self._initial_state.create_backdrop)
            self.title_check.setChecked(self._initial_state.apply_title)
            self.title_edit.setText(self._initial_state.title)
            self.bg_check.setChecked(self._initial_state.apply_backdrop_color)
            self.bg_editor.reset()
            self._sync_enabled_state()

        def _on_accept(self) -> None:
            if self.bg_check.isChecked():
                _value, error = self.bg_editor.value()
                if error:
                    QtWidgets.QMessageBox.warning(self, WINDOW_TITLE, error)
                    return

            if self.create_check.isChecked():
                if not self._has_nodes:
                    QtWidgets.QMessageBox.warning(
                        self,
                        WINDOW_TITLE,
                        "No nodes selected.\nSelect at least one node in the node view first.",
                    )
                    return
            else:
                if not self._has_backdrops:
                    QtWidgets.QMessageBox.warning(
                        self,
                        WINDOW_TITLE,
                        "No backdrops selected.\nSelect at least one backdrop in the node view first.",
                    )
                    return

            self.accept()

        def _apply_theme(self) -> None:
            self.setStyleSheet(
                """
                QDialog {
                    background-color: #0b1326;
                    color: #dae2fd;
                    font-family: "Hanken Grotesk", "Segoe UI", sans-serif;
                }
                QLabel#dialogTitle {
                    color: #dae2fd;
                    font-size: 24px;
                    font-weight: 700;
                    letter-spacing: -0.5px;
                    margin-bottom: 2px;
                    background-color: transparent;
                }
                QLabel#dialogSubTitle {
                    color: #b9c8de;
                    font-size: 13px;
                    margin-bottom: 6px;
                    background-color: transparent;
                }
                QFrame#configCard {
                    background-color: transparent;
                    border: 1px solid transparent;
                    border-radius: 12px;
                }
                QWidget#rowWrap, QWidget#fieldWrap, QWidget#colorEditor {
                    background-color: transparent;
                }
                QLabel#fieldLabel, QLabel#miniLabel {
                    color: #c2c6d6;
                    font-family: "Consolas", "JetBrains Mono", monospace;
                    font-size: 11px;
                    font-weight: 600;
                    letter-spacing: 1px;
                    text-transform: uppercase;
                    background-color: transparent;
                }
                QLabel#hexValue {
                    color: #adc6ff;
                    font-family: "Consolas", "JetBrains Mono", monospace;
                    font-size: 12px;
                    font-weight: 600;
                    min-width: 92px;
                    background-color: transparent;
                }
                QLineEdit, QComboBox, QTableWidget {
                    background-color: #171f33;
                    border: 1px solid #424754;
                    border-radius: 8px;
                    color: #dae2fd;
                    font-size: 14px;
                }
                QLineEdit, QComboBox {
                    min-height: 34px;
                    padding: 0 12px;
                }
                QLineEdit:focus, QComboBox:focus, QTableWidget:focus {
                    border: 1px solid #4d8eff;
                }
                QLineEdit[invalid="true"] {
                    border: 1px solid #ff7b88;
                    background-color: #2b1820;
                }
                QLineEdit:disabled, QComboBox:disabled {
                    color: #8c909f;
                    background-color: #131b2e;
                }
                QComboBox::drop-down {
                    border: none;
                    width: 28px;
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
                QCheckBox {
                    spacing: 0px;
                }
                QCheckBox::indicator {
                    width: 20px;
                    height: 20px;
                    border: 2px solid #8c909f;
                    border-radius: 4px;
                    background: transparent;
                }
                QCheckBox::indicator:checked {
                    border-color: #4d8eff;
                    background: #4d8eff;
                }
                QFrame#colorSwatch {
                    border: 1px solid #5e6475;
                    border-radius: 10px;
                    background-color: #171f33;
                }
                QPushButton {
                    min-height: 34px;
                    border-radius: 12px;
                    font-family: "Consolas", "JetBrains Mono", monospace;
                    font-size: 12px;
                    font-weight: 600;
                    letter-spacing: 1px;
                }
                QPushButton#compactButton {
                    min-height: 30px;
                    min-width: 72px;
                    background-color: #222a3d;
                    color: #dae2fd;
                    border: 1px solid #424754;
                    border-radius: 10px;
                }
                QPushButton#applyButton {
                    background-color: #adc6ff;
                    color: #002e6a;
                    border: none;
                }
                QPushButton#applyButton:hover {
                    background-color: #c0d4ff;
                }
                QPushButton#resetButton {
                    background-color: #222a3d;
                    color: #c2c6d6;
                    border: 1px solid #424754;
                }
                QPushButton#secondaryButton {
                    background-color: transparent;
                    color: #8c909f;
                    border: 1px solid #424754;
                }
                QPushButton:pressed {
                    padding-top: 1px;
                }
                QLabel#footerLabel {
                    color: #3d4a63;
                    font-family: "Consolas", "JetBrains Mono", monospace;
                    font-size: 10px;
                    letter-spacing: 1px;
                    background-color: transparent;
                    margin-top: 4px;
                }
                """
            )

        def values(self) -> BackdropFormState:
            backdrop_color, _ = self.bg_editor.value()
            return BackdropFormState(
                apply_title=self.title_check.isChecked(),
                title=self.title_edit.text().strip(),
                apply_backdrop_color=self.bg_check.isChecked(),
                backdrop_color=backdrop_color or self._initial_state.backdrop_color,
                apply_text_color=False,
                text_color=self._initial_state.text_color,
                create_backdrop=self.create_check.isChecked(),
            )

    dialog = BackdropDialog(
        initial,
        parent=parent,
        has_backdrops=bool(backdrops),
        has_nodes=bool(nodes),
    )
    result = dialog.exec()
    values = dialog.values()
    dialog.deleteLater()
    del dialog
    if result != QtWidgets.QDialog.DialogCode.Accepted:
        return None
    return values


def main() -> str:
    scene = harmony.session().project.scene
    backdrops = _selected_backdrops(scene)
    nodes = _selected_nodes(scene)

    form_state = _launch_dialog(backdrops, nodes)
    if form_state is None:
        message = "Set Backdrops cancelled."
        print(message)
        return message

    if form_state.create_backdrop:
        success = _create_backdrop(scene, nodes, form_state)
        message = "Backdrop created." if success else "Failed to create backdrop: no node bounds found."
        print(message)
        return message

    if not any(
        (
            form_state.apply_title,
            form_state.apply_backdrop_color,
            form_state.apply_text_color,
        )
    ):
        message = "No options enabled. Nothing changed."
        print(message)
        return message

    summary = apply_changes(backdrops, form_state)
    message = summary.to_message()
    print(message)
    return message


if __name__ == "__main__":
    main()