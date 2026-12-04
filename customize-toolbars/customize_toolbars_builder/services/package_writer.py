"""Render a ToolbarProject into a Harmony package folder:

    <out>/<PackageName>/
      configure.js            (verbatim from the engine tree)
      tbpackage.json          (from project metadata)
      engine/*                (verbatim)
      toolbars/<id>.json      (one per project toolbar, + $schema hint)
      icons/*                 (generated SVG badges; + real icons only when bundling)
      scripts/*               (created ONLY when bundle_scripts=True, e.g. .zip export)

By default (``bundle_scripts=False``), NO scripts or existing icons are copied:
Harmony resolves them live from ``TOONBOOM_GLOBAL_SCRIPT_LOCATION`` and
``TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER`` at startup. Setting ``bundle_scripts=True``
produces a standalone self-contained package for ``.zip`` distribution.

Pure stdlib + dukpy. No Qt.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
from dataclasses import dataclass, field
from pathlib import Path

from ..models.harmony_locations import discover_script_roots
from ..models.script_index import ScriptInfo, scan_scripts
from . import engine_assets, icon_badges, planner
from .companion_resolver import CompanionSet, resolve


@dataclass
class WriteReport:
    package_dir: Path
    toolbars: list[str] = field(default_factory=list)
    scripts_referenced: list[str] = field(default_factory=list)
    scripts_bundled: list[str] = field(default_factory=list)
    icons_written: list[str] = field(default_factory=list)
    badges_generated: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def text(self) -> str:
        if self.scripts_bundled:
            scripts_line = "  scripts:  {} file(s) bundled".format(len(self.scripts_bundled))
        else:
            scripts_line = "  scripts:  {} live from global/packages (0 copied)".format(
                len(self.scripts_referenced)
            )
        lines = [
            "package: {}".format(self.package_dir),
            "  toolbars: " + (", ".join(self.toolbars) or "(none)"),
            scripts_line,
            "  icons:    {} ({} generated badges)".format(
                len(self.icons_written), len(self.badges_generated)
            ),
        ]
        for w in self.warnings:
            lines.append("  ! " + w)
        return "\n".join(lines)


def write_package(
    project,
    out_dir: str | Path,
    script_index: dict[str, ScriptInfo] | None = None,
    harmony_version: int = 0,
    bundle_scripts: bool = False,
) -> WriteReport:
    out_dir = Path(out_dir)
    pkg = out_dir / project.package_name
    if script_index is None:
        script_index = _index_from_roots(project)

    engine_src = engine_assets.engine_dir()
    cfg_src = engine_assets.configure_js_path()
    same_engine = os.path.normcase(os.path.abspath(engine_src)) == os.path.normcase(
        os.path.abspath(pkg / "engine")
    )

    # Clean managed directories so rebuilds remove deleted toolbars or old bundled files.
    managed_subs = ("toolbars", "scripts", "icons") if same_engine else ("engine", "toolbars", "scripts", "icons")
    for sub in managed_subs:
        sub_dir = pkg / sub
        if sub_dir.exists():
            _rmtree(sub_dir)
    for sub in ("engine", "toolbars", "icons"):
        (pkg / sub).mkdir(parents=True, exist_ok=True)
    if bundle_scripts:
        (pkg / "scripts").mkdir(parents=True, exist_ok=True)

    report = WriteReport(package_dir=pkg)

    # --- engine + configure.js (verbatim) ---
    if not same_engine:
        for name in engine_assets.ENGINE_FILES:
            shutil.copy2(engine_src / name, pkg / "engine" / name)
        shutil.copy2(cfg_src, pkg / "configure.js")

    # --- tbpackage.json ---
    (pkg / "tbpackage.json").write_text(
        json.dumps(
            {
                "name": project.package_name,
                "packageShortName": project.package_name,
                "version": project.version,
                "description": project.description,
                "author": project.author,
                "isProtected": False,
            },
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    # --- scripts & icons ---
    globs_by_name = project.companion_globs()
    for name in sorted(project.script_names()):
        info = script_index.get(name)
        if info is None:
            report.warnings.append("script not found in source roots: " + name)
            continue
        report.scripts_referenced.append(name)
        if bundle_scripts:
            cs: CompanionSet = resolve(info, globs_by_name.get(name))
            for f in cs.scripts:
                _copy(f, pkg / "scripts")
                report.scripts_bundled.append(f.name)
            for f in cs.icons:
                _copy(f, pkg / "icons")
                report.icons_written.append(f.name)
            for u in cs.unresolved:
                report.warnings.append("{}: could not resolve companion '{}'".format(name, u))
            if info.launcher_kind == "env_only":
                report.warnings.append(
                    "{}: reads TOONBOOM_GLOBAL_SCRIPT_LOCATION with no __file__ fallback — "
                    "keep that env var set on the target machine, or patch the script".format(name)
                )

    if bundle_scripts:
        known_scripts = {p.stem for p in (pkg / "scripts").glob("*.js")}
        known_icons = {p.name for p in (pkg / "icons").iterdir() if p.is_file()}
    else:
        known_scripts = set(script_index.keys())
        known_icons = _live_icon_names(project, script_index)

    # --- toolbars/*.json + generated badges (naming from the real planner) ---
    for tb in project.toolbars:
        doc = {"$schema": "../engine/toolbar.schema.json"}
        doc.update({k: v for k, v in tb.items() if k != "$schema"})
        (pkg / "toolbars" / (tb["id"] + ".json")).write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        report.toolbars.append(tb["id"])

        plan = planner.run_plan(
            {k: v for k, v in tb.items() if k != "$schema"},
            scripts=known_scripts,
            icons=known_icons,
            harmony_version=harmony_version,
        )
        for w in plan.get("warnings", []):
            if w.split(":")[0] not in ("ICON_MISSING",):
                report.warnings.append("{}: {}".format(tb["id"], w))
        for gi in plan.get("generatedIcons", []):
            dst = pkg / "icons" / gi["name"]
            if dst.exists():
                continue
            svg = icon_badges.badge_svg(
                icon_badges.abbreviate(gi["text"], 3), border=gi.get("border", False)
            )
            dst.write_text(svg + "\n", encoding="utf-8")
            report.badges_generated.append(gi["name"])
            report.icons_written.append(gi["name"])
            known_icons.add(gi["name"])

    return report


# ------------------------------------------------------------------- helpers ---


def _rmtree(path: Path) -> None:
    def _onerror(func, p, _exc_info):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass

    shutil.rmtree(path, onerror=_onerror)


def _copy(src: Path, dst_dir: Path) -> Path:
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    shutil.copy2(src, dst)
    return dst


def _live_icon_names(project, script_index: dict[str, ScriptInfo]) -> set[str]:
    names = {i.icon.name for i in script_index.values() if i.icon is not None}
    for root in project.source_roots:
        root = Path(root)
        for sub in ("script-icons", "icons"):
            d = root / sub
            if d.is_dir():
                for p in d.iterdir():
                    if p.is_file():
                        names.add(p.name)
    return names


def _index_from_roots(project) -> dict[str, ScriptInfo]:
    roots = [Path(p) for p in project.source_roots] if project.source_roots else discover_script_roots()
    infos = scan_scripts(roots, exclude_packages=(project.package_name,)) if roots else []
    return {i.name: i for i in infos}
