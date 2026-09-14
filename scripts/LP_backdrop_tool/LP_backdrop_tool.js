/**
 * Python launcher for LP_backdrop_tool.
 *
 * The backdrop configuration logic lives in LP_backdrop_tool.py.
 *
 * @author Lilian Penzo
 * @version 1.0
 */


function LP_backdrop_tool(){


    var scriptFolder = System.getenv("TOONBOOM_GLOBAL_SCRIPT_LOCATION");
    scriptFolder = scriptFolder ? scriptFolder.split("\\").join("/") : "";
    if (!scriptFolder) {
        // Fallback: per-user Harmony scripts folder (AppData/Roaming on Windows).
        scriptFolder = (specialFolders.userScripts || "").split("\\").join("/");
    }
    var scriptPy = scriptFolder + "/" + "LP_backdrop_tool.py";
    MessageLog.trace( "Loading script  Python ... " + scriptPy)

    

    var pythonCodeObject = PythonManager.createPyObject(scriptPy);

    var result = pythonCodeObject.py.main();
    

    MessageLog.trace(result);

}