/**
 * LP_exactDrawingTransform.js
 * Toon Boom Harmony 24+
 *
 * Applies an exact 2D transform directly to the selected vector strokes.
 * It does NOT modify the READ node attributes.
 *
 * Installation:
 *   1. Copy this file to your Harmony scripts folder.
 *   2. Add LP_exactDrawingTransform to a Scripting toolbar.
 *   3. In Camera or Drawing view, select vector artwork with the Select tool.
 *   4. Run the script, enter the values and press Apply.
 *
 * Notes:
 *   - Scale is expressed as a percentage: 110 = +10%, 90 = -10%.
 *   - X/Y are relative translations in Harmony drawing units.
 *   - Rotation Z and skew are expressed in degrees.
 *   - The pivot is the centre of the selected vector geometry.
 *   - Harmony's "Apply to All Frames" selection is supported: every drawing
 *     substitution containing selected strokes is transformed.
 *   - Selections spanning several READ nodes are supported.
 *   - "Apply to Line Art and Colour Art" is supported. Every art layer that
 *     actually contains selected vector strokes is transformed.
 *   - Pencil centre-lines are transformed but their line thickness is preserved.
 *   - Vector artwork is 2D, so a Z translation cannot be baked into its points.
 *
 * @author Lilian Penzo
 * @version 1.0
 */

function LP_exactDrawingTransform()
{
    var TOOL_NAME = "Exact Drawing Transform";
    var PREF = "LP_EXACT_DRAWING_TRANSFORM_";

    function showInfo(text)
    {
        MessageBox.information(TOOL_NAME, text);
    }

    function makeNumber(label, value, decimals, minimum, maximum)
    {
        var field = new NumberEdit();
        field.label = label;
        field.value = value;
        field.decimals = decimals;
        field.minimum = minimum;
        field.maximum = maximum;
        return field;
    }

    function findLayer(layers, layerIndex)
    {
        var i;
        for (i = 0; i < layers.length; ++i)
        {
            if (layers[i].index === layerIndex)
                return layers[i];
        }
        return null;
    }

    function addUniqueStroke(target, seen, layerIndex, strokeIndex, stroke)
    {
        var key = layerIndex + ":" + strokeIndex;
        if (seen[key] || !stroke || !stroke.path || stroke.path.length === 0)
            return;

        seen[key] = true;
        target.push({
            layer: layerIndex,
            strokeIndex: strokeIndex,
            sourcePath: stroke.path
        });
    }

    function collectSelectedStrokes(drawingDescriptor, artIndex)
    {
        var descriptor = {
            drawing: drawingDescriptor,
            art: artIndex
        };
        var drawingSelection = Drawing.selection.get(descriptor);
        if (!drawingSelection)
            return null;

        var hasSelectedStrokes = drawingSelection.selectedStrokes &&
                                 drawingSelection.selectedStrokes.length > 0;
        var hasSelectedLayers = drawingSelection.selectedLayers &&
                                drawingSelection.selectedLayers.length > 0;
        if (!hasSelectedStrokes && !hasSelectedLayers)
        {
            return {
                descriptor: descriptor,
                drawingSelection: drawingSelection,
                selected: []
            };
        }

        var drawingData = Drawing.query.getStrokes(descriptor);
        if (!drawingData || !drawingData.layers)
            return null;

        var selected = [];
        var seen = {};
        var i;

        if (drawingSelection.selectedStrokes)
        {
            for (i = 0; i < drawingSelection.selectedStrokes.length; ++i)
            {
                var item = drawingSelection.selectedStrokes[i];
                var itemLayer = findLayer(drawingData.layers, item.layer);
                if (!itemLayer || !itemLayer.strokes || !itemLayer.strokes[item.strokeIndex])
                    continue;

                addUniqueStroke(selected, seen, item.layer, item.strokeIndex,
                                itemLayer.strokes[item.strokeIndex]);
            }
        }

        if (selected.length === 0 && drawingSelection.selectedLayers)
        {
            for (i = 0; i < drawingSelection.selectedLayers.length; ++i)
            {
                var layerIndex = drawingSelection.selectedLayers[i];
                var layer = findLayer(drawingData.layers, layerIndex);
                if (!layer || !layer.strokes)
                    continue;

                var strokeIndex;
                for (strokeIndex = 0; strokeIndex < layer.strokes.length; ++strokeIndex)
                    addUniqueStroke(selected, seen, layerIndex, strokeIndex,
                                    layer.strokes[strokeIndex]);
            }
        }

        return {
            descriptor: descriptor,
            drawingSelection: drawingSelection,
            selected: selected
        };
    }

    function getLayerNameFromReadNode(readNode, elementId)
    {
        try
        {
            if (!readNode || node.type(readNode) !== "READ" ||
                String(node.getElementId(readNode)) !== String(elementId))
                return "";

            var layerAttr = node.getAttr(readNode, frame.current(), "DRAWING.ELEMENT.LAYER");
            if (layerAttr)
                return layerAttr.textValue() || "";
        }
        catch (_error)
        {
            // Standard, non-synced drawing layers do not need a layer name.
        }
        return "";
    }

    function collectAllSelectedDrawings(currentDrawing, artIndex, readNode)
    {
        var result = [];
        var seenDrawings = {};

        function appendIfSelected(drawingDescriptor)
        {
            if (!drawingDescriptor)
                return;

            var id = String(drawingDescriptor.drawingId || drawingDescriptor.exposure || "");
            if (id && seenDrawings[id])
                return;

            var collected;
            try
            {
                collected = collectSelectedStrokes(drawingDescriptor, artIndex);
            }
            catch (_error)
            {
                return;
            }

            if (!collected || collected.selected.length === 0)
                return;

            collected.readNode = readNode || "";
            if (id)
                seenDrawings[id] = true;
            result.push(collected);
        }

        appendIfSelected(currentDrawing);

        // "Apply to All Frames" stores a vector selection on each affected
        // drawing substitution. Drawing.numberOf/name lets us inspect those
        // selections without changing the current frame.
        var elementId = currentDrawing.elementId;
        if (elementId === undefined || elementId === null)
            return result;

        var syncedLayerName = getLayerNameFromReadNode(readNode, elementId);
        var drawingCount = Drawing.numberOf(elementId);
        var drawingIndex;
        for (drawingIndex = 0; drawingIndex < drawingCount; ++drawingIndex)
        {
            var exposure = Drawing.name(elementId, drawingIndex);
            if (exposure === undefined || exposure === null || String(exposure) === "")
                continue;

            var keyOptions = {
                elementId: elementId,
                exposure: String(exposure)
            };
            if (syncedLayerName)
                keyOptions.layer = syncedLayerName;

            var drawingKey = Drawing.Key(keyOptions);
            if (drawingKey && drawingKey.isValid)
                appendIfSelected(drawingKey);
        }

        return result;
    }

    function getCandidateReadNodes()
    {
        var result = [];
        var seen = {};

        function append(nodePath)
        {
            if (!nodePath || seen[nodePath])
                return;
            try
            {
                if (node.type(nodePath) !== "READ")
                    return;
            }
            catch (_error)
            {
                return;
            }
            seen[nodePath] = true;
            result.push(nodePath);
        }

        // Selected Timeline/Node View READ nodes are checked first.
        try
        {
            var selectedCount = selection.numberOfNodesSelected();
            var selectedIndex;
            for (selectedIndex = 0; selectedIndex < selectedCount; ++selectedIndex)
                append(selection.selectedNode(selectedIndex));
        }
        catch (_selectedError) {}

        // With "Apply to Visible Drawing Layers", Harmony can keep only the
        // active layer selected at node level. Inspect all READ nodes and keep
        // only drawings on which Drawing.selection reports vector selection.
        try
        {
            var allReads = node.getNodes(["READ"]);
            var readIndex;
            for (readIndex = 0; readIndex < allReads.length; ++readIndex)
                append(allReads[readIndex]);
        }
        catch (_allReadsError) {}

        return result;
    }

    function collectTargetsAcrossReadNodes(settings)
    {
        var targets = [];
        var seenTargets = {};

        function appendTargets(items)
        {
            var i;
            for (i = 0; i < items.length; ++i)
            {
                var drawing = items[i].descriptor.drawing;
                var key = String(drawing.elementId || "") + ":" +
                          String(drawing.drawingId || drawing.exposure || "") + ":" +
                          String(drawing.layer || "") + ":" +
                          String(items[i].descriptor.art);
                if (seenTargets[key])
                {
                    var existing = targets[seenTargets[key] - 1];
                    if (!existing.readNode && items[i].readNode)
                        existing.readNode = items[i].readNode;
                    continue;
                }
                seenTargets[key] = targets.length + 1;
                targets.push(items[i]);
            }
        }

        var readNodes = getCandidateReadNodes();
        var artOrder = [settings.activeArt];
        var artSeen = {};
        artSeen[String(settings.activeArt)] = true;
        var artIndex;
        for (artIndex = 0; artIndex <= 3; ++artIndex)
        {
            if (!artSeen[String(artIndex)])
            {
                artSeen[String(artIndex)] = true;
                artOrder.push(artIndex);
            }
        }

        var artOrderIndex;
        for (artOrderIndex = 0; artOrderIndex < artOrder.length; ++artOrderIndex)
        {
            var currentArt = artOrder[artOrderIndex];

            // Always include the active drawing, even if its READ node cannot
            // be resolved from the node selection.
            appendTargets(collectAllSelectedDrawings(settings.currentDrawing,
                                                     currentArt, ""));

            var i;
            for (i = 0; i < readNodes.length; ++i)
            {
                var currentKey;
                try
                {
                    currentKey = Drawing.Key({
                        node: readNodes[i],
                        frame: frame.current()
                    });
                }
                catch (_keyError)
                {
                    continue;
                }

                if (!currentKey || !currentKey.isValid)
                    continue;

                appendTargets(collectAllSelectedDrawings(currentKey,
                                                         currentArt,
                                                         readNodes[i]));
            }
        }

        return targets;
    }

    var settings = Tools.getToolSettings();
    if (!settings || !settings.currentDrawing || !settings.currentDrawing.isValid)
    {
        showInfo("No active vector drawing was found.\nSelect artwork in Camera or Drawing view and run the script again.");
        return;
    }

    var targets = collectTargetsAcrossReadNodes(settings);
    if (targets.length === 0)
    {
        showInfo("No vector strokes are selected.\nUse the Select tool on the drawing artwork, then run the script again.");
        return;
    }

    var dialog = new Dialog();
    var readNames = {};
    var drawingNames = {};
    var artLayers = {};
    var readCount = 0;
    var drawingCount = 0;
    var artLayerCount = 0;
    var targetCounter;
    for (targetCounter = 0; targetCounter < targets.length; ++targetCounter)
    {
        if (targets[targetCounter].readNode && !readNames[targets[targetCounter].readNode])
        {
            readNames[targets[targetCounter].readNode] = true;
            ++readCount;
        }

        var targetDrawing = targets[targetCounter].descriptor.drawing;
        var drawingKey = String(targetDrawing.elementId || "") + ":" +
                         String(targetDrawing.drawingId || targetDrawing.exposure || "") + ":" +
                         String(targetDrawing.layer || "");
        if (!drawingNames[drawingKey])
        {
            drawingNames[drawingKey] = true;
            ++drawingCount;
        }

        var targetArt = String(targets[targetCounter].descriptor.art);
        if (!artLayers[targetArt])
        {
            artLayers[targetArt] = true;
            ++artLayerCount;
        }
    }

    dialog.title = TOOL_NAME + " - " + drawingCount + " drawing(s)" +
                   (readCount ? " / " + readCount + " READ(s)" : "") +
                   " / " + artLayerCount + " art layer(s)";
    dialog.okButtonText = "Apply";
    dialog.cancelButtonText = "Cancel";
    dialog.width = 430;

    var translateX = makeNumber("Move X", preferences.getDouble(PREF + "MOVE_X", 0.0), 4, -1000000, 1000000);
    var translateY = makeNumber("Move Y", preferences.getDouble(PREF + "MOVE_Y", 0.0), 4, -1000000, 1000000);
    var scaleX = makeNumber("Scale X (%)", preferences.getDouble(PREF + "SCALE_X", 110.0), 3, -10000, 10000);
    var scaleY = makeNumber("Scale Y (%)", preferences.getDouble(PREF + "SCALE_Y", 110.0), 3, -10000, 10000);
    var rotationZ = makeNumber("Rotation Z (deg)", preferences.getDouble(PREF + "ROTATION_Z", 0.0), 3, -36000, 36000);
    var skewX = makeNumber("Skew X (deg)", preferences.getDouble(PREF + "SKEW_X", 0.0), 3, -89.0, 89.0);
    var skewY = makeNumber("Skew Y (deg)", preferences.getDouble(PREF + "SKEW_Y", 0.0), 3, -89.0, 89.0);

    dialog.add(translateX);
    dialog.add(translateY);
    dialog.add(scaleX);
    dialog.add(scaleY);
    dialog.add(rotationZ);
    dialog.add(skewX);
    dialog.add(skewY);

    if (!dialog.exec())
        return;

    preferences.setDouble(PREF + "MOVE_X", translateX.value);
    preferences.setDouble(PREF + "MOVE_Y", translateY.value);
    preferences.setDouble(PREF + "SCALE_X", scaleX.value);
    preferences.setDouble(PREF + "SCALE_Y", scaleY.value);
    preferences.setDouble(PREF + "ROTATION_Z", rotationZ.value);
    preferences.setDouble(PREF + "SKEW_X", skewX.value);
    preferences.setDouble(PREF + "SKEW_Y", skewY.value);

    var sx = scaleX.value / 100.0;
    var sy = scaleY.value / 100.0;
    var radians = Math.PI / 180.0;
    var angle = rotationZ.value * radians;
    var shearX = Math.tan(skewX.value * radians);
    var shearY = Math.tan(skewY.value * radians);
    var cosA = Math.cos(angle);
    var sinA = Math.sin(angle);

    // Build one shared pivot per drawing across every selected art layer.
    // This keeps Line Art, Colour Art, Underlay and Overlay registered when
    // they have different individual bounding boxes.
    var sharedPivotBounds = {};
    var pivotTargetIndex;
    for (pivotTargetIndex = 0; pivotTargetIndex < targets.length; ++pivotTargetIndex)
    {
        var pivotTarget = targets[pivotTargetIndex];
        var pivotDrawing = pivotTarget.descriptor.drawing;
        var pivotKey = String(pivotDrawing.elementId || "") + ":" +
                       String(pivotDrawing.drawingId || pivotDrawing.exposure || "") + ":" +
                       String(pivotDrawing.layer || "");

        if (!sharedPivotBounds[pivotKey])
        {
            sharedPivotBounds[pivotKey] = {
                minX: Number.POSITIVE_INFINITY,
                maxX: Number.NEGATIVE_INFINITY,
                minY: Number.POSITIVE_INFINITY,
                maxY: Number.NEGATIVE_INFINITY
            };
        }

        var bounds = sharedPivotBounds[pivotKey];
        var pivotStrokeIndex;
        var pivotPointIndex;
        for (pivotStrokeIndex = 0; pivotStrokeIndex < pivotTarget.selected.length; ++pivotStrokeIndex)
        {
            var pivotPath = pivotTarget.selected[pivotStrokeIndex].sourcePath;
            for (pivotPointIndex = 0; pivotPointIndex < pivotPath.length; ++pivotPointIndex)
            {
                bounds.minX = Math.min(bounds.minX, pivotPath[pivotPointIndex].x);
                bounds.maxX = Math.max(bounds.maxX, pivotPath[pivotPointIndex].x);
                bounds.minY = Math.min(bounds.minY, pivotPath[pivotPointIndex].y);
                bounds.maxY = Math.max(bounds.maxY, pivotPath[pivotPointIndex].y);
            }
        }
    }

    scene.beginUndoRedoAccum(TOOL_NAME + " - " + targets.length + " drawing(s)");
    try
    {
        var targetIndex;
        for (targetIndex = 0; targetIndex < targets.length; ++targetIndex)
        {
            var target = targets[targetIndex];
            var selected = target.selected;

            var s;
            var p;
            var drawing = target.descriptor.drawing;
            var targetPivotKey = String(drawing.elementId || "") + ":" +
                                 String(drawing.drawingId || drawing.exposure || "") + ":" +
                                 String(drawing.layer || "");
            var sharedBounds = sharedPivotBounds[targetPivotKey];
            var pivotX = (sharedBounds.minX + sharedBounds.maxX) * 0.5;
            var pivotY = (sharedBounds.minY + sharedBounds.maxY) * 0.5;
            var modifications = [];

            // Matrix order: Scale -> Skew -> Rotation -> Translation.
            for (s = 0; s < selected.length; ++s)
            {
                var originalPath = selected[s].sourcePath;
                var transformedPath = [];

                for (p = 0; p < originalPath.length; ++p)
                {
                    var original = originalPath[p];
                    var x = (original.x - pivotX) * sx;
                    var y = (original.y - pivotY) * sy;

                    var shearedX = x + shearX * y;
                    var shearedY = y + shearY * x;

                    var rotatedX = cosA * shearedX - sinA * shearedY;
                    var rotatedY = sinA * shearedX + cosA * shearedY;

                    transformedPath.push({
                        x: pivotX + rotatedX + translateX.value,
                        y: pivotY + rotatedY + translateY.value,
                        onCurve: original.onCurve
                    });
                }

                modifications.push({
                    layer: selected[s].layer,
                    strokeIndex: selected[s].strokeIndex,
                    path: transformedPath
                });
            }

            DrawingTools.modifyStrokes({
                label: TOOL_NAME,
                drawing: target.descriptor.drawing,
                art: target.descriptor.art,
                strokes: modifications
            });

            var restoredSelection = [];
            for (s = 0; s < selected.length; ++s)
            {
                restoredSelection.push({
                    stroke: true,
                    layer: selected[s].layer,
                    strokeIndex: selected[s].strokeIndex
                });
            }
            Drawing.selection.set({
                drawing: target.descriptor.drawing,
                art: target.descriptor.art,
                selectedStrokes: restoredSelection
            });
        }
    }
    finally
    {
        scene.endUndoRedoAccum();
    }
}
