/**
 * Python launcher for LP_delete_deformer_points.
 *
 * The deletion logic lives in LP_delete_deformer_points.py
 *
 * @author Lilian Penzo
 * @version 1.0
 */

function LP_delete_deformer_points() {
    function _normalizePath(path) {
        return (path || "").split("\\").join("/");
    }

    function _trimTrailingSlash(path) {
        return (path || "").replace(/\/+$/, "");
    }

    function _folderFromCurrentFile() {
        try {
            if (typeof __file__ === "undefined" || !__file__) {
                return "";
            }
            var fullPath = _normalizePath(String(__file__));
            var idx = fullPath.lastIndexOf("/");
            if (idx <= 0) {
                return "";
            }
            return _trimTrailingSlash(fullPath.slice(0, idx));
        } catch (err) {
            return "";
        }
    }

    function _fileExists(filePath) {
        try {
            if (typeof QFile !== "undefined") {
                return (new QFile(filePath)).exists();
            }
        } catch (err) {}
        return false;
    }

    function _resolveScriptPy() {
        var scriptName = "LP_delete_deformer_points.py";
        var fromFile = _folderFromCurrentFile();
        var envFolder = _trimTrailingSlash(_normalizePath(System.getenv("TOONBOOM_GLOBAL_SCRIPT_LOCATION")));
        var userFolder = _trimTrailingSlash(_normalizePath(specialFolders.userScripts));
        var candidates = [
            fromFile,
            envFolder ? envFolder + "/harmony" : "",
            envFolder,
            userFolder
        ];

        for (var i = 0; i < candidates.length; i++) {
            var folder = _trimTrailingSlash(candidates[i]);
            if (folder && _fileExists(folder + "/" + scriptName)) {
                return folder + "/" + scriptName;
            }
        }

        var fallbackFolder = fromFile || (envFolder ? ((envFolder.slice(-8) !== "/harmony") ? envFolder + "/harmony" : envFolder) : userFolder);
        return fallbackFolder ? (fallbackFolder + "/" + scriptName) : scriptName;
    }

    function _nodeExists(path) {
        try {
            return !!path && !!node.type(path);
        } catch (err) {
            return false;
        }
    }

    function _deselectPaths(paths) {
        var removeMap = {};
        for (var i = 0; i < paths.length; i++) {
            if (paths[i]) {
                removeMap[String(paths[i])] = true;
            }
        }
        try {
            var keep = [];
            var count = selection.numberOfNodesSelected();
            for (var j = 0; j < count; j++) {
                var p = String(selection.selectedNode(j) || "");
                if (p && !removeMap[p]) {
                    keep.push(p);
                }
            }
            selection.clearSelection();
            for (var k = 0; k < keep.length; k++) {
                try { selection.addNodeToSelection(keep[k]); } catch (addErr) {}
            }
        } catch (selErr) {}
    }

    function _unlinkAndDeleteSurvivor(path) {
        if (!_nodeExists(path)) {
            return true;
        }
        try {
            for (var i = node.numberOfInputPorts(path) - 1; i >= 0; i--) {
                try {
                    node.unlink(path, i);
                } catch (inErr) {}
            }
        } catch (e0) {}

        try {
            for (var p = node.numberOfOutputPorts(path) - 1; p >= 0; p--) {
                for (var l = node.numberOfOutputLinks(path, p) - 1; l >= 0; l--) {
                    try {
                        var dst = node.dstNodeInfo(path, p, l);
                        if (dst && dst.node) {
                            node.unlink(dst.node, dst.port);
                        }
                    } catch (outErr) {}
                }
            }
        } catch (e1) {}

        try { node.deleteNode(path, true, true); } catch (delErr1) {}
        if (!_nodeExists(path)) {
            return true;
        }
        try { node.deleteNode(path, false, false); } catch (delErr2) {}
        return !_nodeExists(path);
    }

    function _outputLinkCount(path) {
        var total = 0;
        try {
            var ports = node.numberOfOutputPorts(path);
            for (var p = 0; p < ports; p++) {
                total += Number(node.numberOfOutputLinks(path, p)) || 0;
            }
        } catch (err) {}
        return total;
    }

    function _snapshotSelectedCurves() {
        var out = [];
        try {
            var count = selection.numberOfNodesSelected();
            for (var i = 0; i < count; i++) {
                var p = String(selection.selectedNode(i) || "");
                if (p && node.type(p) === "CurveModule") {
                    out.push({ path: p, outputsBefore: _outputLinkCount(p) });
                }
            }
        } catch (err) {}
        return out;
    }

    function _cleanupSurvivingTargetNodes(pythonCodeObject, preSelectedCurves) {
        var targetPaths = [];
        try {
            if (pythonCodeObject.py.get_last_target_paths_json) {
                var raw = pythonCodeObject.py.get_last_target_paths_json();
                targetPaths = JSON.parse(String(raw || "[]")) || [];
            }
        } catch (parseErr) {
            targetPaths = [];
        }

        if (!targetPaths.length && preSelectedCurves && preSelectedCurves.length) {
            for (var c = 0; c < preSelectedCurves.length; c++) {
                var item = preSelectedCurves[c];
                if (_nodeExists(item.path) && item.outputsBefore > 0 && _outputLinkCount(item.path) === 0) {
                    targetPaths.push(item.path);
                }
            }
        }

        var survivors = [];
        for (var i = 0; i < targetPaths.length; i++) {
            var p = String(targetPaths[i] || "");
            if (_nodeExists(p)) {
                survivors.push(p);
            }
        }

        if (survivors.length > 0) {
            _deselectPaths(survivors);
            scene.beginUndoRedoAccum("LP Delete Deformer Points - Cleanup");
            try {
                for (var s = 0; s < survivors.length; s++) {
                    if (!_unlinkAndDeleteSurvivor(survivors[s])) {
                        MessageLog.trace("[LP Delete Deformer Points] JS cleanup could not remove: " + survivors[s]);
                    } else {
                        MessageLog.trace("[LP Delete Deformer Points] JS cleanup removed: " + survivors[s]);
                    }
                }
            } finally {
                scene.endUndoRedoAccum();
            }
        }

        try {
            if (typeof view !== "undefined" && view && view.refreshViews) {
                view.refreshViews();
            }
        } catch (viewErr) {}
    }

    var preSelectedCurves = _snapshotSelectedCurves();
    var scriptPy = _resolveScriptPy();
    MessageLog.trace("[LP Delete Deformer Points] JS v2026-12-09.2 loading " + scriptPy);

    var pythonCodeObject = PythonManager.createPyObject(scriptPy);
    var result = pythonCodeObject.py.run_from_disk
        ? pythonCodeObject.py.run_from_disk(scriptPy)
        : pythonCodeObject.py.main();
    _cleanupSurvivingTargetNodes(pythonCodeObject, preSelectedCurves);
    MessageLog.trace(result);
    return result;
}
