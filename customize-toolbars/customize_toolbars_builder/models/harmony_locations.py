"""Find the folders Harmony scans for scripts and script packages.

Harmony (Windows) reads scripts & packages from:
  * ``TOONBOOM_GLOBAL_SCRIPT_LOCATION`` (global scripts + ``packages/``)
  * ``TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER`` (external packages)
  * (dev) ``<repo>\\harmony`` and ``<repo>\\harmony\\packages``
  * ``%APPDATA%\\Toon Boom Animation\\<edition>\\<NNNN>-scripts\\packages`` (roaming)

Configured environment/repo package folders are listed before AppData Roaming so
the builder installs into the shared/external packages folder by default rather
than copying files into Roaming.

Pure stdlib. No Qt.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

_VERSION_RE = re.compile(r"(?:^|full-)(\d{4})-")


@dataclass
class PackageLocation:
    path: Path
    label: str
    kind: str          # "env" | "global" | "repo" | "roaming"
    exists: bool
    writable: bool

    def as_dict(self) -> dict:
        return {
            "path": str(self.path),
            "label": self.label,
            "kind": self.kind,
            "exists": self.exists,
            "writable": self.writable,
        }


def _writable(path: Path) -> bool:
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return os.access(probe, os.W_OK)


def _make(path: Path, label: str, kind: str) -> PackageLocation:
    path = Path(path)
    return PackageLocation(
        path=path,
        label=label,
        kind=kind,
        exists=path.is_dir(),
        writable=_writable(path),
    )


def _split_env_paths(raw: str | None) -> list[Path]:
    if not raw:
        return []
    out: list[Path] = []
    for part in str(raw).split(";"):
        clean = part.strip().strip('"')
        if clean:
            out.append(Path(clean))
    return out


def _version_label(edition_dir: str, nnnn: str) -> str:
    # 2500 -> "25", 2700 -> "27"
    major = str(int(nnnn) // 100)
    edition = edition_dir.replace("Toon Boom Harmony", "").replace("Toon Boom", "").strip()
    return "Harmony {} {} (roaming)".format(major, edition).replace("  ", " ").strip()


def _roaming_versions(tba: Path) -> list[tuple[str, str, Path]]:
    """(edition_dir_name, NNNN, packages_path) for every version found under a
    Toon Boom Animation folder."""
    found: dict[tuple[str, str], Path] = {}
    try:
        editions = sorted(p for p in tba.iterdir() if p.is_dir())
    except OSError:
        return []
    for edition_dir in editions:
        try:
            children = list(edition_dir.iterdir())
        except OSError:
            continue
        for child in children:
            m = _VERSION_RE.match(child.name)
            if m:
                nnnn = m.group(1)
                found.setdefault(
                    (edition_dir.name, nnnn),
                    edition_dir / (nnnn + "-scripts") / "packages",
                )
    return [(ed, nnnn, path) for (ed, nnnn), path in sorted(found.items())]


def discover_external_package_roots(env: dict | None = None) -> list[Path]:
    env = os.environ if env is None else env
    return _split_env_paths(env.get("TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER"))


def discover_script_roots(
    env: dict | None = None,
    repo_root: str | os.PathLike | None = None,
) -> list[Path]:
    """Return the active script & package source roots from Harmony environment
    variables (``TOONBOOM_GLOBAL_SCRIPT_LOCATION`` and
    ``TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER``), falling back to ``<repo>/harmony``
    when unset. Never includes AppData Roaming."""
    env = os.environ if env is None else env
    out: list[Path] = []
    seen: set[str] = set()

    def add(p: Path) -> None:
        key = os.path.normcase(os.path.normpath(str(p)))
        if key not in seen:
            seen.add(key)
            out.append(Path(p))

    for g in _split_env_paths(env.get("TOONBOOM_GLOBAL_SCRIPT_LOCATION")):
        add(g)
    for ext in discover_external_package_roots(env):
        add(ext)

    if not out and repo_root:
        repo = Path(repo_root)
        if (repo / "harmony").is_dir():
            add(repo / "harmony")
        if (repo / "harmony" / "packages").is_dir():
            add(repo / "harmony" / "packages")

    return out


def discover_locations(
    appdata: str | os.PathLike | None = None,
    env: dict | None = None,
    repo_root: str | os.PathLike | None = None,
) -> list[PackageLocation]:
    env = os.environ if env is None else env
    appdata = appdata or env.get("APPDATA")
    out: list[PackageLocation] = []
    seen: set[str] = set()

    def add(loc: PackageLocation) -> None:
        key = os.path.normcase(os.path.normpath(str(loc.path)))
        if key not in seen:
            seen.add(key)
            out.append(loc)

    ext_paths = discover_external_package_roots(env)
    for i, ext in enumerate(ext_paths):
        lbl = "TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER" if len(ext_paths) == 1 else f"TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER ({i + 1})"
        add(_make(ext, lbl, "env"))

    tgsl_paths = _split_env_paths(env.get("TOONBOOM_GLOBAL_SCRIPT_LOCATION"))
    for i, tgsl in enumerate(tgsl_paths):
        lbl = "TOONBOOM_GLOBAL_SCRIPT_LOCATION/packages" if len(tgsl_paths) == 1 else f"TOONBOOM_GLOBAL_SCRIPT_LOCATION/packages ({i + 1})"
        add(_make(tgsl / "packages", lbl, "global"))

    if repo_root:
        add(_make(Path(repo_root) / "harmony" / "packages", "repo (harmony/packages)", "repo"))

    if appdata:
        tba = Path(appdata) / "Toon Boom Animation"
        if tba.is_dir():
            for edition_name, nnnn, pkg_path in _roaming_versions(tba):
                add(_make(pkg_path, _version_label(edition_name, nnnn), "roaming"))

    return out
