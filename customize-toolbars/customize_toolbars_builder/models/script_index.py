"""Scan Harmony global script folders and package folders for launcher scripts
(``*.js``) and describe each one: sibling files, convention icon, source package
(if inside a package), and path-resolution style.

Pure stdlib. No Qt.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .harmony_locations import discover_external_package_roots

# String literals a launcher uses to reach a sibling file, e.g.
#   scriptFolder + "/" + "LP_foo.py"      scriptFolder + "/LP_foo.py"
#   require(scriptFolder + "/helper.js")  include(root + "/thing.js")
_SIBLING_RE = re.compile(
    r"""["']([A-Za-z0-9_./-]+\.(?:py|js|json|ui|png|svg))["']"""
)
_FOLDER_TOKEN_RE = re.compile(
    r"\b(scriptFolder|scriptPath|packageFolder|root|folder|scriptDir)\b"
)

_ICON_EXTS = (".png", ".svg")

# Package bootstrap / view files that are not standalone toolbar launcher scripts.
_PACKAGE_SKIP_FILES = {
    "configure.js",
    "menu_configure.js",
    "bootstrap.js",
    "index.js",
    "view.js",
}


@dataclass
class ScriptInfo:
    name: str                      # basename without .js
    path: Path                     # the .js file
    root: Path                     # source root (or package folder) it was found under
    entry: str                     # best guess at the main function (usually == name)
    has_py: bool = False
    ui_files: list[Path] = field(default_factory=list)
    icon: Path | None = None       # script-icons/<name>.<ext>, icons/<name>.<ext>, or sibling
    launcher_kind: str = "unknown" # file_fallback | env_only | require_run | plain | unknown
    sibling_refs: list[str] = field(default_factory=list)  # filenames it string-references
    package_name: str | None = None  # package folder name if discovered inside a package

    @property
    def portable(self) -> bool:
        """True if bundling the script into a standalone .zip package can't break
        its own path resolution (it prefers __file__, or references nothing external)."""
        if self.launcher_kind == "env_only":
            return False
        return True


def _classify(text: str, name: str) -> tuple[str, str]:
    has_file = "__file__" in text
    has_env = "TOONBOOM_GLOBAL_SCRIPT_LOCATION" in text
    has_run = bool(re.search(r"exports\.run\b|\.run\s*\(", text))

    if has_env and not has_file:
        kind = "env_only"
    elif has_file and has_env:
        kind = "file_fallback"
    elif has_run and "require(" in text:
        kind = "require_run"
    elif re.search(r"^\s*function\s+" + re.escape(name) + r"\s*\(", text, re.MULTILINE):
        kind = "plain"
    else:
        kind = "unknown"

    m = re.search(r"exports\.(\w+)\s*=\s*\1\b", text)
    if m:
        entry = m.group(1)
    elif re.search(r"^\s*function\s+" + re.escape(name) + r"\s*\(", text, re.MULTILINE):
        entry = name
    elif "exports.run" in text:
        entry = "run"
    else:
        entry = name
    return kind, entry


def _sibling_refs(text: str, self_name: str) -> list[str]:
    refs: list[str] = []
    for line in text.splitlines():
        if not _FOLDER_TOKEN_RE.search(line) and "require(" not in line and "include(" not in line:
            continue
        for match in _SIBLING_RE.findall(line):
            fname = match.split("/")[-1]
            if fname and fname != self_name + ".js" and fname not in refs:
                refs.append(fname)
    return refs


def _find_icon(name: str, root: Path, js_path: Path) -> Path | None:
    bases = (
        root / "script-icons",
        root / "icons",
        js_path.parent,
        js_path.parent / "icons",
        js_path.parent / "script-icons",
    )
    for base in bases:
        for ext in _ICON_EXTS:
            candidate = base / (name + ext)
            if candidate.is_file():
                return candidate
    return None


def describe_script(
    js_path: Path, root: Path, package_name: str | None = None
) -> ScriptInfo:
    name = js_path.stem
    text = js_path.read_text(encoding="utf-8", errors="replace")
    kind, entry = _classify(text, name)
    info = ScriptInfo(
        name=name,
        path=js_path,
        root=root,
        entry=entry,
        has_py=(js_path.with_suffix(".py")).is_file(),
        ui_files=sorted(js_path.parent.glob(name + "*.ui")),
        icon=_find_icon(name, root, js_path),
        launcher_kind=kind,
        sibling_refs=_sibling_refs(text, name),
        package_name=package_name,
    )
    return info


def _is_single_package(folder: Path) -> bool:
    return (folder / "configure.js").is_file() or (folder / "tbpackage.json").is_file()


def _scan_one_package(pkg_dir: Path, excluded: set[str]) -> list[ScriptInfo]:
    if pkg_dir.name.startswith((".", "_")) or pkg_dir.name.lower() in excluded:
        return []
    found: list[ScriptInfo] = []
    search_dirs = [pkg_dir]
    if (pkg_dir / "scripts").is_dir():
        search_dirs.append(pkg_dir / "scripts")
    for sdir in search_dirs:
        for js_path in sorted(sdir.glob("*.js")):
            if js_path.name.startswith("_") or js_path.name.lower() in _PACKAGE_SKIP_FILES:
                continue
            found.append(describe_script(js_path, pkg_dir, package_name=pkg_dir.name))
    return found


def scan_scripts(
    roots: Iterable[Path],
    recursive: bool = False,
    exclude_packages: Iterable[str] = ("Customize_Toolbars",),
) -> list[ScriptInfo]:
    """Scan global script folders and package folders for launcher ``*.js`` files.

    * Global script folders (e.g. ``TOONBOOM_GLOBAL_SCRIPT_LOCATION``): scans
      ``*.js`` in the folder plus any subpackages under ``<root>/packages/``.
    * Package containers named ``packages`` or configured in
      ``TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER``: scans ``<pkg>/*.js`` and
      ``<pkg>/scripts/*.js`` across each package (skipping ``configure.js`` and
      ``exclude_packages``).
    * Individual package folders (containing ``configure.js``): scans that package.

    Global scripts take priority over copies inside packages; later global roots
    win on name collisions.
    """
    excluded = {p.lower() for p in exclude_packages}
    external_roots = {
        os.path.normcase(os.path.abspath(path)) for path in discover_external_package_roots()
    }
    by_name: dict[str, ScriptInfo] = {}

    def record_package_script(info: ScriptInfo) -> None:
        existing = by_name.get(info.name)
        if existing is not None and existing.package_name is None:
            return
        by_name[info.name] = info

    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue

        if root.name.lower() == "packages" or os.path.normcase(os.path.abspath(root)) in external_roots:
            for child in sorted(p for p in root.iterdir() if p.is_dir()):
                for info in _scan_one_package(child, excluded):
                    record_package_script(info)
            continue

        if _is_single_package(root):
            for info in _scan_one_package(root, excluded):
                by_name[info.name] = info
            continue

        # Global scripts root: also inspect <root>/packages/* if present, then let
        # top-level global scripts in <root> take precedence.
        pkgs_sub = root / "packages"
        if pkgs_sub.is_dir():
            for child in sorted(p for p in pkgs_sub.iterdir() if p.is_dir()):
                for info in _scan_one_package(child, excluded):
                    record_package_script(info)

        pattern = "**/*.js" if recursive else "*.js"
        for js_path in sorted(root.glob(pattern)):
            rel_posix = js_path.relative_to(root).as_posix()
            if (
                js_path.name.startswith("_")
                or js_path.name.lower() in _PACKAGE_SKIP_FILES
                or rel_posix.startswith("packages/")
                or "/packages/" in rel_posix
            ):
                continue
            info = describe_script(js_path, root)
            by_name[info.name] = info

    return sorted(by_name.values(), key=lambda s: s.name.lower())
