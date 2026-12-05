import importlib.machinery
import importlib.util
from pathlib import Path


def _load_script(filename, module_name):
    script_path = Path(__file__).resolve().parents[1] / filename
    loader = importlib.machinery.SourceFileLoader(module_name, str(script_path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_installer_offers_postinstall_launch_but_skips_silent_installs():
    release_script = _load_script("00_CrRel.pyw", "rclone_mega_release")

    content = release_script.build_iss_content("0.5.2", None)

    assert "[Run]" in content
    assert 'Filename: "{app}\\{#MyAppExeName}"' in content
    assert "Flags: nowait postinstall skipifsilent" in content
    assert "unchecked" not in content


def test_installer_staging_removes_runtime_data(tmp_path):
    release_script = _load_script("00_CrRel.pyw", "rclone_mega_release_staging")
    source = tmp_path / "source"
    source.mkdir()
    (source / "Rclone Mega.exe").write_bytes(b"exe")
    (source / "VERSION").write_text("0.11.0", encoding="utf-8")
    (source / "LICENSE").write_text("license", encoding="utf-8")
    (source / "logo.ico").write_bytes(b"icon")
    (source / "_internal").mkdir()
    (source / "settings.json").write_text("{}", encoding="utf-8")
    (source / "settings.json.bak-excludes").write_text("{}", encoding="utf-8")
    (source / "rclone.conf").write_text("[mega]", encoding="utf-8")
    (source / "rclone.conf.bak").write_text("[mega]", encoding="utf-8")
    (source / "rclone-mega.log").write_text("log", encoding="utf-8")
    (source / "speech_history.txt").write_text("history", encoding="utf-8")
    (source / "run-history").mkdir()
    (source / "run-history" / "run.log").write_text("history", encoding="utf-8")

    destination = tmp_path / "staging"
    assert release_script.prepare_release_folder(source, destination)

    assert (destination / "Rclone Mega.exe").is_file()
    assert (destination / "VERSION").is_file()
    assert (destination / "_internal").is_dir()
    assert not (destination / "settings.json").exists()
    assert not (destination / "settings.json.bak-excludes").exists()
    assert not (destination / "rclone.conf").exists()
    assert not (destination / "rclone.conf.bak").exists()
    assert not (destination / "rclone-mega.log").exists()
    assert not (destination / "speech_history.txt").exists()
    assert not (destination / "run-history").exists()


def test_post_build_preserves_caches_and_accepts_external_dist(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "rclone_post_build",
        Path(__file__).resolve().parents[1] / "Build_Tools" / "post_build.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    work = tmp_path / "work"
    cache = work / "__pycache__"
    cache.mkdir(parents=True)
    evidence = cache / "keep.pyc"
    evidence.write_bytes(b"cache")
    module.cleanup_temp_dirs(work, work, work)
    assert evidence.read_bytes() == b"cache"
    external_dist = tmp_path / "external-dist"
    app_dir = external_dist / module.APP_NAME
    app_dir.mkdir(parents=True)
    monkeypatch.setenv("RCLONE_DIST_DIR", str(external_dist))
    assert module.find_dist_app_dir(work, work) == app_dir


def test_installer_selects_install_drive_on_target_and_uses_russian():
    release_script = _load_script("00_CrRel.pyw", "rclone_mega_install_drive")
    content = release_script.build_iss_content("0.6.0", None)
    assert "DefaultDirName={code:GetDefaultInstallDir}" in content
    assert "if DirExists('D:\\') then" in content
    assert "Result := 'D:\\Apps\\'" in content
    assert "Result := 'C:\\Apps\\'" in content
    assert "ShowLanguageDialog=no" in content
    assert "LanguageDetectionMethod=none" in content
