/**
 * Add a CurveModule point to an existing deformation curve.
 *
 * Select one or more CurveModule deformer points in the Camera/Node view,
 * then run this script: a new point is inserted exactly at the midpoint
 * (t=0.5) of the segment ending at each selected point, using an exact
 * cubic Bezier subdivision (De Casteljau) so the curve shape is preserved,
 * the same way inserting a point on a vector line does not distort it.
 *
 * Geometry and graph work intentionally stay in this JavaScript context:
 * Harmony's Python-to-JavaScript bridge returns an empty value when the
 * official deformation utility is required from an evaluated function.
 *
 * @author Lilian Penzo
 * @version 1.0
 */

function _lpAddDeformerPoint() {
    function point(value) {
        return {x: Number(value.x), y: Number(value.y)};
    }

    function lerp(a, b, t) {
        return {
            x: a.x + ((b.x - a.x) * t),
            y: a.y + ((b.y - a.y) * t)
        };
    }

    // Exact cubic Bezier subdivision (De Casteljau) at parameter t.
    // Splitting this way exactly reproduces the original curve shape --
    // the same guarantee a vector line gets when you insert a point on it.
    function splitCubic(cubic, t) {
        var a = lerp(cubic[0], cubic[1], t);
        var b = lerp(cubic[1], cubic[2], t);
        var c = lerp(cubic[2], cubic[3], t);
        var d = lerp(a, b, t);
        var e = lerp(b, c, t);
        var split = lerp(d, e, t);
        return [
            [cubic[0], a, d, split],
            [split, e, c, cubic[3]]
        ];
    }

    // Selected CurveModule nodes are the spans to subdivide: each one is
    // treated as "the segment from its upstream node to itself".
    function selectedSpans() {
        var spans = [];
        var seen = {};
        var selected = selection.selectedNodes() || [];

        for (var index = 0; index < selected.length; ++index) {
            var curvePath = String(selected[index] || "");
            if (!curvePath || seen[curvePath] ||
                node.type(curvePath) !== "CurveModule") {
                continue;
            }

            var upstreamPath = "";
            try {
                upstreamPath = node.srcNode(curvePath, 0) || "";
            } catch (sourceError) {}
            if (!upstreamPath) {
                try {
                    upstreamPath = node.flatSrcNode(curvePath, 0) || "";
                } catch (flatSourceError) {}
            }

            var upstreamType = upstreamPath ? node.type(upstreamPath) : "";
            if (upstreamType !== "OffsetModule" &&
                upstreamType !== "CurveModule") {
                MessageLog.trace(
                    "Add Deformer Point: skipped " + curvePath +
                    " (no upstream OffsetModule/CurveModule found)."
                );
                continue;
            }

            seen[curvePath] = true;
            spans.push({curve: curvePath, upstream: upstreamPath});
        }

        return spans;
    }

    function readGeometry(util, span, frameNumber, resting) {
        return [
            point(util.getComponentWorldFieldPosition(
                span.upstream, frameNumber, resting
            )),
            point(util.getComponentWorldFieldHandle0Position(
                span.curve, frameNumber, resting
            )),
            point(util.getComponentWorldFieldHandle1Position(
                span.curve, frameNumber, resting
            )),
            point(util.getComponentWorldFieldPosition(
                span.curve, frameNumber, resting
            ))
        ];
    }

    function setGeometry(util, curvePath, frameNumber, resting, cubic) {
        util.setComponentWorldFieldPosition(
            curvePath, frameNumber, Point2d(cubic[3].x, cubic[3].y), resting
        );
        util.setComponentWorldFieldHandle0Position(
            curvePath, frameNumber, Point2d(cubic[1].x, cubic[1].y), resting
        );
        util.setComponentWorldFieldHandle1Position(
            curvePath, frameNumber, Point2d(cubic[2].x, cubic[2].y), resting
        );
    }

    function boolAttribute(nodePath, attributeName, frameNumber, fallback) {
        try {
            var attribute = node.getAttr(nodePath, frameNumber, attributeName);
            if (!attribute) {
                return fallback;
            }
            return Boolean(attribute.boolValue(frameNumber));
        } catch (error) {
            return fallback;
        }
    }

    function uniqueCurveName(parentPath) {
        var base = "Curve_Insert";
        var name = base;
        var index = 2;
        while (node.type(parentPath + "/" + name)) {
            name = base + "_" + index;
            ++index;
        }
        return name;
    }

    // Inserts one new point into the segment ending at span.curve, at
    // parameter t (defaults to the midpoint, 0.5).
    function insertPointInSpan(util, span, frameNumber, t) {
        var splitT = Math.max(0.01, Math.min(0.99, t));
        var activeCubic = readGeometry(util, span, frameNumber, false);
        var restingCubic = readGeometry(util, span, frameNumber, true);
        var activeParts = splitCubic(activeCubic, splitT);
        var restingParts = splitCubic(restingCubic, splitT);

        var parentPath = node.parentNode(span.curve);
        var newName = uniqueCurveName(parentPath);
        var graphX = Math.round((
            node.coordX(span.upstream) + node.coordX(span.curve)
        ) * 0.5);
        var graphY = Math.round((
            node.coordY(span.upstream) + node.coordY(span.curve)
        ) * 0.5);

        var newCurvePath = node.add(
            parentPath, newName, "CurveModule", graphX, graphY, 0
        );
        if (!newCurvePath) {
            throw new Error("Harmony could not create CurveModule.");
        }

        var localReferential = boolAttribute(
            span.curve, "localreferential", frameNumber, true
        );
        node.setTextAttr(
            newCurvePath, "localreferential", frameNumber,
            localReferential ? "true" : "false"
        );
        node.setTextAttr(newCurvePath, "closepath", frameNumber, "false");

        node.unlink(span.curve, 0);
        if (!node.link(span.upstream, 0, newCurvePath, 0, false, false)) {
            throw new Error("Could not link upstream to inserted curve.");
        }
        if (!node.link(newCurvePath, 0, span.curve, 0, false, false)) {
            throw new Error("Could not link inserted curve downstream.");
        }

        // Write the new upstream span first. This establishes the
        // selected curve's new start before converting its handles.
        setGeometry(util, newCurvePath, frameNumber, true, restingParts[0]);
        setGeometry(util, span.curve, frameNumber, true, restingParts[1]);
        setGeometry(util, newCurvePath, frameNumber, false, activeParts[0]);
        setGeometry(util, span.curve, frameNumber, false, activeParts[1]);

        return newCurvePath;
    }

    var util = require(
        specialFolders.resource +
        "/scripts/utilities/deformers/TB_DeformationUtil.js"
    );
    var frameNumber = frame.current();
    var spans = selectedSpans();

    if (!spans.length) {
        var message = "Select one or more CurveModule deformer points " +
            "first (the segment ending at each one gets a new point at " +
            "its midpoint), then run this script again.";
        MessageLog.trace("Add Deformer Point: " + message);
        return message;
    }

    var inserted = [];
    var failed = [];

    scene.beginUndoRedoAccum("LP Add Deformer Point");
    try {
        for (var index = 0; index < spans.length; ++index) {
            try {
                var newCurvePath = insertPointInSpan(
                    util, spans[index], frameNumber, 0.5
                );
                inserted.push(newCurvePath);
                MessageLog.trace(
                    "Add Deformer Point: inserted " + newCurvePath +
                    " before " + spans[index].curve
                );
            } catch (spanError) {
                failed.push(spans[index].curve + " (" + spanError + ")");
                MessageLog.trace(
                    "Add Deformer Point: failed on " + spans[index].curve +
                    ": " + spanError
                );
            }
        }
    } finally {
        if (inserted.length) {
            scene.endUndoRedoAccum();
        } else {
            scene.cancelUndoRedoAccum();
        }
    }

    var summary = "Inserted " + inserted.length + " deformer point(s).";
    if (failed.length) {
        summary += " " + failed.length + " failed: " + failed.join("; ");
    }
    MessageLog.trace("Add Deformer Point: " + summary);
    return summary;
}


function LP_add_deformer_point() {
    try {
        return _lpAddDeformerPoint();
    } catch (error) {
        var message = "LP Add Deformer Point failed: " + error;
        MessageLog.trace(message);
        return message;
    }
}
