/**
 * Customize_Toolbars — engine/index.js
 *
 * Bootstrap: scan toolbars/, resolve scripts & icons directly from
 * TOONBOOM_GLOBAL_SCRIPT_LOCATION and installed packages (with bundled
 * scripts/ + icons/ as fallback for standalone exports), turn each config into
 * a plan (engine/plan.js), and replay it into Harmony (engine/register.js).
 *
 * @author Lilian Penzo
 */

// Harmony's require() is unreliable with relative paths from a nested module
// (see harmony/packages/UIManagerFramework/bootstrap.js), so engine siblings are
// required by absolute path inside bootstrap() once packageFolder is known.
var fs = null;
var logMod = null;
var planMod = null;
var registerMod = null;
var iconGen = null;

function loadModules(root) {
  fs = require(root + "/engine/fsutil.js");
  logMod = require(root + "/engine/log.js");
  planMod = require(root + "/engine/plan.js");
  registerMod = require(root + "/engine/register.js");
  iconGen = require(root + "/engine/icongen.js");
}

function splitEnvPaths(raw) {
  if (!raw) {
    return [];
  }
  var parts = String(raw).split(";");
  var out = [];
  for (var i = 0; i < parts.length; i += 1) {
    var clean = fs.normalizePath(parts[i].replace(/^\s+|\s+$/g, ""));
    if (clean) {
      out.push(clean);
    }
  }
  return out;
}

function parentFolder(path) {
  var idx = path.lastIndexOf("/");
  return idx > 0 ? path.slice(0, idx) : "";
}

function baseName(path) {
  var idx = path.lastIndexOf("/");
  return idx >= 0 ? path.slice(idx + 1) : path;
}

function loadPackageMeta(root) {
  var raw = fs.readText(root + "/tbpackage.json");
  if (!raw) {
    return {};
  }
  var parsed = fs.parseJsonc(raw, "tbpackage.json");
  return parsed.ok && parsed.value ? parsed.value : {};
}

/**
 * Build ordered search roots for live scripts and icons:
 *   1. TOONBOOM_GLOBAL_SCRIPT_LOCATION
 *   2. packages inside TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER
 *   3. packages inside <TOONBOOM_GLOBAL_SCRIPT_LOCATION>/packages
 *   4. sibling packages next to packageFolder (+ parent harmony/ if inside harmony/packages/)
 *   5. optional extra sourceRoots in tbpackage.json
 *   6. bundled <packageFolder>/scripts and <packageFolder>/icons fallback
 */
function collectSearchPaths(root, meta) {
  var scriptDirs = [];
  var iconDirs = [];
  var seenScripts = {};
  var seenIcons = {};
  var rootKey = root.toLowerCase();

  function addDir(list, seen, dir) {
    var norm = fs.normalizePath(dir);
    if (!norm) {
      return;
    }
    var key = norm.toLowerCase();
    if (!seen[key] && fs.isDir(norm)) {
      seen[key] = true;
      list.push(norm);
    }
  }

  function addScriptRoot(dir) {
    var norm = fs.normalizePath(dir);
    if (!norm) {
      return;
    }
    addDir(scriptDirs, seenScripts, norm);
    addDir(iconDirs, seenIcons, norm + "/script-icons");
    addDir(iconDirs, seenIcons, norm + "/icons");
    addDir(iconDirs, seenIcons, norm);
  }

  function addPackagesContainer(pkgsDir) {
    var norm = fs.normalizePath(pkgsDir);
    if (!norm || !fs.isDir(norm)) {
      return;
    }
    var names = fs.listDirs(norm);
    names.sort();
    for (var i = 0; i < names.length; i += 1) {
      var name = names[i];
      if (!name || name.charAt(0) === "." || name.charAt(0) === "_") {
        continue;
      }
      var pkgPath = norm + "/" + name;
      if (pkgPath.toLowerCase() === rootKey) {
        continue;
      }
      addDir(scriptDirs, seenScripts, pkgPath);
      addDir(scriptDirs, seenScripts, pkgPath + "/scripts");
      addDir(iconDirs, seenIcons, pkgPath + "/icons");
      addDir(iconDirs, seenIcons, pkgPath + "/script-icons");
      addDir(iconDirs, seenIcons, pkgPath);
    }
  }

  var globalDirs = splitEnvPaths(fs.getenv("TOONBOOM_GLOBAL_SCRIPT_LOCATION"));
  var extPkgDirs = splitEnvPaths(fs.getenv("TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER"));

  var g;
  for (g = 0; g < globalDirs.length; g += 1) {
    addScriptRoot(globalDirs[g]);
  }
  for (var e = 0; e < extPkgDirs.length; e += 1) {
    addPackagesContainer(extPkgDirs[e]);
  }
  for (g = 0; g < globalDirs.length; g += 1) {
    addPackagesContainer(globalDirs[g] + "/packages");
  }

  var siblingsDir = parentFolder(root);
  if (siblingsDir) {
    addPackagesContainer(siblingsDir);
    if (baseName(siblingsDir).toLowerCase() === "packages") {
      var maybeHarmonyDir = parentFolder(siblingsDir);
      if (maybeHarmonyDir && fs.isDir(maybeHarmonyDir + "/script-icons")) {
        addScriptRoot(maybeHarmonyDir);
      }
    }
  }

  var extraRoots = (meta && meta.sourceRoots) ? meta.sourceRoots : [];
  for (var r = 0; r < extraRoots.length; r += 1) {
    var sr = fs.normalizePath(extraRoots[r]);
    if (!sr) {
      continue;
    }
    if (baseName(sr).toLowerCase() === "packages") {
      addPackagesContainer(sr);
    } else {
      addScriptRoot(sr);
      addPackagesContainer(sr + "/packages");
    }
  }

  // Bundled fallback (standalone .zip packages)
  addDir(scriptDirs, seenScripts, root + "/scripts");
  addDir(iconDirs, seenIcons, root + "/icons");

  return { scriptDirs: scriptDirs, iconDirs: iconDirs };
}

/** Render plan.generatedIcons into icons/ when the file is missing. */
function materializeIcons(plan, iconsDir, log) {
  for (var i = 0; i < plan.generatedIcons.length; i += 1) {
    var g = plan.generatedIcons[i];
    var path = iconsDir + "/" + g.name;
    if (fs.exists(path)) {
      continue;
    }
    var svg = iconGen.badgeSvg(iconGen.abbreviate(g.text, 3), { border: g.border });
    if (!fs.writeText(path, svg)) {
      log.warn("could not write generated icon " + g.name + " (folder read-only?)");
    }
  }
}

function detectHarmonyVersion() {
  try {
    var raw = "";
    if (typeof about !== "undefined" && about.getVersionString) {
      raw = String(about.getVersionString());
    }
    var m = raw.match(/(\d+)/);
    return m ? parseInt(m[1], 10) : 0;
  } catch (e) {
    return 0;
  }
}

/** List toolbars/*.{json,js}, one entry per basename, .js preferred over .json. */
function collectConfigFiles(dir) {
  var names = fs.listFiles(dir, ["*.json", "*.js"]);
  var byId = {};
  for (var i = 0; i < names.length; i += 1) {
    var name = names[i];
    if (name.charAt(0) === "_" || name.charAt(0) === ".") {
      continue;
    }
    var dot = name.lastIndexOf(".");
    var id = name.slice(0, dot);
    var ext = name.slice(dot + 1).toLowerCase();
    if (!byId[id] || ext === "js") {
      byId[id] = { id: id, ext: ext, path: dir + "/" + name };
    }
  }
  var out = [];
  for (var key in byId) {
    if (byId.hasOwnProperty(key)) {
      out.push(byId[key]);
    }
  }
  out.sort(function (a, b) { return a.id < b.id ? -1 : (a.id > b.id ? 1 : 0); });
  return out;
}

function loadConfig(entry, envCtx, log) {
  if (entry.ext === "js") {
    var mod = require(entry.path);
    if (typeof mod.build === "function") {
      return mod.build(envCtx);
    }
    if (mod.toolbar) {
      return mod.toolbar;
    }
    log.error(entry.id + ".js must export `toolbar` (object) or `build` (function)");
    return null;
  }
  var parsed = fs.parseJsonc(fs.readText(entry.path), entry.id + ".json");
  if (!parsed.ok) {
    log.error(parsed.error);
    return null;
  }
  return parsed.value;
}

function bootstrap(packageFolder) {
  var root = String(packageFolder || "").split("\\").join("/").replace(/\/+$/, "");
  loadModules(root);
  var log = logMod.create();
  var toolbarsDir = root + "/toolbars";
  var scriptsDir = root + "/scripts";
  var iconsDir = root + "/icons";
  var iconsDirKey = iconsDir.toLowerCase();
  var scriptsDirKey = scriptsDir.toLowerCase();

  var configFiles = collectConfigFiles(toolbarsDir);
  if (!configFiles.length) {
    log.warn("no toolbar configs in " + toolbarsDir);
    return { ok: true, toolbars: 0 };
  }

  var meta = loadPackageMeta(root);
  var search = collectSearchPaths(root, meta);

  function resolveScript(base) {
    if (!base) {
      return null;
    }
    for (var i = 0; i < search.scriptDirs.length; i += 1) {
      var candidate = search.scriptDirs[i] + "/" + base + ".js";
      if (fs.exists(candidate)) {
        return candidate;
      }
    }
    return null;
  }

  function resolveIcon(name, scriptBase) {
    if (!name) {
      return null;
    }
    // Prefer icons co-located with the resolved script's own folder/package
    if (scriptBase) {
      var scriptPath = resolveScript(scriptBase);
      if (scriptPath) {
        var sDir = parentFolder(scriptPath);
        if (sDir && sDir.toLowerCase() !== scriptsDirKey) {
          var localDirs = [sDir + "/script-icons", sDir + "/icons", sDir];
          if (baseName(sDir).toLowerCase() === "scripts") {
            var pkgDir = parentFolder(sDir);
            if (pkgDir) {
              localDirs.push(pkgDir + "/icons", pkgDir + "/script-icons", pkgDir);
            }
          }
          for (var j = 0; j < localDirs.length; j += 1) {
            var localHit = localDirs[j] + "/" + name;
            if (fs.exists(localHit)) {
              return localHit;
            }
          }
        }
      }
    }
    for (var k = 0; k < search.iconDirs.length; k += 1) {
      var dir = search.iconDirs[k];
      var candidate = dir + "/" + name;
      if (fs.exists(candidate)) {
        return dir.toLowerCase() === iconsDirKey ? name : candidate;
      }
    }
    return null;
  }

  var envCtx = {
    packageFolder: root,
    harmonyVersion: detectHarmonyVersion(),
    isPaintMode: (typeof about !== "undefined" && about.isPaintMode) ? about.isPaintMode() : false
  };
  var planCtx = {
    scriptsDir: scriptsDir,
    harmonyVersion: envCtx.harmonyVersion,
    resolveScript: resolveScript,
    resolveIcon: resolveIcon,
    hasIcon: function (name) { return !!resolveIcon(name, null); },
    hasScript: function (base) { return !!resolveScript(base); }
  };

  var made = 0;
  for (var i = 0; i < configFiles.length; i += 1) {
    var entry = configFiles[i];
    var sub = log.child(entry.id);
    try {
      var config = loadConfig(entry, envCtx, sub);
      if (!config) {
        continue;
      }
      var plan = planMod.build(config, planCtx);
      for (var w = 0; w < plan.warnings.length; w += 1) {
        sub.warn(plan.warnings[w]);
      }
      if (!plan.ok) {
        sub.error("config produced no plan; skipped");
        continue;
      }
      materializeIcons(plan, iconsDir, sub);
      var tally = registerMod.apply(plan, { log: sub, iconsDir: iconsDir });
      sub.info(
        "loaded '" + plan.title + "' — " + tally.buttons + " buttons, " +
        tally.menuItems + " menu items, " + tally.shortcuts + " shortcuts" +
        (tally.errors ? " (" + tally.errors + " errors)" : "")
      );
      made += 1;
    } catch (err) {
      sub.error("failed to load: " + err);
    }
  }

  log.info("bootstrap complete — " + made + "/" + configFiles.length + " toolbars");
  return { ok: true, toolbars: made };
}

exports.bootstrap = bootstrap;
