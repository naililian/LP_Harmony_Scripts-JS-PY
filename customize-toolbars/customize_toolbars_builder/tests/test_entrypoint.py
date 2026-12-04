"""`python -m customize_toolbars_builder` routes an explicit subcommand to the CLI
(everything else is the GUI, not tested here)."""

import os
import subprocess
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[2]


def _run(*args, env=None):
    return subprocess.run(
        [sys.executable, "-m", "customize_toolbars_builder", *args],
        cwd=str(_TOOLS),
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )


def test_help_routes_to_cli():
    r = _run("-h")
    assert r.returncode == 0
    assert "{build,scan,locations}" in r.stdout


def test_locations_routes_to_cli():
    r = _run("locations")
    assert r.returncode in (0, 1)
    assert "packages" in (r.stdout + r.stderr).lower()


def test_scan_with_no_args_uses_default_roots(scripts_root):
    env = os.environ.copy()
    env["TOONBOOM_GLOBAL_SCRIPT_LOCATION"] = str(scripts_root)
    env.pop("TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER", None)
    r = _run("scan", env=env)
    assert r.returncode == 0
    assert "LP_solo" in r.stdout


def test_cli_missing_required_arg_exits_2():
    # `build` requires a project path -> real CLI usage error (exit 2)
    r = _run("build")
    assert r.returncode == 2
