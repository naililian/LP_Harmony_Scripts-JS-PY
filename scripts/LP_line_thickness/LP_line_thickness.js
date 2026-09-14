/**
 * Python launcher for LP_line_thickness.
 *
 * The line-thickness logic lives in LP_line_thickness.py.
 *
 * @author Lilian Penzo
 * @version 1.0
 */


function LP_line_thickness(){

    

    var scriptFolder = System.getenv("TOONBOOM_GLOBAL_SCRIPT_LOCATION");
    scriptFolder = scriptFolder ? scriptFolder.split("\\").join("/") : "";
    if (!scriptFolder) {
        // Fallback: per-user Harmony scripts folder (AppData/Roaming on Windows).
        scriptFolder = (specialFolders.userScripts || "").split("\\").join("/");
    }
    var scriptPy = scriptFolder + "/" + "LP_line_thickness.py";
    MessageLog.trace( "Loading script  Python ... " + scriptPy)

    

    var pythonCodeObject = PythonManager.createPyObject(scriptPy);

    var result = pythonCodeObject.py.main();
    

    MessageLog.trace(result);

}


