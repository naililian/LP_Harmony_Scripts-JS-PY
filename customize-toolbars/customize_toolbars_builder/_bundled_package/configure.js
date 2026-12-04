/**
 * Customize_Toolbars — package entry point.
 *
 * Declarative Harmony toolbars: drop a file in toolbars/ (JSON or JS) and get a
 * full toolbar + assignable shortcuts + an optional menu group, resolving
 * scripts directly from TOONBOOM_GLOBAL_SCRIPT_LOCATION and installed packages
 * (with bundled scripts/ fallback for standalone exports).
 *
 * @author Lilian Penzo
 */

function configure(packageFolder, packageName) {
  if (about.isPaintMode()) {
    return;
  }
  try {
    var root = String(packageFolder || "").split("\\").join("/").replace(/\/+$/, "");
    require(root + "/engine/index.js").bootstrap(root);
  } catch (err) {
    MessageLog.trace("[Customize_Toolbars] disabled: " + err);
  }
}

function init() {
  // Reserved. Toolbars are built in configure(); nothing to do post-load.
}

exports.configure = configure;
exports.init = init;
