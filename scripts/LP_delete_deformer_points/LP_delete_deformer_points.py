"""LP_delete_deformer_points.py

Delete selected Toon Boom Harmony deformer points.

Select one or more CurveModule nodes inside a deformation group and run this
script from Harmony.  Each selected CurveModule is treated as a deformer point
to remove.  The script reconnects the surrounding graph and recalculates the
Bezier handle attributes on the next surviving CurveModule when possible.

Author: Lilian Penzo
Version: 1.0
"""

import glob
import importlib.util
import json
import math
import os
import sys


def _ensure_toonboom_on_path():
    try:
        if importlib.util.find_spec("ToonBoom") is not None:
            return
    except Exception:
        pass

    for base in (
        "C:/Program Files (x86)/Toon Boom Animation",
        "C:/Program Files/Toon Boom Animation",
    ):
        for candidate in sorted(
            glob.glob(base + "/Toon Boom Harmony*/win64/bin/python-packages"),
            reverse=True,
        ):
            norm = candidate.replace("\\", "/")
            if os.path.isdir(norm) and norm not in sys.path:
                sys.path.append(norm)


_ensure_toonboom_on_path()

from ToonBoom import harmony  # noqa: E402


BUILD_TAG = "2026-12-09.2"
HISTORY_LABEL = "LP Delete Deformer Points"
CURVE_TYPE = "CURVEMODULE"
POINT_ATTRS = ("restingOffset", "offset")
HANDLE_ATTRS = (
    "restingOrientation0",
    "orientation0",
    "restLength0",
    "Length0",
    "restingOrientation1",
    "orientation1",
    "restLength1",
    "Length1",
)
HANDLE_ATTR_ALIASES = {
    "restingOrientation0": ("restingOrientation0", "orientation0"),
    "orientation0": ("orientation0", "restingOrientation0"),
    "restLength0": ("restLength0", "Length0", "length0"),
    "Length0": ("Length0", "restLength0", "length0"),
    "restingOrientation1": ("restingOrientation1", "orientation1"),
    "orientation1": ("orientation1", "restingOrientation1"),
    "restLength1": ("restLength1", "Length1", "length1"),
    "Length1": ("Length1", "restLength1", "length1"),
    "closePath": ("closePath", "closepath"),
}

_LAST_TARGET_PATHS = []


def get_last_target_paths_json():
    """Return JSON array of CurveModule node paths queued for deletion in the last run."""
    return json.dumps(list(_LAST_TARGET_PATHS))


def _trace(message):
    print("[LP Delete Deformer Points] " + str(message))


def _current_frame():
    try:
        return int(harmony.session().project.scene.current_frame)
    except Exception:
        try:
            return int(harmony.session().project.scene.frame_current)
        except Exception:
            return 1


def _node_type(node):
    try:
        return str(node.type or "").upper()
    except Exception:
        return ""


def _node_path(node):
    try:
        return str(node.path or "")
    except Exception:
        return ""


def _selected_nodes(scene):
    try:
        return list(scene.selection.nodes.list())
    except Exception:
        try:
            return list(scene.selection.nodes)
        except Exception:
            return []


def _walk_nodes(container):
    try:
        nodes = list(container)
    except Exception:
        return

    for node in nodes:
        yield node
        if _node_type(node) == "GROUP":
            try:
                for child in _walk_nodes(node.nodes):
                    yield child
            except Exception:
                pass


def _all_scene_nodes(scene):
    try:
        return list(_walk_nodes(scene.nodes))
    except Exception:
        return []


def _attr(node, name):
    for candidate in HANDLE_ATTR_ALIASES.get(name, (name,)):
        try:
            return node.attributes[candidate]
        except Exception:
            pass
    return None


def _attr_value(node, name, frame=None):
    attr = _attr(node, name)
    if attr is None:
        return None

    calls = []
    if frame is not None:
        calls.append(lambda: attr.value(frame))
        calls.append(lambda: attr.get_value(frame))
    calls.append(lambda: attr.value())
    calls.append(lambda: attr.get_value())

    for call in calls:
        try:
            return call()
        except Exception:
            pass
    return None


def _as_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def _point_from_value(value):
    if value is None:
        return None

    if isinstance(value, (tuple, list)) and len(value) >= 2:
        return {"x": _as_float(value[0]), "y": _as_float(value[1]), "onCurve": True}

    if isinstance(value, dict):
        if "x" in value and "y" in value:
            return {"x": _as_float(value["x"]), "y": _as_float(value["y"]), "onCurve": True}

    x = getattr(value, "x", None)
    y = getattr(value, "y", None)
    if callable(x):
        x = x()
    if callable(y):
        y = y()
    if x is not None and y is not None:
        return {"x": _as_float(x), "y": _as_float(y), "onCurve": True}

    return None


def _node_point(node, frame):
    for name in POINT_ATTRS:
        point = _point_from_value(_attr_value(node, name, frame))
        if point is not None:
            return point
    return None


def _float_attr(node, name, frame, default=0.0):
    return _as_float(_attr_value(node, name, frame), default)


def _bool_attr(node, name, frame, default=False):
    raw = _attr_value(node, name, frame)
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    text = str(raw).strip().lower()
    if text in ("true", "1", "yes", "y"):
        return True
    if text in ("false", "0", "no", "n"):
        return False
    return bool(raw)


def _compute_curve_handles(start, bezier1, bezier2, end):
    angle0 = math.degrees(math.atan2(bezier1["y"] - start["y"], bezier1["x"] - start["x"]))
    angle1 = math.degrees(math.atan2(end["y"] - bezier2["y"], end["x"] - bezier2["x"]))
    length0 = math.hypot(bezier1["x"] - start["x"], bezier1["y"] - start["y"])
    length1 = math.hypot(end["x"] - bezier2["x"], end["y"] - bezier2["y"])
    return angle0, length0, angle1, length1


def _handle_out_from_curve(curve, start, frame):
    angle = _float_attr(curve, "orientation0", frame)
    length = _float_attr(curve, "Length0", frame)
    radians = math.radians(angle)
    return {
        "x": start["x"] + (math.cos(radians) * length),
        "y": start["y"] + (math.sin(radians) * length),
        "onCurve": False,
    }


def _handle_in_from_curve(curve, end, frame):
    angle = _float_attr(curve, "orientation1", frame)
    length = _float_attr(curve, "Length1", frame)
    radians = math.radians(angle)
    return {
        "x": end["x"] - (math.cos(radians) * length),
        "y": end["y"] - (math.sin(radians) * length),
        "onCurve": False,
    }


def _curve_piece_from_node(curve, frame):
    start_node = _input_source_node(curve)
    start = _node_point(start_node, frame) if start_node is not None else None
    end = _node_point(curve, frame)
    if start is None or end is None:
        return None
    return (
        start,
        _handle_out_from_curve(curve, start, frame),
        _handle_in_from_curve(curve, end, frame),
        end,
    )


def _eval_cubic(p0, p1, p2, p3, t):
    u = 1.0 - t
    b0 = u * u * u
    b1 = 3.0 * u * u * t
    b2 = 3.0 * u * t * t
    b3 = t * t * t
    return {
        "x": (b0 * p0["x"]) + (b1 * p1["x"]) + (b2 * p2["x"]) + (b3 * p3["x"]),
        "y": (b0 * p0["y"]) + (b1 * p1["y"]) + (b2 * p2["y"]) + (b3 * p3["y"]),
        "onCurve": False,
    }


def _piece_sample_length(piece, steps=8):
    p0, p1, p2, p3 = piece
    prev = p0
    total = 0.0
    for index in range(1, steps + 1):
        pt = _eval_cubic(p0, p1, p2, p3, float(index) / float(steps))
        total += math.hypot(pt["x"] - prev["x"], pt["y"] - prev["y"])
        prev = pt
    return max(total, 0.000001)


def _fit_cubic_to_samples(start, end, samples):
    """Fit one cubic handle pair to weighted samples from original spans."""
    m00 = m01 = m11 = 0.0
    bx0 = bx1 = by0 = by1 = 0.0

    for sample in samples:
        t = max(0.0001, min(0.9999, float(sample["t"])))
        point = sample["point"]
        weight = max(0.0001, float(sample.get("weight", 1.0)))
        u = 1.0 - t
        c0 = u * u * u
        c1 = 3.0 * u * u * t
        c2 = 3.0 * u * t * t
        c3 = t * t * t

        rx = point["x"] - (c0 * start["x"]) - (c3 * end["x"])
        ry = point["y"] - (c0 * start["y"]) - (c3 * end["y"])

        m00 += weight * c1 * c1
        m01 += weight * c1 * c2
        m11 += weight * c2 * c2
        bx0 += weight * c1 * rx
        bx1 += weight * c2 * rx
        by0 += weight * c1 * ry
        by1 += weight * c2 * ry

    det = (m00 * m11) - (m01 * m01)
    if abs(det) < 0.0000001:
        return None

    inv00 = m11 / det
    inv01 = -m01 / det
    inv11 = m00 / det

    h1 = {
        "x": (inv00 * bx0) + (inv01 * bx1),
        "y": (inv00 * by0) + (inv01 * by1),
        "onCurve": False,
    }
    h2 = {
        "x": (inv01 * bx0) + (inv11 * bx1),
        "y": (inv01 * by0) + (inv11 * by1),
        "onCurve": False,
    }
    return h1, h2


def _fit_single_deleted_anchor_exact(pieces, lengths):
    if len(pieces) != 2:
        return None

    start = pieces[0][0]
    deleted = pieces[0][3]
    end = pieces[1][3]
    t = lengths[0] / max(lengths[0] + lengths[1], 0.000001)
    t = max(0.05, min(0.95, t))
    u = 1.0 - t
    c0 = u * u * u
    c1 = 3.0 * u * u * t
    c2 = 3.0 * u * t * t
    c3 = t * t * t

    start_dir = {
        "x": pieces[0][1]["x"] - start["x"],
        "y": pieces[0][1]["y"] - start["y"],
    }
    end_dir = {
        "x": end["x"] - pieces[1][2]["x"],
        "y": end["y"] - pieces[1][2]["y"],
    }
    if math.hypot(start_dir["x"], start_dir["y"]) <= 0.000001:
        start_dir = {"x": deleted["x"] - start["x"], "y": deleted["y"] - start["y"]}
    if math.hypot(end_dir["x"], end_dir["y"]) <= 0.000001:
        end_dir = {"x": end["x"] - deleted["x"], "y": end["y"] - deleted["y"]}

    base_x = ((c0 + c1) * start["x"]) + ((c2 + c3) * end["x"])
    base_y = ((c0 + c1) * start["y"]) + ((c2 + c3) * end["y"])
    rhs_x = deleted["x"] - base_x
    rhs_y = deleted["y"] - base_y

    a0x = c1 * start_dir["x"]
    a0y = c1 * start_dir["y"]
    a1x = -c2 * end_dir["x"]
    a1y = -c2 * end_dir["y"]

    det = (a0x * a1y) - (a0y * a1x)
    if abs(det) <= 0.0000001:
        return None

    alpha = ((rhs_x * a1y) - (rhs_y * a1x)) / det
    beta = ((a0x * rhs_y) - (a0y * rhs_x)) / det
    if (
        not math.isfinite(alpha)
        or not math.isfinite(beta)
        or alpha <= 0.000001
        or beta <= 0.000001
    ):
        return None

    h1 = {
        "x": start["x"] + (start_dir["x"] * alpha),
        "y": start["y"] + (start_dir["y"] * alpha),
        "onCurve": False,
    }
    h2 = {
        "x": end["x"] - (end_dir["x"] * beta),
        "y": end["y"] - (end_dir["y"] * beta),
        "onCurve": False,
    }

    actual = _eval_cubic(start, h1, h2, end, t)
    error = math.hypot(actual["x"] - deleted["x"], actual["y"] - deleted["y"])
    if error > max(lengths[0] + lengths[1], 0.000001) * 0.02:
        return None
    return h1, h2


def _fit_merged_curve_handles(curve_nodes, frame):
    pieces = []
    for curve in curve_nodes:
        piece = _curve_piece_from_node(curve, frame)
        if piece is None:
            return None
        pieces.append(piece)

    if not pieces:
        return None

    start = pieces[0][0]
    end = pieces[-1][3]
    lengths = [_piece_sample_length(piece) for piece in pieces]
    total_length = sum(lengths)

    exact = _fit_single_deleted_anchor_exact(pieces, lengths)
    if exact is not None:
        return start, exact[0], exact[1], end

    samples = []
    offset = 0.0

    for piece, piece_length in zip(pieces, lengths):
        p0, p1, p2, p3 = piece
        sample_count = max(12, int(round(24.0 * (piece_length / total_length))))
        for index in range(sample_count + 1):
            local_t = float(index) / float(sample_count)
            global_t = (offset + (piece_length * local_t)) / total_length
            if global_t <= 0.0001 or global_t >= 0.9999:
                continue
            samples.append({
                "t": global_t,
                "point": _eval_cubic(p0, p1, p2, p3, local_t),
                "weight": 1.0,
            })
        offset += piece_length

    offset = 0.0
    for index in range(len(pieces) - 1):
        offset += lengths[index]
        anchor_t = offset / total_length
        if anchor_t <= 0.0001 or anchor_t >= 0.9999:
            continue
        samples.append({
            "t": anchor_t,
            "point": pieces[index][3],
            "weight": 250.0,
        })

    fitted = _fit_cubic_to_samples(start, end, samples)
    if fitted is None:
        return None
    return start, fitted[0], fitted[1], end


def _set_attr(node, name, value, frame):
    attr = _attr(node, name)
    node_path = _node_path(node)
    if attr is None:
        ok = False
    else:
        ok = False
        try:
            attr.set_localvalue(value)
            ok = True
        except Exception:
            pass
        try:
            attr.set_value(frame, value)
            ok = True
        except Exception:
            pass

    # Some Harmony builds visually commit deformer attrs more reliably from JS.
    # Try the exact requested name and its known aliases.
    js = None
    try:
        js = harmony.session().javascript
    except Exception:
        js = None

    if js is not None and node_path:
        for candidate in HANDLE_ATTR_ALIASES.get(name, (name,)):
            try:
                wrote = js.call_function(
                    (
                        "function _lp_set_deformer_attr(path, attrName, frameNum, rawValue) {"
                        " try { node.setTextAttr(path, attrName, frameNum, String(rawValue)); return true; }"
                        " catch (e) { return false; }"
                        "}"
                    ),
                    "_lp_set_deformer_attr",
                    [node_path, candidate, int(frame), float(value)],
                )
                if wrote:
                    ok = True
            except Exception:
                pass

    return ok


def _set_bool_attr(node, name, value, frame):
    attr = _attr(node, name)
    node_path = _node_path(node)
    ok = False
    if attr is not None:
        try:
            attr.set_localvalue(bool(value))
            ok = True
        except Exception:
            pass
        try:
            attr.set_value(frame, bool(value))
            ok = True
        except Exception:
            pass

    if node_path:
        for candidate in HANDLE_ATTR_ALIASES.get(name, (name,)):
            try:
                wrote = harmony.session().javascript.call_function(
                    (
                        "function _lp_set_deformer_bool(path, attrName, frameNum, rawValue) {"
                        " try { node.setTextAttr(path, attrName, frameNum, rawValue ? 'true' : 'false'); return true; }"
                        " catch (e) { return false; }"
                        "}"
                    ),
                    "_lp_set_deformer_bool",
                    [node_path, candidate, int(frame), bool(value)],
                )
                if wrote:
                    ok = True
            except Exception:
                pass
    return ok


def _set_curve_handles(curve, start, out_handle, in_handle, end, frame):
    a0, l0, a1, l1 = _compute_curve_handles(start, out_handle, in_handle, end)
    values = {
        "restingOrientation0": a0,
        "orientation0": a0,
        "restLength0": l0,
        "Length0": l0,
        "restingOrientation1": a1,
        "orientation1": a1,
        "restLength1": l1,
        "Length1": l1,
    }
    wrote = 0
    for name in HANDLE_ATTRS:
        if _set_attr(curve, name, values[name], frame):
            wrote += 1
    _trace(
        "Refit {}: a0={:.3f} l0={:.3f} a1={:.3f} l1={:.3f} wrote={}/{}".format(
            _node_path(curve),
            a0,
            l0,
            a1,
            l1,
            wrote,
            len(HANDLE_ATTRS),
        )
    )


def _extrapolate_before(start, end):
    return {
        "x": start["x"] + (start["x"] - end["x"]),
        "y": start["y"] + (start["y"] - end["y"]),
        "onCurve": True,
    }


def _extrapolate_after(start, end):
    return {
        "x": end["x"] + (end["x"] - start["x"]),
        "y": end["y"] + (end["y"] - start["y"]),
        "onCurve": True,
    }


def _catmull_rom_handles(previous, start, end, next_point, tension=1.0):
    """Return cubic handles fitted through a four-anchor neighborhood.

    Deformer creation stores one CurveModule per span.  When an anchor is
    deleted, simply keeping old handles preserves old local tangents but does
    not refit the longer surviving span.  Catmull-Rom-to-Bezier conversion uses
    the neighboring anchors to create a smooth replacement curve through the
    remaining points.
    """
    scale = float(tension) / 6.0
    return (
        {
            "x": start["x"] + ((end["x"] - previous["x"]) * scale),
            "y": start["y"] + ((end["y"] - previous["y"]) * scale),
            "onCurve": False,
        },
        {
            "x": end["x"] - ((next_point["x"] - start["x"]) * scale),
            "y": end["y"] - ((next_point["y"] - start["y"]) * scale),
            "onCurve": False,
        },
    )


def _previous_anchor_for(node, fallback_start, fallback_end, frame):
    previous = _input_source_node(node)
    point = _node_point(previous, frame) if previous is not None else None
    if point is not None:
        return point
    return _extrapolate_before(fallback_start, fallback_end)


def _next_anchor_for(node, all_nodes, selected_paths, fallback_start, fallback_end, frame):
    for consumer, _index, _port in _find_consumers(all_nodes, node):
        if _node_path(consumer) in selected_paths:
            continue
        if _node_type(consumer) != CURVE_TYPE:
            continue
        point = _node_point(consumer, frame)
        if point is not None:
            return point
    return _extrapolate_after(fallback_start, fallback_end)


def _refit_existing_curve(curve, all_nodes, selected_paths, frame, forced_next=None):
    start_node = _input_source_node(curve)
    start = _node_point(start_node, frame) if start_node is not None else None
    end = _node_point(curve, frame)
    if start is None or end is None:
        return False

    previous = _previous_anchor_for(start_node, start, end, frame)
    next_point = forced_next or _next_anchor_for(curve, all_nodes, selected_paths, start, end, frame)
    out_handle, in_handle = _catmull_rom_handles(previous, start, end, next_point)
    _set_curve_handles(curve, start, out_handle, in_handle, end, frame)
    return True


def _input_source_node(node, port_index=0):
    try:
        source = node.ports_in[int(port_index)].source
        return source.node if source else None
    except Exception:
        return None


def _output_port(node):
    try:
        return node.ports_out[0]
    except Exception:
        return None


def _iter_input_ports(node):
    try:
        ports = list(node.ports_in)
    except Exception:
        ports = []

    if ports:
        for index, port in enumerate(ports):
            yield index, port
        return

    for index in range(256):
        try:
            yield index, node.ports_in[index]
        except Exception:
            break


def _find_consumers(all_nodes, source_node):
    source_path = _node_path(source_node)
    consumers = []

    for node in all_nodes:
        for index, port in _iter_input_ports(node):
            try:
                src = port.source
                src_node = src.node if src else None
            except Exception:
                src_node = None

            if src_node is not None and _node_path(src_node) == source_path:
                consumers.append((node, index, port))

    return consumers


def _reconnect_input(consumer_node, port_index, port, upstream_node):
    upstream_port = _output_port(upstream_node)
    upstream_path = _node_path(upstream_node)
    consumer_path = _node_path(consumer_node)

    if upstream_port is not None and port is not None:
        try:
            port.source = upstream_port
        except Exception:
            pass

        linked_source = _input_source_node(consumer_node, port_index)
        if linked_source is not None and _node_path(linked_source) == upstream_path:
            return True

    if upstream_path and consumer_path:
        try:
            harmony.session().javascript.call_function(
                (
                    "function _lp_reconnect_deformer_input(srcPath, dstPath, dstPort) {"
                    " try {"
                    "  var beforeCount = node.numberOfInputPorts(dstPath);"
                    "  try { if (node.isLinked(dstPath, dstPort)) { node.unlink(dstPath, dstPort); } } catch (e0) {}"
                    "  var afterCount = node.numberOfInputPorts(dstPath);"
                    "  return !!node.link(srcPath, 0, dstPath, dstPort, false, afterCount < beforeCount);"
                    " } catch (e) { return false; }"
                    "}"
                ),
                "_lp_reconnect_deformer_input",
                [upstream_path, consumer_path, int(port_index)],
            )
        except Exception:
            pass

        linked_source = _input_source_node(consumer_node, port_index)
        if linked_source is not None and _node_path(linked_source) == upstream_path:
            return True

    return False


def _js_node_exists(path):
    if not path:
        return False
    try:
        raw = harmony.session().javascript.call_function(
            (
                "function _lp_node_type(p) {"
                " try { return String(node.type(p) || ''); }"
                " catch (e) { return ''; }"
                "}"
            ),
            "_lp_node_type",
            [path],
        )
        if isinstance(raw, str):
            return bool(raw.strip())
    except Exception:
        pass
    return False


def _node_exists(scene, path, parent_nodes=None):
    if not path:
        return False

    if _js_node_exists(path):
        return True

    if parent_nodes is not None:
        try:
            for candidate in list(parent_nodes):
                if _node_path(candidate) == path:
                    return True
            return False
        except Exception:
            pass

    try:
        existing = scene.nodes[path]
        if existing is not None:
            return True
    except KeyError:
        return False
    except Exception:
        pass

    for candidate in _all_scene_nodes(scene):
        if _node_path(candidate) == path:
            return True
    return False


def _deselect_nodes(scene, node_objects, target_paths):
    path_set = set(p for p in target_paths if p)
    if not path_set:
        return

    try:
        sel_nodes = scene.selection.nodes
        for node_obj in node_objects:
            if node_obj is None:
                continue
            for method_name in ("remove", "deselect"):
                fn = getattr(sel_nodes, method_name, None)
                if callable(fn):
                    try:
                        fn(node_obj)
                    except Exception:
                        pass
    except Exception:
        pass

    try:
        harmony.session().javascript.call_function(
            (
                "function _lp_deselect_paths(pathsJson) {"
                " try {"
                "  var removeList = JSON.parse(pathsJson || '[]');"
                "  var removeMap = {};"
                "  for (var i = 0; i < removeList.length; i++) { removeMap[String(removeList[i])] = true; }"
                "  var keep = [];"
                "  var count = selection.numberOfNodesSelected();"
                "  for (var j = 0; j < count; j++) {"
                "   var p = String(selection.selectedNode(j) || '');"
                "   if (p && !removeMap[p]) { keep.push(p); }"
                "  }"
                "  selection.clearSelection();"
                "  for (var k = 0; k < keep.length; k++) {"
                "   try { selection.addNodeToSelection(keep[k]); } catch (e1) {}"
                "  }"
                " } catch (e) {}"
                "}"
            ),
            "_lp_deselect_paths",
            [json.dumps(list(path_set))],
        )
    except Exception:
        pass


def _unlink_node_ports(node_obj, path):
    if node_obj is not None:
        for _index, in_port in _iter_input_ports(node_obj):
            try:
                unlink_fn = getattr(in_port, "unlink", None)
                if callable(unlink_fn):
                    unlink_fn()
            except Exception:
                pass
            try:
                if getattr(in_port, "source", None) is not None:
                    in_port.source = None
            except Exception:
                pass

    if not path:
        return

    try:
        harmony.session().javascript.call_function(
            (
                "function _lp_unlink_all_ports(path) {"
                " if (!path) { return; }"
                " try {"
                "  for (var i = node.numberOfInputPorts(path) - 1; i >= 0; i--) {"
                "   try { node.unlink(path, i); } catch (ei) {}"
                "  }"
                " } catch (e0) {}"
                " try {"
                "  for (var p = node.numberOfOutputPorts(path) - 1; p >= 0; p--) {"
                "   for (var l = node.numberOfOutputLinks(path, p) - 1; l >= 0; l--) {"
                "    try {"
                "     var dst = node.dstNodeInfo(path, p, l);"
                "     if (dst && dst.node) { node.unlink(dst.node, dst.port); }"
                "    } catch (eo) {}"
                "   }"
                "  }"
                " } catch (e1) {}"
                "}"
            ),
            "_lp_unlink_all_ports",
            [path],
        )
    except Exception:
        pass


def _remove_single_target(scene, target):
    path = target["path"]
    name = target["name"]
    node_obj = target.get("node")
    parent_nodes = target.get("parent_nodes")

    if not _node_exists(scene, path, parent_nodes):
        target["node"] = None
        return True

    node_lists = []
    if parent_nodes is not None:
        node_lists.append(parent_nodes)
    try:
        if scene.nodes is not None:
            node_lists.append(scene.nodes)
    except Exception:
        pass

    for node_list in node_lists:
        for identifier in (path, node_obj, name):
            if identifier is None or identifier == "":
                continue
            for kwargs in (
                {"delElems": True, "delTVs": True},
                {"delElems": False, "delTVs": True},
                {},
            ):
                try:
                    node_list.remove(identifier, **kwargs)
                except Exception:
                    continue
                if not _node_exists(scene, path, parent_nodes):
                    target["node"] = None
                    return True

    target["node"] = None

    try:
        harmony.session().javascript.call_function(
            (
                "function _lp_delete_deformer_point(path) {"
                " if (!path) { return ''; }"
                " function exists(p) {"
                "  try { return !!node.type(p); } catch (e) { return false; }"
                " }"
                " if (!exists(path)) { return 'deleted'; }"
                " try {"
                "  for (var i = node.numberOfInputPorts(path) - 1; i >= 0; i--) {"
                "   try { node.unlink(path, i); } catch (ei) {}"
                "  }"
                " } catch (e0) {}"
                " try { node.deleteNode(path, true, true); } catch (e1) {}"
                " if (!exists(path)) { return 'deleted'; }"
                " try { node.deleteNode(path, false, false); } catch (e2) {}"
                " return exists(path) ? 'still_exists' : 'deleted';"
                "}"
            ),
            "_lp_delete_deformer_point",
            [path],
        )
    except Exception as exc:
        _trace("JS delete fallback raised on {}: {}".format(path, exc))

    return not _node_exists(scene, path, parent_nodes)


def _build_delete_targets(nodes_to_delete):
    targets = []
    seen = set()
    for node_obj in nodes_to_delete:
        path = _node_path(node_obj)
        if not path or path in seen:
            continue
        seen.add(path)

        name = ""
        try:
            name = str(getattr(node_obj, "name", "") or "")
        except Exception:
            name = ""
        if not name and "/" in path:
            name = path.rsplit("/", 1)[-1]

        parent_nodes = None
        try:
            parent_group = node_obj.parent_group()
            if parent_group is not None and hasattr(parent_group, "nodes"):
                parent_nodes = parent_group.nodes
        except Exception:
            parent_nodes = None

        targets.append({
            "path": path,
            "name": name,
            "node": node_obj,
            "parent_nodes": parent_nodes,
        })
    return targets


def _delete_targets(scene, targets):
    if not targets:
        return 0

    target_paths = [t["path"] for t in targets]
    node_objects = [t.get("node") for t in targets]

    # Detach active selection and all remaining wires before removing any node.
    _deselect_nodes(scene, node_objects, target_paths)
    for target in targets:
        _unlink_node_ports(target.get("node"), target["path"])

    deleted = 0
    for target in targets:
        if _remove_single_target(scene, target):
            deleted += 1
        else:
            _trace("Node still present after delete attempt: {}".format(target["path"]))
    return deleted


def _selected_curve_nodes(scene):
    curves = []
    for node in _selected_nodes(scene):
        if _node_type(node) == CURVE_TYPE:
            curves.append(node)
    return curves


def _can_edit_curve_node(node):
    return all(_attr(node, name) is not None for name in HANDLE_ATTRS)


def _process_delete_block(start_curve, selected_paths, all_nodes, frame, nodes_to_delete, seen_delete_paths):
    upstream = _input_source_node(start_curve)
    if upstream is None:
        _trace("Skipped {}: no upstream node found.".format(_node_path(start_curve)))
        return False

    block_nodes = [start_curve]
    current = start_curve

    while True:
        consumers = _find_consumers(all_nodes, current)
        selected_curve_consumers = [
            item for item in consumers
            if _node_type(item[0]) == CURVE_TYPE and _node_path(item[0]) in selected_paths
        ]
        if selected_curve_consumers:
            if len(selected_curve_consumers) > 1:
                _trace("Skipped branch at {}: multiple selected downstream curves.".format(_node_path(current)))
                return False
            current = selected_curve_consumers[0][0]
            block_nodes.append(current)
            continue

        break

    start_point = _node_point(upstream, frame)
    if start_point is None:
        _trace("Skipped {}: could not read deformer point positions.".format(_node_path(start_curve)))
        return False

    deleted_close_path = any(_bool_attr(node, "closePath", frame, False) for node in block_nodes)
    consumers = _find_consumers(all_nodes, block_nodes[-1])
    surviving_consumers = [
        item for item in consumers
        if _node_path(item[0]) not in selected_paths
    ]
    reconnected = 0

    for consumer, port_index, port in surviving_consumers:
        merged_curve = None
        if _node_type(consumer) == CURVE_TYPE and _can_edit_curve_node(consumer):
            merged_curve = _fit_merged_curve_handles(block_nodes + [consumer], frame)

        did_reconnect = _reconnect_input(consumer, port_index, port, upstream)
        if did_reconnect:
            reconnected += 1

        if _node_type(consumer) == CURVE_TYPE and _can_edit_curve_node(consumer):
            if merged_curve is not None:
                merge_start, merge_out, merge_in, merge_end = merged_curve
                _set_curve_handles(consumer, merge_start, merge_out, merge_in, merge_end, frame)
                _trace(
                    "Merged {} Bezier span(s) into {}.".format(
                        len(block_nodes) + 1,
                        _node_path(consumer),
                    )
                )
            else:
                end_point = _node_point(consumer, frame)
                if end_point is None:
                    continue
                previous_point = _previous_anchor_for(upstream, start_point, end_point, frame)
                next_point = _next_anchor_for(
                    consumer,
                    all_nodes,
                    selected_paths,
                    start_point,
                    end_point,
                    frame,
                )
                out_handle, in_handle = _catmull_rom_handles(
                    previous_point,
                    start_point,
                    end_point,
                    next_point,
                )
                _set_curve_handles(consumer, start_point, out_handle, in_handle, end_point, frame)

    if deleted_close_path and _node_type(upstream) == CURVE_TYPE:
        _set_bool_attr(upstream, "closePath", True, frame)

    # Queue in downstream-to-upstream order so child curves are removed first.
    for node_obj in reversed(block_nodes):
        path = _node_path(node_obj)
        if path and path not in seen_delete_paths:
            seen_delete_paths.add(path)
            nodes_to_delete.append(node_obj)

    _trace(
        "Removed {} point(s) after {} and reconnected {} downstream input(s).".format(
            len(block_nodes),
            _node_path(upstream),
            reconnected,
        )
    )
    return True


def main():
    global _LAST_TARGET_PATHS
    _LAST_TARGET_PATHS = []
    _trace("Running build " + BUILD_TAG)

    project = harmony.session().project
    scene = project.scene
    frame = _current_frame()

    selected_curves = _selected_curve_nodes(scene)
    if not selected_curves:
        _trace("Select one or more CurveModule deformer points first.")
        return "No CurveModule deformer points selected."

    all_nodes = _all_scene_nodes(scene)
    selected_paths = set(_node_path(node) for node in selected_curves)
    selected_paths.discard("")

    block_starts = []
    for curve in selected_curves:
        upstream = _input_source_node(curve)
        if upstream is None or _node_path(upstream) not in selected_paths:
            block_starts.append(curve)

    nodes_to_delete = []
    seen_delete_paths = set()
    targets = []
    processed = 0
    deleted = 0

    project.history.begin(HISTORY_LABEL)
    try:
        for curve in block_starts:
            if _process_delete_block(
                curve,
                selected_paths,
                all_nodes,
                frame,
                nodes_to_delete,
                seen_delete_paths,
            ):
                processed += 1

        targets = _build_delete_targets(nodes_to_delete)
        _LAST_TARGET_PATHS = [t["path"] for t in targets]

        # Release local node wrapper lists before removing nodes from Harmony's DOM.
        selected_curves = []
        all_nodes = []
        block_starts = []
        nodes_to_delete = []

        deleted = _delete_targets(scene, targets)
    finally:
        project.history.end()

    # Post-history check in case any node remained locked until history closed.
    remaining_targets = [
        t for t in targets
        if _node_exists(scene, t["path"], t.get("parent_nodes"))
    ]
    if remaining_targets:
        project.history.begin(HISTORY_LABEL + " Cleanup")
        try:
            deleted += _delete_targets(scene, remaining_targets)
        finally:
            project.history.end()

    message = "Deleted {} selected deformer point(s) in {} block(s).".format(deleted, processed)
    _trace(message)
    return message


def run_from_disk(py_path=""):
    """Execute LP_delete_deformer_points.py fresh from disk so edits hot-reload without restarting Harmony."""
    global _LAST_TARGET_PATHS
    target = str(py_path or globals().get("__file__", "") or "").strip()
    if target and os.path.isfile(target):
        spec = importlib.util.spec_from_file_location("_lp_delete_deformer_points_live", target)
        if spec is not None and spec.loader is not None:
            live_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(live_mod)
            result = live_mod.main()
            _LAST_TARGET_PATHS = list(getattr(live_mod, "_LAST_TARGET_PATHS", []))
            return result
    return main()


if __name__ == "__main__":
    main()
