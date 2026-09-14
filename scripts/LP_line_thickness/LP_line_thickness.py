"""LP_line_thickness.py

Line Thickness Tool for Toon Boom Harmony.
Modifies the multLineArtThickness attribute on selected READ nodes.

Modes:
    - Animate      : Links thickness to a shared BEZIER column and writes
                      interpolated values between keyframes.
    - Constant     : Sets a static thickness value and unlinks any column.
    - Reset Values : Restores default node attributes and removes tool columns
                      when available.

Author: Lilian Penzo
Version: 1.0
"""

from __future__ import annotations

import os
import sys
from typing import Any, List, Optional

# Put the script folder on sys.path so Harmony's Python resolves this
# module's own directory (createPyObject does not add it reliably).
_env_script_dir = os.getenv("TOONBOOM_GLOBAL_SCRIPT_LOCATION", "").strip().replace("\\", "/")
_self_file = globals().get("__file__", "")
for _d in (
    os.path.dirname(os.path.abspath(_self_file)) if _self_file else "",
    _env_script_dir,
    (_env_script_dir.rstrip("/") + "/harmony") if _env_script_dir else "",
):
    if _d and _d not in sys.path:
        sys.path.insert(0, _d)

from ToonBoom import harmony  # noqa: E402

WINDOW_TITLE        = "Line Thickness"
HISTORY_LABEL       = "Line Thickness"
WINDOW_MIN_WIDTH    = 380

ATTR_THICKNESS      = "MULT_LINE_ART_THICKNESS"
ATTR_ADJUST         = "ADJUST_PENCIL_THICKNESS"
ATTR_ZOOM           = "ZOOM_INDEPENDENT_LINE_ART_THICKNESS"
ATTR_NORMAL         = "NORMAL_LINE_ART_THICKNESS"
ATTR_ZOOM_SCALE_DEP = "Scale Dependent"
ATTR_ZOOM_SCALE_INDEP = "Scale Independent"

JS_ATTR_THICKNESS    = "multLineArtThickness"
JS_ATTR_ADJUST       = "adjustPencilThickness"
JS_ATTR_ZOOM         = "zoomIndependentLineArtThickness"

COLUMN_PREFIX = "LT"
COLUMN_SEPARATOR = "_"
MAIN_NODE_NAME_SPLIT_TOKEN = "_"
MAIN_NODE_NAME_PART_INDEX = 1
MAIN_NODE_NAME_USE_REMAINDER = True
LOG_LT_STEPS = True

DEFAULT_THICKNESS   = 1.0


def _lt_log(step: str, detail: Optional[str] = None) -> None:
    """Print formatted LT execution step logs when enabled."""
    if not LOG_LT_STEPS:
        return
    if detail:
        print(f"[LT] {step}: {detail}")
    else:
        print(f"[LT] {step}")


def _current_frame(scene: Any) -> int:
    """Return the active playback frame (1-based)."""
    for attr_name in ("frame_current", "current_frame", "currentFrame"):
        try:
            if not hasattr(scene, attr_name):
                continue
            val = getattr(scene, attr_name)
            if callable(val):
                val = val()
            return max(1, int(float(str(val))))
        except Exception:
            pass
    return 1


def _collect_read_from_group(group: Any, result: List[Any], depth: int = 0) -> None:
    """Recursively walk a GROUP node and append READ nodes to *result*."""
    if depth > 10:
        return
    try:
        for nd in group.nodes:
            nd_type = str(getattr(nd, "type", "")).upper()
            if nd_type == "READ":
                result.append(nd)
            elif nd_type == "GROUP":
                _collect_read_from_group(nd, result, depth + 1)
    except Exception:
        pass


def _get_selected_read_nodes(scene: Any) -> List[Any]:
    """Return all READ nodes from the current selection (groups included)."""
    result: List[Any] = []
    try:
        selection = scene.selection
        try:
            selected = list(selection.nodes.list())
        except Exception:
            selected = list(getattr(selection, "nodes", []))
    except Exception:
        return result

    for nd in selected:
        nd_type = str(getattr(nd, "type", "")).upper()
        if nd_type == "READ":
            result.append(nd)
        elif nd_type == "GROUP":
            _collect_read_from_group(nd, result)

    return result


def _get_main_selected_node(scene: Any) -> Optional[Any]:
    """Return the first directly selected node (READ or GROUP)."""
    try:
        selection = scene.selection
        try:
            selected = list(selection.nodes.list())
        except Exception:
            selected = list(getattr(selection, "nodes", []))
    except Exception:
        return None

    if not selected:
        return None
    return selected[0]


def _column_name_for_node(node: Any) -> str:
    """Return BEZIER column name from selected-node naming rules."""
    raw_name = str(getattr(node, "name", "node"))
    token = str(MAIN_NODE_NAME_SPLIT_TOKEN)

    base_name = raw_name
    try:
        if token:
            parts = raw_name.split(token)
            idx = int(MAIN_NODE_NAME_PART_INDEX)
            if 0 <= idx < len(parts):
                if bool(MAIN_NODE_NAME_USE_REMAINDER):
                    candidate = token.join(parts[idx:]).strip()
                else:
                    candidate = str(parts[idx]).strip()
                if candidate:
                    base_name = candidate
    except Exception:
        base_name = raw_name

    prefix = str(COLUMN_PREFIX).strip()
    sep = str(COLUMN_SEPARATOR)
    if not prefix:
        return base_name
    return f"{prefix}{sep}{base_name}"


def _is_tool_column_name(col_name: str) -> bool:
    """Return True when a column name matches this tool's configured prefix."""
    name = str(col_name or "").strip().lower()
    prefix = str(COLUMN_PREFIX or "").strip().lower()
    sep = str(COLUMN_SEPARATOR or "")
    if not prefix:
        return False
    return name.startswith(f"{prefix}{sep}")


def _fixed_prefix_text() -> str:
    """Return non-editable prefix text shown before editable column suffix."""
    prefix = str(COLUMN_PREFIX).strip()
    if not prefix:
        return ""
    return f"{prefix}{str(COLUMN_SEPARATOR)}"


def _strip_fixed_prefix(col_name: str) -> str:
    """Return editable suffix by removing fixed prefix if present."""
    full = str(col_name or "").strip()
    fixed = _fixed_prefix_text()
    if fixed and full.startswith(fixed):
        return full[len(fixed):]
    return full


def _compose_column_name(editable_suffix: str) -> str:
    """Compose final column name using fixed prefix + editable suffix."""
    suffix = str(editable_suffix or "").strip()
    fixed = _fixed_prefix_text()
    if fixed:
        return f"{fixed}{suffix}" if suffix else fixed.rstrip(str(COLUMN_SEPARATOR))
    return suffix


def _get_attr(node: Any, attr_name: str) -> Optional[Any]:
    """Safely return a node attribute object, or None on failure."""
    try:
        return node.attributes[attr_name]
    except Exception:
        return None


def _get_thickness_value(node: Any, frame: int) -> float:
    """Read the current multLineArtThickness from a READ node."""
    attr = _get_attr(node, ATTR_THICKNESS)
    if attr is None:
        return DEFAULT_THICKNESS
    for call in (lambda: attr.value(frame), lambda: attr.value()):
        try:
            val = call()
            if val is not None:
                return max(0.0, float(val))
        except Exception:
            pass
    return DEFAULT_THICKNESS


def _node_is_animated(node: Any) -> bool:
    """Return True if multLineArtThickness is linked to a column."""
    attr = _get_attr(node, ATTR_THICKNESS)
    if attr is None:
        return False
    try:
        return getattr(attr, "column", None) is not None
    except Exception:
        return False


def _ensure_attributes_enabled(node: Any, frame: int) -> None:
    """Enable adjustPencilThickness and set zoom mode to Scale Independent."""
    adj_attr = _get_attr(node, ATTR_ADJUST)
    if adj_attr is not None:
        try:
            if not bool(adj_attr.value(frame)):
                adj_attr.set_localvalue(True)
        except Exception:
            try:
                adj_attr.set_localvalue(True)
            except Exception:
                pass

    zoom_attr = _get_attr(node, ATTR_ZOOM)
    if zoom_attr is not None:
        try:
            if str(zoom_attr.value(frame)) != ATTR_ZOOM_SCALE_INDEP:
                zoom_attr.set_localvalue(ATTR_ZOOM_SCALE_INDEP)
        except Exception:
            try:
                zoom_attr.set_localvalue(ATTR_ZOOM_SCALE_INDEP)
            except Exception:
                pass


def _unlink_attr(attr: Any) -> None:
    """Unlink any column from an attribute using the official unlink() API."""
    try:
        attr.unlink()
    except Exception:
        try:
            attr.column = None
        except Exception:
            pass


def _link_node_attr(node_path: Any, attr_name: str, col_name: str) -> bool:
    """Link a node attribute to a column using Harmony's JavaScript bridge."""
    try:
        js = harmony.session().javascript
        js_code = """
        function lp_link_attr(node_path, attr_name, col_name) {
            try {
                node.linkAttr(node_path, attr_name, col_name);
                return true;
            } catch (e) {
                return false;
            }
        }
        """
        raw = js.call_function(js_code, "lp_link_attr", [str(node_path), str(attr_name), str(col_name)])
        return bool(raw) if isinstance(raw, bool) else str(raw).lower() == "true"
    except Exception:
        return False


def _unlink_node_attr(node_path: Any, attr_name: str) -> bool:
    """Unlink a node attribute from a column using Harmony's JavaScript bridge."""
    try:
        js = harmony.session().javascript
        js_code = """
        function lp_unlink_attr(node_path, attr_name) {
            try {
                node.unlinkAttr(node_path, attr_name);
                return true;
            } catch (e) {
                return false;
            }
        }
        """
        raw = js.call_function(js_code, "lp_unlink_attr", [str(node_path), str(attr_name)])
        return bool(raw) if isinstance(raw, bool) else str(raw).lower() == "true"
    except Exception:
        return False


def _node_attr_name(attr_name: str) -> str:
    """Map internal attribute keys to Harmony node API keywords."""
    if attr_name == ATTR_THICKNESS:
        return JS_ATTR_THICKNESS
    if attr_name == ATTR_ADJUST:
        return JS_ATTR_ADJUST
    if attr_name == ATTR_ZOOM:
        return JS_ATTR_ZOOM
    return attr_name


def _link_attr_to_column(attr: Any, col_obj: Any, col_name: str) -> bool:
    """Link an attribute to a column, using object and name fallbacks."""
    try:
        attr.unlink()
    except Exception:
        pass

    for candidate in (col_obj, col_name):
        try:
            if candidate is None:
                continue
            attr.column = candidate
            linked_name = _column_name_from_ref(getattr(attr, "column", None))
            if linked_name and linked_name.strip().lower() == str(col_name).strip().lower():
                return True
        except Exception:
            pass

    try:
        attr.column_name = col_name
        linked_name = _column_name_from_ref(getattr(attr, "column", None))
        if linked_name and linked_name.strip().lower() == str(col_name).strip().lower():
            return True
    except Exception:
        pass

    return False


def _column_name_from_ref(col_ref: Any) -> Optional[str]:
    """Extract a column name from a column reference object or string."""
    if col_ref is None:
        return None

    if callable(col_ref):
        try:
            col_ref = col_ref()
        except Exception:
            return None

    if isinstance(col_ref, str):
        name = col_ref.strip()
        return name or None

    for attr_name in ("name", "column_name", "columnName"):
        try:
            raw = getattr(col_ref, attr_name)
            raw = raw() if callable(raw) else raw
            if raw is None:
                continue
            name = str(raw).strip()
            if name:
                return name
        except Exception:
            pass
    return None


def _delete_column(scene: Any, col_name: str) -> bool:
    """Delete a column by name using best-effort API fallbacks."""
    if not col_name:
        return False

    cols = getattr(scene, "columns", None)
    if cols is None:
        return False

    for method_name in ("delete", "remove", "erase"):
        method = getattr(cols, method_name, None)
        if callable(method):
            try:
                method(col_name)
                return True
            except Exception:
                pass

    try:
        del cols[col_name]
        return True
    except Exception:
        pass

    col_obj = None
    try:
        col_obj = cols[col_name]
    except Exception:
        col_obj = None

    if col_obj is not None:
        for method_name in ("delete", "remove"):
            method = getattr(col_obj, method_name, None)
            if callable(method):
                try:
                    method()
                    return True
                except Exception:
                    pass

    return False


def _unlink_thickness_column_in_scene(scene: Any, col_name: str) -> int:
    """Unlink a target thickness column from all READ nodes in the scene.

    Returns the number of attributes unlinked.
    """
    if not col_name:
        return 0

    target = str(col_name).strip().lower()
    if not target:
        return 0

    unlinked_count = 0

    def _walk_nodes(container: Any) -> None:
        nonlocal unlinked_count
        try:
            nodes_iter = list(container)
        except Exception:
            return

        for nd in nodes_iter:
            try:
                nd_type = str(getattr(nd, "type", "")).upper()
            except Exception:
                nd_type = ""

            if nd_type == "READ":
                th_attr = _get_attr(nd, ATTR_THICKNESS)
                if th_attr is None:
                    continue
                linked_name = _column_name_from_ref(getattr(th_attr, "column", None))
                if linked_name and linked_name.strip().lower() == target:
                    _unlink_attr(th_attr)
                    unlinked_count += 1
            elif nd_type == "GROUP":
                _walk_nodes(getattr(nd, "nodes", []))

    _walk_nodes(getattr(scene, "nodes", []))
    return unlinked_count


def _write_interpolated_keyframes(col: Any, frame: int, value: float) -> None:
    """Write keyframe value then linearly interpolate between keyframes.

    Mirrors the JS `interpolateKeyframes` approach:
      1. write/update the value at `frame`
      2. read all key points from the BEZIER column
      3. fill intermediate frames linearly between each consecutive key pair
    """

    def _as_float(raw: Any) -> Optional[float]:
        try:
            return float(raw)
        except Exception:
            return None

    def _read_point_xy(point: Any) -> Optional[tuple[float, float]]:
        # Supports point objects, tuples, or dict-like values.
        if isinstance(point, (tuple, list)) and len(point) >= 2:
            x = _as_float(point[0])
            y = _as_float(point[1])
            if x is not None and y is not None:
                return x, y

        if isinstance(point, dict):
            x = _as_float(point.get("x", point.get("frame", point.get("time"))))
            y = _as_float(point.get("y", point.get("value")))
            if x is not None and y is not None:
                return x, y

        x_fields = ("x", "frame", "time")
        y_fields = ("y", "value")

        x_val = None
        y_val = None

        for name in x_fields:
            if not hasattr(point, name):
                continue
            attr = getattr(point, name)
            x_val = _as_float(attr() if callable(attr) else attr)
            if x_val is not None:
                break

        for name in y_fields:
            if not hasattr(point, name):
                continue
            attr = getattr(point, name)
            y_val = _as_float(attr() if callable(attr) else attr)
            if y_val is not None:
                break

        if x_val is None or y_val is None:
            return None
        return x_val, y_val

    def _collect_key_points() -> List[tuple[int, float]]:
        points: List[tuple[int, float]] = []

        # API style 1: indexed point access (similar to JS func.* API)
        count = None
        for count_name in (
            "number_of_points",
            "numberOfPoints",
            "point_count",
            "pointCount",
            "count_points",
        ):
            fn = getattr(col, count_name, None)
            if callable(fn):
                try:
                    raw_count = _as_float(fn())
                    if raw_count is None:
                        continue
                    count = int(raw_count)
                    break
                except Exception:
                    pass

        if isinstance(count, int) and count > 0:
            x_getter = None
            y_getter = None
            for x_name in ("point_x", "pointX", "point_frame", "pointFrame"):
                fn = getattr(col, x_name, None)
                if callable(fn):
                    x_getter = fn
                    break
            for y_name in ("point_y", "pointY", "point_value", "pointValue"):
                fn = getattr(col, y_name, None)
                if callable(fn):
                    y_getter = fn
                    break

            if x_getter is not None and y_getter is not None:
                for i in range(count):
                    try:
                        px = _as_float(x_getter(i))
                        py = _as_float(y_getter(i))
                        if px is None or py is None:
                            continue
                        points.append((int(round(px)), float(py)))
                    except Exception:
                        pass

        # API style 2: iterable point container.
        if not points:
            for points_attr in ("points", "keyframes", "keys"):
                seq = getattr(col, points_attr, None)
                if seq is None:
                    continue
                try:
                    for pt in seq:
                        xy = _read_point_xy(pt)
                        if xy is None:
                            continue
                        points.append((int(round(xy[0])), float(xy[1])))
                    if points:
                        break
                except Exception:
                    continue

        # Deduplicate same-frame entries by keeping the latest value.
        dedup = {}
        for fr, val in points:
            dedup[int(fr)] = float(val)

        return sorted(dedup.items(), key=lambda p: p[0])

    target_frame = int(frame)
    target_value = float(value)

    prefs = None
    orig_const = None
    try:
        prefs = harmony.session().preferences
        orig_const = bool(prefs["SP_CONSTANT_SEGMENT"].value)
        if orig_const:
            prefs["SP_CONSTANT_SEGMENT"] = False
    except Exception:
        prefs = None

    try:
        col[target_frame] = target_value
    except Exception as exc:
        print(f"[LT] Failed to write keyframe value: {exc}")
        if prefs is not None and orig_const:
            try:
                prefs["SP_CONSTANT_SEGMENT"] = True
            except Exception:
                pass
        return

    points = _collect_key_points()
    if len(points) < 2:
        if prefs is not None and orig_const:
            try:
                prefs["SP_CONSTANT_SEGMENT"] = True
            except Exception:
                pass
        return

    for i in range(len(points) - 1):
        frame1, value1 = points[i]
        frame2, value2 = points[i + 1]

        if frame2 <= frame1 + 1:
            continue

        increment = (value2 - value1) / float(frame2 - frame1)
        for current_frame in range(frame1 + 1, frame2):
            interpolated_value = value1 + (increment * (current_frame - frame1))
            try:
                col[current_frame] = interpolated_value
            except Exception as exc:
                print(f"[LT] Failed to set interpolated frame {current_frame}: {exc}")

    if prefs is not None and orig_const:
        try:
            prefs["SP_CONSTANT_SEGMENT"] = True
        except Exception:
            pass


def _apply_animated(nodes: List[Any], value: float, frame: int, column_name: Optional[str] = None) -> None:
    """Animate mode: create/reuse BEZIER column, write interpolated values,
    and link every node thickness attribute to that shared column.
    """
    if not nodes:
        _lt_log("Animate", "No nodes to process")
        return

    project = harmony.session().project
    scene   = project.scene
    _lt_log("Animate", f"Start (nodes={len(nodes)}, frame={frame}, value={value})")
    project.history.begin(HISTORY_LABEL)
    try:
        col_name = str(column_name or "").strip() or _column_name_for_node(nodes[0])
        _lt_log("Animate", f"Column target '{col_name}'")

        shared_col = None
        try:
            shared_col = scene.columns[col_name]
            _lt_log("Animate", f"Reusing existing column '{col_name}'")
        except Exception:
            shared_col = None

        if shared_col is None:
            try:
                shared_col = scene.columns.create("BEZIER", col_name)
                _lt_log("Animate", f"Created column '{col_name}'")
            except Exception as exc:
                print(f"[LT] Failed to create column '{col_name}': {exc}")
                return

        _write_interpolated_keyframes(shared_col, frame, value)
        _lt_log("Animate", "Interpolated values written")

        linked_count = 0
        for nd in nodes:
            _ensure_attributes_enabled(nd, frame)
            try:
                if _link_node_attr(nd, _node_attr_name(ATTR_THICKNESS), col_name):
                    linked_count += 1
                    continue
            except Exception as exc:
                print(f"[LT] Failed to link column to {getattr(nd, 'name', '?')}: {exc}")

            th_attr = _get_attr(nd, ATTR_THICKNESS)
            if th_attr is None:
                continue
            try:
                if _link_attr_to_column(th_attr, shared_col, col_name):
                    linked_count += 1
            except Exception as exc:
                print(f"[LT] Failed to link column to {getattr(nd, 'name', '?')}: {exc}")
        _lt_log("Animate", f"Linked {linked_count}/{len(nodes)} READ nodes to '{col_name}'")
        _lt_log("Animate", "Completed")

    finally:
        project.history.end()


def _apply_constant(nodes: List[Any], value: float, frame: int) -> None:
    """Constant mode: unlink columns and apply a static thickness value."""
    if not nodes:
        _lt_log("Constant", "No nodes to process")
        return

    project = harmony.session().project
    _lt_log("Constant", f"Start (nodes={len(nodes)}, frame={frame}, value={value})")
    project.history.begin(HISTORY_LABEL)
    try:
        for nd in nodes:
            _ensure_attributes_enabled(nd, frame)
            if not _unlink_node_attr(nd, _node_attr_name(ATTR_THICKNESS)):
                th_attr = _get_attr(nd, ATTR_THICKNESS)
                if th_attr is not None:
                    _unlink_attr(th_attr)
            th_attr = _get_attr(nd, ATTR_THICKNESS)
            if th_attr is None:
                continue
            try:
                th_attr.set_localvalue(value)
            except Exception:
                pass
        _lt_log("Constant", "Completed")
    finally:
        project.history.end()


def _reset_nodes(nodes: List[Any]) -> None:
    """Restore nodes to requested reset state and remove tool LT columns."""
    if not nodes:
        _lt_log("Reset", "No nodes to process")
        return

    project = harmony.session().project
    scene = project.scene
    _lt_log("Reset", f"Start ({len(nodes)} nodes)")
    project.history.begin(HISTORY_LABEL + " Reset")
    try:
        linked_columns_to_delete: List[str] = []

        for nd in nodes:
            # Thickness attribute: unlink column and restore default 1.0
            th_attr = _get_attr(nd, ATTR_THICKNESS)
            if th_attr is not None:
                # Track linked tool columns before unlinking.
                linked_name = _column_name_from_ref(getattr(th_attr, "column", None))
                if linked_name and _is_tool_column_name(linked_name):
                    linked_columns_to_delete.append(linked_name)
                if not _unlink_node_attr(nd, _node_attr_name(ATTR_THICKNESS)):
                    _unlink_attr(th_attr)
                try:
                    th_attr.set_localvalue(DEFAULT_THICKNESS)
                except Exception:
                    pass

            # Adjust Pencil Line Thickness: unchecked (False)
            adj_attr = _get_attr(nd, ATTR_ADJUST)
            if adj_attr is not None:
                if not _unlink_node_attr(nd, _node_attr_name(ATTR_ADJUST)):
                    _unlink_attr(adj_attr)
                try:
                    adj_attr.set_localvalue(False)
                except Exception:
                    pass

            # Normal Line Art Thickness: checked (True)
            normal_attr = _get_attr(nd, ATTR_NORMAL)
            if normal_attr is not None:
                _unlink_attr(normal_attr)
                try:
                    normal_attr.set_localvalue(True)
                except Exception:
                    pass

            # Zoom mode: Scale Independent
            zoom_attr = _get_attr(nd, ATTR_ZOOM)
            if zoom_attr is not None:
                if not _unlink_node_attr(nd, _node_attr_name(ATTR_ZOOM)):
                    _unlink_attr(zoom_attr)
                for val in (ATTR_ZOOM_SCALE_INDEP, "Scale Independent"):
                    try:
                        zoom_attr.set_localvalue(val)
                        break
                    except Exception:
                        pass

        for col_name in sorted(set(linked_columns_to_delete)):
            _lt_log("Reset", f"Unlink '{col_name}'")
            _unlink_thickness_column_in_scene(scene, col_name)
            if not _delete_column(scene, col_name):
                print(f"[LT] Could not delete column '{col_name}' during reset.")
            else:
                _lt_log("Reset", f"Deleted '{col_name}'")
            _lt_log("Reset", "Done")
    finally:
        project.history.end()


_STYLESHEET = """
QDialog {
    background-color: #0b1326;
    color: #dae2fd;
    font-family: "Hanken Grotesk", "Segoe UI", sans-serif;
}
QLabel#dialogTitle {
    color: #dae2fd;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.5px;
    margin-bottom: 2px;
    background-color: transparent;
}
QFrame#configCard {
    background-color: #111827;
    border: 1px solid #2d3550;
    border-radius: 12px;
}
QWidget#indentWrap, QWidget#fieldWrap {
    background-color: transparent;
}
QLabel#fieldLabel {
    color: #c2c6d6;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
    background-color: transparent;
}
QFrame#separator {
    color: #2d3550;
    background-color: #2d3550;
    border: none;
    max-height: 1px;
}
QRadioButton#modeRadio {
    color: #dae2fd;
    font-size: 14px;
    font-weight: 600;
    spacing: 8px;
    background-color: transparent;
}
QRadioButton#modeRadio::indicator {
    width: 16px;
    height: 16px;
    border-radius: 8px;
    border: 2px solid #8c909f;
    background: transparent;
}
QRadioButton#modeRadio::indicator:checked {
    border-color: #4d8eff;
    background: #4d8eff;
}
QRadioButton#modeRadio:disabled {
    color: #4a5068;
}
QDoubleSpinBox#valueSpinBox, QSpinBox#valueSpinBox {
    background-color: #171f33;
    border: 1px solid #424754;
    border-radius: 8px;
    color: #dae2fd;
    font-size: 14px;
    min-height: 34px;
    padding: 0 10px;
    min-width: 100px;
}
QDoubleSpinBox#valueSpinBox:focus, QSpinBox#valueSpinBox:focus {
    border: 1px solid #4d8eff;
}
QDoubleSpinBox#valueSpinBox:disabled, QSpinBox#valueSpinBox:disabled {
    color: #4a5068;
    background-color: #0e1520;
    border-color: #1e2640;
}
QDoubleSpinBox#valueSpinBox::up-button, QDoubleSpinBox#valueSpinBox::down-button,
QSpinBox#valueSpinBox::up-button, QSpinBox#valueSpinBox::down-button {
    background-color: #222a3d;
    border-left: 1px solid #424754;
    width: 18px;
}
QDoubleSpinBox#valueSpinBox::up-button:hover, QDoubleSpinBox#valueSpinBox::down-button:hover,
QSpinBox#valueSpinBox::up-button:hover, QSpinBox#valueSpinBox::down-button:hover {
    background-color: #2d3550;
}
QLineEdit#nameField {
    background-color: #0e1520;
    border: 1px solid #2d3550;
    border-radius: 8px;
    color: #6b7894;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 13px;
    min-height: 34px;
    padding: 0 12px;
}
QLineEdit#prefixField {
    background-color: #0e1520;
    border: 1px solid #2d3550;
    border-radius: 8px;
    color: #dae2fd;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 13px;
    min-height: 34px;
    max-width: 90px;
    padding: 0 10px;
}
QPushButton {
    min-height: 36px;
    border-radius: 10px;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 1px;
    min-width: 90px;
}
QPushButton#applyButton {
    background-color: #adc6ff;
    color: #002e6a;
    border: none;
}
QPushButton#applyButton:hover {
    background-color: #c0d4ff;
}
QPushButton#cancelButton {
    background-color: transparent;
    color: #8c909f;
    border: 1px solid #3d455a;
}
QPushButton#cancelButton:hover {
    background-color: #1a2235;
}
QPushButton:pressed {
    padding-top: 1px;
}
QLabel#footerLabel {
    color: #2c3652;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 10px;
    letter-spacing: 1px;
    background-color: transparent;
    margin-top: 4px;
}
"""


def _launch_dialog(nodes: List[Any], current_frame_val: int, main_selected_node: Optional[Any] = None) -> None:
    try:
        from PySide6 import QtCore, QtWidgets
    except Exception as exc:
        print(f"[{WINDOW_TITLE}] PySide6 unavailable: {exc}")
        return

    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    parent = QtWidgets.QApplication.activeWindow()

    first_node        = nodes[0]
    source_node       = main_selected_node if main_selected_node is not None else first_node
    col_name_display  = _column_name_for_node(source_node)
    col_name_suffix_default = _strip_fixed_prefix(col_name_display)
    col_prefix_default = str(COLUMN_PREFIX).strip()
    initial_value     = _get_thickness_value(first_node, current_frame_val)
    start_animated    = _node_is_animated(first_node)

    class LineThicknessDialog(QtWidgets.QDialog):
        def __init__(self, parent_wgt=None) -> None:
            super().__init__(parent_wgt)
            self.setWindowTitle(WINDOW_TITLE)
            self.setMinimumWidth(WINDOW_MIN_WIDTH)
            self._build_ui()
            self.setStyleSheet(_STYLESHEET)
            self._sync_state()

        def _build_ui(self) -> None:
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(18, 20, 18, 16)
            root.setSpacing(12)

            title_lbl = QtWidgets.QLabel(WINDOW_TITLE)
            title_lbl.setObjectName("dialogTitle")
            title_lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
            root.addWidget(title_lbl)

            card = QtWidgets.QFrame()
            card.setObjectName("configCard")
            card_layout = QtWidgets.QVBoxLayout(card)
            card_layout.setContentsMargins(16, 16, 16, 16)
            card_layout.setSpacing(12)

            self.btn_group = QtWidgets.QButtonGroup(self)

            self.radio_animate = QtWidgets.QRadioButton("Animate")
            self.radio_animate.setObjectName("modeRadio")
            self.radio_animate.setChecked(start_animated)
            self.btn_group.addButton(self.radio_animate)
            card_layout.addWidget(self.radio_animate)

            anim_wrap = QtWidgets.QWidget()
            anim_wrap.setObjectName("indentWrap")
            anim_layout = QtWidgets.QVBoxLayout(anim_wrap)
            anim_layout.setContentsMargins(24, 0, 0, 0)
            anim_layout.setSpacing(8)

            anim_row = QtWidgets.QHBoxLayout()
            anim_row.setSpacing(14)

            self.spin_anim_val = self._make_double_spin(initial_value)
            anim_row.addWidget(self._labeled_field("VALUE", self.spin_anim_val))

            self.spin_frame = QtWidgets.QSpinBox()
            self.spin_frame.setObjectName("valueSpinBox")
            self.spin_frame.setRange(1, 9999)
            self.spin_frame.setValue(current_frame_val)
            anim_row.addWidget(self._labeled_field("FRAME", self.spin_frame))
            anim_row.addStretch(1)

            anim_layout.addLayout(anim_row)

            name_row = QtWidgets.QHBoxLayout()
            name_row.setSpacing(10)
            self.prefix_edit = QtWidgets.QLineEdit(col_prefix_default)
            self.prefix_edit.setObjectName("prefixField")
            self.prefix_edit.setPlaceholderText("Prefix")
            name_row.addWidget(self._labeled_field("PREFIX", self.prefix_edit))

            self.name_lbl = QtWidgets.QLabel("NAME")
            self.name_lbl.setObjectName("fieldLabel")
            name_row.addWidget(self.name_lbl)

            self.name_edit = QtWidgets.QLineEdit(col_name_suffix_default)
            self.name_edit.setObjectName("nameField")
            self.name_edit.setReadOnly(False)
            name_row.addWidget(self.name_edit, 1)
            anim_layout.addLayout(name_row)

            card_layout.addWidget(anim_wrap)

            card_layout.addWidget(self._separator())

            self.radio_const = QtWidgets.QRadioButton("Constant")
            self.radio_const.setObjectName("modeRadio")
            self.radio_const.setChecked(not start_animated)
            self.btn_group.addButton(self.radio_const)
            card_layout.addWidget(self.radio_const)

            const_wrap = QtWidgets.QWidget()
            const_wrap.setObjectName("indentWrap")
            const_row = QtWidgets.QHBoxLayout(const_wrap)
            const_row.setContentsMargins(24, 0, 0, 0)
            const_row.setSpacing(14)

            self.spin_const_val = self._make_double_spin(initial_value)
            const_row.addWidget(self._labeled_field("VALUE", self.spin_const_val))
            const_row.addStretch(1)

            card_layout.addWidget(const_wrap)

            card_layout.addWidget(self._separator())

            self.radio_reset = QtWidgets.QRadioButton("Reset Values")
            self.radio_reset.setObjectName("modeRadio")
            self.radio_reset.setChecked(False)
            self.btn_group.addButton(self.radio_reset)
            card_layout.addWidget(self.radio_reset)

            card_layout.addWidget(self._separator())

            root.addWidget(card)

            btn_row = QtWidgets.QHBoxLayout()
            btn_row.setSpacing(8)

            self.cancel_btn = QtWidgets.QPushButton("Cancel")
            self.cancel_btn.setObjectName("cancelButton")
            self.cancel_btn.clicked.connect(self.reject)
            btn_row.addWidget(self.cancel_btn)

            btn_row.addStretch(1)

            self.apply_btn = QtWidgets.QPushButton("Apply")
            self.apply_btn.setObjectName("applyButton")
            self.apply_btn.clicked.connect(self._on_apply)
            self.apply_btn.setDefault(True)
            self.apply_btn.setAutoDefault(True)
            btn_row.addWidget(self.apply_btn)

            root.addLayout(btn_row)

            footer = QtWidgets.QLabel("Created by Lilian Penzo")
            footer.setObjectName("footerLabel")
            footer.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
            root.addWidget(footer)

            self.radio_animate.toggled.connect(self._sync_state)
            self.radio_const.toggled.connect(self._sync_state)
            self.radio_reset.toggled.connect(self._sync_state)
            self.name_edit.returnPressed.connect(self._on_apply)

        @staticmethod
        def _make_double_spin(value: float) -> QtWidgets.QDoubleSpinBox:
            sb = QtWidgets.QDoubleSpinBox()
            sb.setObjectName("valueSpinBox")
            sb.setRange(0.0, 100.0)
            sb.setSingleStep(0.1)
            sb.setDecimals(2)
            sb.setValue(value)
            return sb

        @staticmethod
        def _separator() -> QtWidgets.QFrame:
            line = QtWidgets.QFrame()
            line.setObjectName("separator")
            line.setFrameShape(QtWidgets.QFrame.Shape.HLine)
            return line

        @staticmethod
        def _labeled_field(label_text: str, widget: QtWidgets.QWidget) -> QtWidgets.QWidget:
            wrap = QtWidgets.QWidget()
            wrap.setObjectName("fieldWrap")
            layout = QtWidgets.QVBoxLayout(wrap)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(4)
            lbl = QtWidgets.QLabel(label_text)
            lbl.setObjectName("fieldLabel")
            layout.addWidget(lbl)
            layout.addWidget(widget)
            return wrap

        def _sync_state(self) -> None:
            is_animate = self.radio_animate.isChecked()
            is_const = self.radio_const.isChecked()
            self.spin_anim_val.setEnabled(is_animate)
            self.spin_frame.setEnabled(is_animate)
            self.prefix_edit.setEnabled(is_animate)
            self.name_lbl.setEnabled(is_animate)
            self.name_edit.setEnabled(is_animate)
            self.spin_const_val.setEnabled(is_const)

        def _on_apply(self) -> None:
            if self.radio_animate.isChecked():
                _lt_log("Apply", "Mode Animate")
                global COLUMN_PREFIX
                prefix = self.prefix_edit.text().strip()
                if prefix:
                    COLUMN_PREFIX = prefix
                suffix = self.name_edit.text().strip() or col_name_suffix_default
                col_name = _compose_column_name(suffix)
                _apply_animated(
                    nodes,
                    self.spin_anim_val.value(),
                    self.spin_frame.value(),
                    col_name,
                )
            elif self.radio_const.isChecked():
                _lt_log("Apply", "Mode Constant")
                _apply_constant(
                    nodes,
                    self.spin_const_val.value(),
                    current_frame_val,
                )
            else:
                _lt_log("Apply", "Mode Reset Values")
                _reset_nodes(nodes)
                self.spin_anim_val.setValue(DEFAULT_THICKNESS)
                self.spin_const_val.setValue(DEFAULT_THICKNESS)
            _lt_log("Apply", "Done")
            self.accept()

    dialog = LineThicknessDialog(parent)
    dialog.exec()
    dialog.deleteLater()


def main() -> str:
    scene = harmony.session().project.scene
    frame = _current_frame(scene)
    main_selected_node = _get_main_selected_node(scene)
    nodes = _get_selected_read_nodes(scene)

    if not nodes:
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            _app = QApplication.instance() or QApplication([])
            QMessageBox.warning(
                QApplication.activeWindow(),
                WINDOW_TITLE,
                "No READ nodes found in the current selection.\n"
                "Please select at least one READ node (or a group containing them).",
            )
        except Exception:
            print(f"[{WINDOW_TITLE}] No READ nodes selected.")
        return "No READ nodes selected."

    _launch_dialog(nodes, frame, main_selected_node)
    return "Line Thickness Tool closed."


if __name__ == "__main__":
    main()
