import pytest

from customize_toolbars_builder.models.script_index import describe_script, scan_scripts


def test_scan_finds_all_and_sorts(scripts_root):
    infos = scan_scripts([scripts_root])
    assert [i.name for i in infos] == ["LP_envonly", "LP_pair", "LP_solo"]


def test_plain_launcher(scripts_root):
    info = next(i for i in scan_scripts([scripts_root]) if i.name == "LP_solo")
    assert info.launcher_kind == "plain"
    assert info.entry == "LP_solo"
    assert info.has_py is False
    assert info.icon and info.icon.name == "LP_solo.png"
    assert info.portable is True


def test_pair_launcher_is_portable_and_refs_py(scripts_root):
    info = next(i for i in scan_scripts([scripts_root]) if i.name == "LP_pair")
    assert info.launcher_kind == "file_fallback"
    assert info.has_py is True
    assert "LP_pair.py" in info.sibling_refs
    assert info.portable is True


def test_envonly_launcher_flagged_not_portable(scripts_root):
    info = next(i for i in scan_scripts([scripts_root]) if i.name == "LP_envonly")
    assert info.launcher_kind == "env_only"
    assert info.portable is False
    assert [p.name for p in info.ui_files] == ["LP_envonly.ui"]


def test_later_root_wins_on_name_collision(scripts_root, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "LP_solo.js").write_text("function LP_solo(){}\n", encoding="utf-8")
    infos = scan_scripts([scripts_root, other])
    solo = next(i for i in infos if i.name == "LP_solo")
    assert solo.root == other


def test_describe_real_repo_script():
    # sanity against a real launcher in the repo
    from pathlib import Path

    repo = Path(__file__).resolve().parents[4]
    js = repo / "harmony" / "LP_deformer_tool.js"
    if not js.is_file():
        return
    info = describe_script(js, js.parent)
    assert info.launcher_kind in {"file_fallback", "plain", "require_run", "unknown"}
    assert info.icon is not None  # harmony/script-icons/LP_deformer_tool.png exists


@pytest.mark.parametrize("configured_name", [None, "custom-packages"])
def test_scans_packages_folder_skipping_configure_and_customize_toolbars(
    scripts_root, tmp_path, monkeypatch, configured_name
):
    pkgs = tmp_path / (configured_name or "packages")
    if configured_name:
        monkeypatch.setenv("TB_EXTERNAL_SCRIPT_PACKAGES_FOLDER", str(pkgs))
    pkg_a = pkgs / "LP_Custom_Pkg"
    (pkg_a / "icons").mkdir(parents=True)
    (pkg_a / "configure.js").write_text("function configure(){}\n", encoding="utf-8")
    (pkg_a / "LP_pkg_tool.js").write_text("function LP_pkg_tool(){}\n", encoding="utf-8")
    (pkg_a / "LP_solo.js").write_text("function LP_solo(){ /* package copy */ }\n", encoding="utf-8")

    own = pkgs / "Customize_Toolbars" / "scripts"
    own.mkdir(parents=True)
    (own.parent / "configure.js").write_text("function configure(){}\n", encoding="utf-8")
    (own / "LP_should_ignore.js").write_text("function LP_should_ignore(){}\n", encoding="utf-8")

    infos = scan_scripts([scripts_root, pkgs])
    by_name = {i.name: i for i in infos}

    assert "configure" not in by_name
    assert "LP_should_ignore" not in by_name
    assert "LP_pkg_tool" in by_name
    assert by_name["LP_pkg_tool"].package_name == "LP_Custom_Pkg"
    # Global script in scripts_root takes priority over package copy of LP_solo
    assert by_name["LP_solo"].package_name is None
    assert by_name["LP_solo"].root == scripts_root
